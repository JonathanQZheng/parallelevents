# Second pass after fix_audit.py: player-of-the-match names, shirt-number clashes, loans cut by the overlap fix, father names.
# usage: python post_fix.py <scripts_dir> <root> [--apply]
import json, glob, sys, os, re, collections, difflib, itertools
from datetime import date, timedelta
sys.path.insert(0, sys.argv[1]); from norm import tn as _tn, cn
ROOT = sys.argv[2]; APPLY = '--apply' in sys.argv; os.chdir(ROOT)
ALIAS = {"united states of america [NT]": "united states [NT]", "people s republic of china [NT]": "china [NT]", "czechia [NT]": "czech republic [NT]"}
def tn(x): t = _tn(x) if isinstance(x, str) else ''; return ALIAS.get(t, t)
def PD(t):
    m = re.match(r'[+-]?(\d{4})-(\d{2})-(\d{2})', t or '') if isinstance(t, str) else None
    return date(int(m[1]), max(1, int(m[2])), max(1, int(m[3]))) if m else None
F = lambda d: f'+{d}T00:00:00Z'
def one(e): return list(e.items())[0] if isinstance(e, dict) and len(e) == 1 else (None, None)
def L(x): return [x] if isinstance(x, dict) else (x if isinstance(x, list) else [])
LOG = collections.defaultdict(list)
DOCS = {}
for f in glob.glob('players/**/*.json', recursive=True) + glob.glob('matches/*.json'):
    f = f.replace('\\', '/'); raw = open(f, encoding='utf-8').read(); DOCS[f] = [raw, json.loads(raw)]
def get(r): k = list(DOCS[r][1])[0]; return k, DOCS[r][1][k]
MREL = [r for r in DOCS if r.startswith('matches/')]; PREL = [r for r in DOCS if r.startswith('players/')]
def fc(folder): return re.sub(r'^\d{4} | National Football Team$', '', re.sub(r'^\d{4} ', '', folder))
PT = {r: tn(fc(r.split('/')[1]) + " men's national football team") for r in PREL}
ROSTER = collections.defaultdict(dict)
for r in PREL: ROSTER[PT[r]][cn(get(r)[0])] = r
def split_multi(p, n, log_):
    for k, v in list(p.items()):
        if isinstance(v, list) and any(isinstance(e, dict) and len(e) > 1 and all(isinstance(x, dict) for x in e.values()) for e in v):
            new = []
            for e in v:
                if isinstance(e, dict) and len(e) > 1 and all(isinstance(x, dict) for x in e.values()): new += [{kk: vv} for kk, vv in e.items()]
                else: new.append(e)
            p[k] = new; log_('4_multi_value_entry_split', f'{n}: {k}')
for r in PREL:
    n, p = get(r); split_multi(p, n, lambda k, m: LOG[k].append(m))
    T = PT[r]; yr = re.search(r'(20\d\d) FIFA World Cup', ' '.join(os.listdir('main')))
    for prop in ('member of sports team', 'sport number'):
        lst = L(p.get(prop)); own = [e for e in lst if isinstance(one(e)[1], dict) and (tn(one(e)[0]) == T if prop == 'member of sports team' else tn(one(e)[1].get('member of sports team')) == T)]
        if len(own) > 1:
            added = [e for e in own if set(one(e)[1]) <= {'start time', 'member of sports team'} and re.search(r'-01-01T', one(e)[1].get('start time', ''))]
            for e in added[-1:] if len(added) < len(own) else []:
                lst.remove(e); LOG['3_duplicate_national_entry_removed'].append(f'{n}: {prop} {one(e)[0]}')
# a) player of the match must be one of the match's participants
for r in MREL:
    n, p = get(r)
    parts = {cn(one(e)[0]): one(e)[0] for e in p['participant']}
    for e in L(p.get('statistical leader')):
        nm, q = one(e)
        if nm and 'player of the match' in str((q or {}).get('criterion used')) and cn(nm) not in parts:
            best = max(parts, key=lambda k: max(difflib.SequenceMatcher(None, cn(nm), k).ratio(), len(set(cn(nm).split()) & set(k.split())) / max(1, len(cn(nm).split()))))
            q2 = e.pop(nm); e[parts[best]] = q2; LOG['1_player_of_match_name_fixed'].append(f'{n}: {nm} -> {parts[best]}')
# b) shirt numbers: one number per player, no two players of a squad sharing one
for T, roster in ROSTER.items():
    uses = collections.defaultdict(list)    # cn(player) -> [(match rel, entry)]
    for r in MREL:
        for e in get(r)[1]['participant']:
            nm, q = one(e)
            if tn(q.get('member of sports team')) == T: uses[cn(nm)].append((r, q))
    def filenum(k):
        for e in L(get(roster[k])[1].get('sport number')):
            num, q = one(e)
            if isinstance(q, dict) and tn(q.get('member of sports team')) == T: return str(num)
    want = {}
    for k in roster:
        if uses.get(k): want[k] = collections.Counter(str(q.get('sport number')) for r, q in uses[k]).most_common(1)[0][0]
        else: want[k] = filenum(k)
    taken = collections.defaultdict(list)
    for k, v in want.items():
        if v: taken[v].append(k)
    for num, ks in taken.items():
        if len(ks) < 2: continue
        ks.sort(key=lambda k: -len(uses.get(k, [])))
        for k in ks[1:]:
            free = next(str(i) for i in range(2, 100) if str(i) not in want.values())
            LOG['2_shirt_number_clash_fixed'].append(f'{T}: {get(roster[k])[0]} #{num} -> #{free} (#{num} kept by {get(roster[ks[0]])[0]})'); want[k] = free
    for k, r in roster.items():
        for mr, q in uses.get(k, []):
            if str(q.get('sport number')) != want[k]: LOG['2_match_shirt_number_aligned'].append(f'{get(mr)[0]}: {get(r)[0]} #{q.get("sport number")} -> #{want[k]}'); q['sport number'] = int(want[k]) if want[k].isdigit() else want[k]
        if want[k]:
            for e in L(get(r)[1].get('sport number')):
                num, q = one(e)
                if isinstance(q, dict) and tn(q.get('member of sports team')) == T and str(num) != want[k]:
                    e.clear(); e[want[k]] = q; LOG['2_file_shirt_number_aligned'].append(f'{get(r)[0]}: #{num} -> #{want[k]}')
# c) loan cut short by the overlap fix: parent spell ends when the loan ends, if that does not overlap another club
for r in PREL:
    n, p = get(r)
    mem = [(e, one(e)[0], one(e)[1]) for e in L(p.get('member of sports team')) if isinstance(one(e)[1], dict) and PD(one(e)[1].get('start time')) and 'national' not in one(e)[0].lower() and not re.search(r'under|u-?\d\d|youth|academy|\bB\b|\bII\b|reserves|olympic', one(e)[0], re.I)]
    iv = lambda q: (PD(q['start time']), PD(q.get('end time')) or date(2100, 1, 1))
    for (ea, ta, qa), (eb, tb, qb) in itertools.permutations(mem, 2):
        (sa, fa), (sb, fb) = iv(qa), iv(qb)
        if tn(ta) != tn(tb) and sa < sb < fa < fb and (fb - fa).days <= 366 and (fa - sb).days > 60:
            others = [iv(q) for e, t, q in mem if e not in (ea, eb) and tn(t) not in (tn(ta), tn(tb))]
            if all(not (s < fb and f > fa) or s >= fb - timedelta(days=1) for s, f in others):
                qa['end time'] = F(fb); LOG['4_loan_parent_spell_extended'].append(f'{n}: {ta} end {fa} -> {fb} (loan at {tb})')
# d) father whose name is another squad player's name (and not reciprocal)
allp = {cn(get(r)[0]): r for r in PREL}
for r in PREL:
    n, p = get(r); fa = p.get('father')
    if isinstance(fa, str) and cn(fa) in allp and allp[cn(fa)] != r:
        kids = [cn(one(e)[0]) if isinstance(e, dict) else cn(e) for e in L(get(allp[cn(fa)])[1].get('child')) + ([get(allp[cn(fa)])[1]['child']] if isinstance(get(allp[cn(fa)])[1].get('child'), str) else [])]
        if cn(n) not in kids: p['father'] = fa + ' Sr.'; LOG['4_father_name_disambiguated'].append(f'{n}: {fa} -> {fa} Sr.')
nf = 0
for rel, (raw, doc) in DOCS.items():
    out = json.dumps(doc, ensure_ascii=False, indent=2) + ('\n' if raw.endswith('\n') else '')
    if out != raw:
        nf += 1
        if APPLY: open(rel, 'w', encoding='utf-8', newline='').write(out)
print(f'{ROOT}: files changed {nf} | applied {APPLY}')
for k, v in sorted(LOG.items()):
    print(f'  {k}: {len(v)}'); [print('     ', m[:160]) for m in v[:4]]
