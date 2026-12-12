# Fix the audit findings (sections 1-4, except age-at-WC) for one World Cup dataset.
# usage: python fix_audit.py <scripts_dir> <root> [--apply]
import json, glob, sys, os, re, shutil, collections, difflib, itertools
from datetime import date, timedelta
sys.path.insert(0, sys.argv[1]); from norm import tn as _tn, cn as _cn
ROOT = sys.argv[2]; APPLY = '--apply' in sys.argv; os.chdir(ROOT)
ALIAS = {"united states of america [NT]": "united states [NT]", "people s republic of china [NT]": "china [NT]", "china pr [NT]": "china [NT]",
         "korea republic [NT]": "south korea [NT]", "cote d ivoire [NT]": "ivory coast [NT]", "czechia [NT]": "czech republic [NT]"}
def tn(x):
    if isinstance(x, list): x = x[0] if x else ''
    t = _tn(x) if isinstance(x, str) else ''; return ALIAS.get(t, t)
def cn(x): return _cn(x) if isinstance(x, str) else ''
LOG = collections.defaultdict(list)
def log(k, m): LOG[k].append(m)
def PD(t):
    m = re.match(r'[+-]?(\d{4})-(\d{2})-(\d{2})', t or '') if isinstance(t, str) else None
    return date(int(m[1]), max(1, int(m[2])), max(1, int(m[3]))) if m else None
F = lambda d: f'+{d}T00:00:00Z'
def L(x): return [x] if isinstance(x, dict) else (x if isinstance(x, list) else ([] if x in (None, '') else [x]))
def one(e): return list(e.items())[0] if isinstance(e, dict) and len(e) == 1 else (None, None)
def rekey(e, new):  # replace the single key of a {name: qual} dict, keep value
    k, v = one(e); e.clear(); e[new] = v

def split_multi(p, n, log_):
    for k, v in list(p.items()):
        if isinstance(v, list) and any(isinstance(e, dict) and len(e) > 1 and all(isinstance(x, dict) for x in e.values()) for e in v):
            new = []
            for e in v:
                if isinstance(e, dict) and len(e) > 1 and all(isinstance(x, dict) for x in e.values()): new += [{kk: vv} for kk, vv in e.items()]
                else: new.append(e)
            p[k] = new; log_('4_multi_value_entry_split', f'{n}: {k}')
# ---------- load
DOCS = {}
for f in glob.glob('**/*.json', recursive=True):
    f = f.replace('\\', '/')
    if f.startswith('_') or '/archive/' in f: continue
    raw = open(f, encoding='utf-8').read(); DOCS[f] = [raw, json.loads(raw), False]
def get(rel): k = list(DOCS[rel][1])[0]; return k, DOCS[rel][1][k]
def dirty(rel): DOCS[rel][2] = True
YEAR = max(int(y) for y in re.findall(r'(20\d\d) FIFA World Cup', ' '.join(os.listdir('main'))))
WCN = f'{YEAR} FIFA World Cup'; WCREL = f'main/{WCN}.json'
_, WC = get(WCREL); WS, WE = PD(WC['start time']), PD(WC['end time'])
MREL = sorted([r for r in DOCS if r.startswith('matches/')], key=lambda r: (lambda n: int(re.search(r'Match (\d+)', n)[1]) if re.search(r'Match (\d+)', n) else (103 if 'third' in n.lower() else 104))(get(r)[0]))
def mno(rel):
    n = get(rel)[0]; m = re.search(r'Match (\d+)', n); return int(m[1]) if m else (103 if 'third' in n.lower() else 104)

# ---------- 2050 only: the 2034 host (Saudi Arabia) was renamed to China in its group, creating two Chinas
def fix_two_chinas():
    sa_folder = [d for d in os.listdir('players') if 'Saudi' in d]
    if not sa_folder: return
    sa_names = {cn(get(r)[0]) for r in DOCS if r.startswith(f'players/{sa_folder[0]}/')}
    teams = {tn(one(e)[0]) for r in MREL for e in get(r)[1]['participating team']}
    if 'saudi arabia [NT]' in teams: return
    SA = "Saudi Arabia men's national football team"
    bad = []
    for r in MREL:
        n, p = get(r)
        china = [one(e)[0] for e in p['participating team'] if tn(one(e)[0]) == 'china [NT]']
        if not china: continue
        cp = [one(e)[0] for e in p['participant'] if tn(one(e)[1].get('member of sports team')) == 'china [NT]']
        if sum(cn(x) in sa_names for x in cp) > len(cp) / 2: bad.append(r)
    groups = set()
    for r in bad:
        n, p = get(r); groups.add(p.get('part of'))
        s = json.dumps(DOCS[r][1], ensure_ascii=False)
        s = s.replace("China men's national football team", SA).replace(", China v ", ", Saudi Arabia v ")
        s = re.sub(r' v China"', ' v Saudi Arabia"', s).replace('CHN-', 'KSA-').replace('-CHN', '-KSA')
        DOCS[r][1] = json.loads(s); dirty(r)
        log('1_two_chinas_match_renamed', f'{n} -> {get(r)[0]}')
    for r in [x for x in DOCS if x.startswith('main/')]:
        n, p = get(r)
        if n in groups:
            for e in p.get('participating team', []):
                if tn(one(e)[0]) == 'china [NT]': rekey(e, SA); dirty(r); log('1_two_chinas_group', n)
        for key in ('has part(s)', 'has part(s'):
            if key in p:
                new = []
                for m in p[key]:
                    ms = m if isinstance(m, str) else (one(m)[0] or '')
                    hit = [get(b)[0] for b in bad if re.search(r'Match \d+', ms) and re.search(r'Match \d+', ms)[0] == re.search(r'Match \d+', get(b)[0])[0]]
                    if hit and isinstance(m, str): new.append(hit[0])
                    elif hit: new.append({hit[0]: one(m)[1]})
                    else: new.append(m)
                if new != p[key]: p[key] = new; dirty(r)
fix_two_chinas()

# ---------- rosters
def folder_country(folder): return re.sub(r'^\d{4} | National Football Team$', '', re.sub(r'^\d{4} ', '', folder))
ROSTER = collections.defaultdict(dict)   # T -> {cn(entity key): rel}
PREL = [r for r in DOCS if r.startswith('players/')]
for r in PREL:
    n_, p_ = get(r); before = json.dumps(p_)
    split_multi(p_, n_, log)
    if json.dumps(p_) != before: dirty(r)
PT = {}
for r in PREL:
    folder = r.split('/')[1]; T = tn(folder_country(folder) + " men's national football team"); PT[r] = T
    ROSTER[T][cn(get(r)[0])] = r
TEAMNAME = {}  # T -> name used in match files
for r in MREL:
    for e in get(r)[1]['participating team']: TEAMNAME.setdefault(tn(one(e)[0]), one(e)[0])

# ---------- name reconciliation between match files and player files
def name_refs(p):
    """yield (container_list, element) for every person reference with a team in a match doc"""
    for k in ('participant', 'first team lineup', 'second team lineup', 'points/goal scored by'):
        for e in L(p.get(k)):
            n, q = one(e)
            if n is not None: yield e, tn((q or {}).get('member of sports team') or (q or {}).get('applies to part'))
    for k in ('penalty shoot-out', 'penalty shootout'):
        for t, lst in (p.get(k) or {}).items():
            for e in lst: yield e, tn(t)
broken = lambda key, stem: (len(cn(key).split()) == 1 and len(cn(stem).split()) > 1 and cn(stem).startswith(cn(key))) or bool(re.fullmatch(r'Q\d+', key)) or not re.search(r'[A-Za-z]', key) or difflib.SequenceMatcher(None, cn(key), cn(stem)).ratio() < 0.5
R2F = {}
if os.path.exists('_audit/real2fake_2034_to_2050.json'):
    for k, v in json.load(open('_audit/real2fake_2034_to_2050.json', encoding='utf-8')).items():
        sq, real = k.split('|', 1); R2F[(tn(folder_country(sq) + " men's national football team"), cn(real))] = v
def resolve(name, T, exclude=()):
    R_ = ROSTER.get(T, {})
    if cn(name) in R_: return R_[cn(name)]
    if (T, cn(name)) in R2F and cn(R2F[(T, cn(name))]) in R_: return R_[cn(R2F[(T, cn(name))])]
    for (t2, real), fake in R2F.items():   # another squad's stand-in name used for this squad's copy of the same real player
        if cn(fake) == cn(name) and (T, real) in R2F and cn(R2F[(T, real)]) in R_: return R_[cn(R2F[(T, real)])]
    for k, r in R_.items():
        stem = r.split('/')[-1][:-5]
        if cn(stem) == cn(name): return r
    best, score = None, 0
    for k, r in R_.items():
        if r in exclude: continue
        stem = r.split('/')[-1][:-5]
        s = max(difflib.SequenceMatcher(None, cn(name), k).ratio(), difflib.SequenceMatcher(None, cn(name), cn(stem)).ratio())
        toks = set(cn(name).split()); s2 = len(toks & set(k.split())) / max(1, len(toks))
        s = max(s, s2 * 0.9 if len(toks & set(k.split())) >= 1 and len(toks) <= 3 else 0)
        if s > score: best, score = r, s
    return best if score >= 0.6 else None
rename_entity = {}
for r in MREL:
    n, p = get(r)
    for e, T in list(name_refs(p)):
        nm, _ = one(e)
        if cn(nm) in ROSTER.get(T, {}): continue
        pr = resolve(nm, T)
        if not pr: continue
        key = get(pr)[0]; stem = pr.split('/')[-1][:-5]
        if broken(key, stem) and difflib.SequenceMatcher(None, cn(nm), cn(stem)).ratio() >= 0.7: rename_entity[pr] = nm
for pr, new in rename_entity.items():
    old = get(pr)[0]; d = DOCS[pr][1]; d[new] = d.pop(old); dirty(pr)
    T = PT[pr]; del ROSTER[T][cn(old)]; ROSTER[T][cn(new)] = pr
    log('3_player_entity_name_fixed', f'{old!r} -> {new!r} ({pr})')
# now point every match reference at the roster entity name
MAPPED = {}
for r in MREL:
    n, p = get(r)
    for e, T in list(name_refs(p)):
        nm, _ = one(e)
        if cn(nm) in ROSTER.get(T, {}): continue
        pr = resolve(nm, T)
        if pr:
            new = get(pr)[0]; rekey(e, new); dirty(r); MAPPED[(T, cn(nm))] = new
for (T, a), b in sorted(MAPPED.items()): log('2_match_name_mapped_to_player_file', f'{T}: {a} -> {b}')
# captains / award winners
for r in [x for x in DOCS if x.startswith('men association football team/')]:
    n, p = get(r); T = tn(n)
    caps = L(p.get('team captain'))
    for i, c in enumerate(caps):
        if isinstance(c, str) and cn(c) not in ROSTER.get(T, {}):
            pr = resolve(c, T)
            if pr: caps[i] = get(pr)[0]; log('1_team_captain_fixed', f'{n}: {c} -> {caps[i]}'); dirty(r)
    if caps and isinstance(p.get('team captain'), list): p['team captain'] = caps
for e in L(WC.get('statistical leader')):
    nm, q = one(e); T = tn(q.get('member of sports team'))
    if nm and cn(nm) not in ROSTER.get(T, {}):
        pr = resolve(nm, T)
        if pr: rekey(e, get(pr)[0]); dirty(WCREL); log('1_award_winner_fixed', f'{nm} -> {get(pr)[0]}')

# ---------- line-ups: duplicates and players still without a file -> unused squad members
NTNUM = {}
PRE_APPS = collections.Counter()
for r in MREL:
    for e in get(r)[1]['participant']:
        nm, q = one(e); PRE_APPS[(tn(q.get('member of sports team')), cn(nm))] += 1
def nt_numbers(rel, T):
    _, p = get(rel); return [str(k) for e in L(p.get('sport number')) for k, q in [one(e)] if k is not None and isinstance(q, dict) and tn(q.get('member of sports team')) == T]
for r in MREL:
    n, p = get(r)
    for side in {tn(one(e)[0]) for e in p['participating team']}:
        lst = [e for e in p['participant'] if tn(one(e)[1].get('member of sports team')) == side]
        seen = set()
        for e in lst:
            nm, q = one(e)
            if cn(nm) in seen or cn(nm) not in ROSTER.get(side, {}):
                used = {cn(one(x)[0]) for x in lst}
                pool = [k for k in ROSTER[side] if k not in used]
                pool = sorted(pool, key=lambda k: PRE_APPS[(side, k)] > 0)
                PRE_APPS[(side, '__')] += 0
                num = str(q.get('sport number'))
                pick = [k for k in pool if not PRE_APPS[(side, k)] and num in nt_numbers(ROSTER[side][k], side)] or [k for k in pool if not PRE_APPS[(side, k)] and (q.get('position played on team / speciality') == 'goalkeeper') == ('goalkeeper' in json.dumps(get(ROSTER[side][k])[1].get('position played on team / speciality', '')))] or pool
                new = get(ROSTER[side][pick[0]])[0]
                why = 'listed twice' if cn(nm) in seen else 'no player file'
                # move this person's goals in this match to the replacement too (only if not the duplicate)
                if why == 'no player file':
                    for g in L(p.get('points/goal scored by')):
                        if cn(one(g)[0]) == cn(nm): rekey(g, new)
                PRE_APPS[(side, cn(new))] += 1
                rekey(e, new); dirty(r); log('1_lineup_entry_replaced', f'{n}: {nm} ({why}) -> {new}')
                nm = new
            seen.add(cn(nm))

# ---------- results, group tables, knockout, totals
SO = ('number of penalty goals', 'penalty shootout goals', 'number of penalty goals scored')
RES = {}
for r in MREL:
    n, p = get(r)
    for e in p['participating team']:
        t, q = one(e)
        for k in SO[1:]:
            if k in q: q[SO[0]] = q.pop(k); dirty(r); log('1_shootout_key_normalised', f'{n}: {k} -> {SO[0]}')
    if 'penalty shootout' in p:
        p['penalty shoot-out'] = p.pop('penalty shootout'); dirty(r); log('1_shootout_key_normalised', f'{n}: penalty shootout -> penalty shoot-out')
    ts = [(tn(one(e)[0]), one(e)[1]) for e in p['participating team']]
    (a, qa), (b, qb) = ts
    ga, gb = qa['number of points/goals/set scored'], qb['number of points/goals/set scored']
    w = a if ga > gb else b if gb > ga else (a if qa.get(SO[0], 0) > qb.get(SO[0], 0) else b if qb.get(SO[0], 0) > qa.get(SO[0], 0) else None)
    RES[mno(r)] = dict(a=a, b=b, ga=ga, gb=gb, w=w, stage=p.get('part of', ''), d=PD(p['point in time']), rel=r, att=p.get('attendance') or 0)
for r in [x for x in DOCS if x.startswith('main/') and 'Group ' in get(x)[0]]:
    n, p = get(r)
    if 'has part(s' in p:
        p2 = {}
        for k, v in p.items(): p2['has part(s)' if k == 'has part(s' else k] = v
        DOCS[r][1] = {n: p2}; p = p2; dirty(r); log('1_key_typo_fixed', f'{n}: "has part(s" -> "has part(s)"')
    ms = [RES[mno(x)] for x in MREL if get(x)[1].get('part of') == n]
    calc = collections.defaultdict(collections.Counter)
    for m in ms:
        for t, gf, gc in ((m['a'], m['ga'], m['gb']), (m['b'], m['gb'], m['ga'])):
            c = calc[t]; c['P'] += 1; c['GF'] += gf; c['GA'] += gc; c['W' if gf > gc else 'L' if gf < gc else 'D'] += 1
    pts = {t: 3 * c['W'] + c['D'] for t, c in calc.items()}
    order = sorted(calc, key=lambda t: (-pts[t], -(calc[t]['GF'] - calc[t]['GA']), -calc[t]['GF']))
    for e in p['participating team']:
        t, q = one(e); T = tn(t); c = calc[T]
        for key, ck in (('number of matches played/races/starts', 'P'), ('number of wins', 'W'), ('number of draws/ties', 'D'), ('number of losses', 'L'), ('number of points/goals/set scored', 'GF'), ('number of points/goals conceded', 'GA')):
            if q.get(key) != c[ck]: log('1_group_table_fixed', f'{n}: {t} {key} {q.get(key)} -> {c[ck]}'); q[key] = c[ck]; dirty(r)
        rk = order.index(T) + 1
        if q.get('ranking') != rk:
            tied = [x for x in order if (pts[x], calc[x]['GF'] - calc[x]['GA'], calc[x]['GF']) == (pts[T], c['GF'] - c['GA'], c['GF'])]
            if len(tied) == 1: log('1_group_ranking_fixed', f'{n}: {t} {q.get("ranking")} -> {rk}'); q['ranking'] = rk; dirty(r)
total_goals = sum(m['ga'] + m['gb'] for m in RES.values()); total_att = sum(m['att'] for m in RES.values())
for key, val in (('number of points/goals/set scored', total_goals), ('attendance', total_att)):
    if str(WC.get(key)) != str(val): log('1_tournament_total_fixed', f'{key}: {WC.get(key)} -> {val}'); WC[key] = str(val); dirty(WCREL)
# venues
used_v = collections.Counter(get(r)[1].get('location') for r in MREL)
locs = WC.get('location', [])
newlocs = [v for v in locs if v in used_v] + [v for v in used_v if v not in locs]
if newlocs != locs:
    log('1_venue_list_fixed', f'removed {[v for v in locs if v not in used_v]}, added {[v for v in used_v if v not in locs]}'); WC['location'] = newlocs; dirty(WCREL)
# final standings per team -> team files' WC entry
ko = sorted(k for k in RES if k > 72)
stage_of = {}
STAGES = [(range(73, 89), 'round of 32'), (range(89, 97), 'round of 16'), (range(97, 101), 'quarter-finals'), (range(101, 103), 'semi-finals')]
for t in {m['a'] for m in RES.values()} | {m['b'] for m in RES.values()}:
    played = [k for k in ko if t in (RES[k]['a'], RES[k]['b'])]
    if not played: stage_of[t] = 'group stage'; continue
    last = max(played)
    if last == 104: stage_of[t] = 'final'
    elif last == 103: stage_of[t] = 'third place play-off'
    else: stage_of[t] = [s for rg, s in STAGES if last in rg][0]
allp = collections.defaultdict(collections.Counter)
for m in RES.values():
    for t, gf, gc in ((m['a'], m['ga'], m['gb']), (m['b'], m['gb'], m['ga'])):
        c = allp[t]; c['GF'] += gf; c['GA'] += gc; c['pts'] += 3 if gf > gc else 1 if gf == gc else 0
SR = {'final': 0, 'third place play-off': 1, 'quarter-finals': 2, 'round of 16': 3, 'round of 32': 4, 'group stage': 5}
fin, thd = RES[104], RES.get(103)
def rank_key(t):
    if t == fin['w']: return (0,)
    if t in (fin['a'], fin['b']): return (1,)
    if thd and t == thd['w']: return (2,)
    if thd and t in (thd['a'], thd['b']): return (3,)
    c = allp[t]; return (4 + SR[stage_of[t]], -c['pts'], -(c['GF'] - c['GA']), -c['GF'])
ranked = sorted(allp, key=rank_key); RANK = {t: i + 1 for i, t in enumerate(ranked)}
for r in [x for x in DOCS if x.startswith('men association football team/')]:
    n, p = get(r); T = tn(n)
    for e in L(p.get('participant in')):
        k, q = one(e)
        if k == WCN and isinstance(q, dict):
            new = dict(q)
            if 'stage reached' in q: new['stage reached'] = 'winner' if T == fin['w'] else stage_of[T]
            if 'ranking' in q: new['ranking'] = RANK[T]
            if new != q: log('1_team_wc_result_fixed', f'{n}: {q} -> {new}'); e[k] = new; dirty(r)
# top scorer
GOALS = collections.Counter(); APPS = collections.defaultdict(list); GDATES = collections.defaultdict(list); NUMS = collections.defaultdict(collections.Counter)
for r in MREL:
    n, p = get(r); d = PD(p['point in time'])
    for e in p['participant']:
        nm, q = one(e); T = tn(q.get('member of sports team'))
        APPS[(T, cn(nm))].append(d)
        if q.get('sport number') is not None: NUMS[(T, cn(nm))][str(q['sport number'])] += 1
    for e in L(p.get('points/goal scored by')):
        nm, q = one(e)
        if 'own goal' not in json.dumps(q).lower(): GOALS[(tn(q.get('applies to part')), cn(nm))] += 1; GDATES[(tn(q.get('applies to part')), cn(nm))].append(d)
for e in L(WC.get('statistical leader')):
    nm, q = one(e)
    if 'goals' in str(q.get('criterion used')):
        g = GOALS[(tn(q.get('member of sports team')), cn(nm))]; top = max(GOALS.values())
        if q.get('number of points/goals/set scored') != g: log('1_top_scorer_tally_fixed', f'{nm}: {q.get("number of points/goals/set scored")} -> {g} (tournament max {top})'); q['number of points/goals/set scored'] = g; dirty(WCREL)

# ---------- per-player fixes
EQUIV = {'united kingdom': {'england', 'scotland', 'wales', 'northern ireland'}, 'kingdom of the netherlands': {'netherlands'}, 'kingdom of denmark': {'denmark'}, 'people s republic of china': {'china'}, 'united states of america': {'united states'}, 'czechia': {'czech republic'}, 'korea republic': {'south korea'}, 'republic of korea': {'south korea'}, 'cote d ivoire': {'ivory coast'}, 'turkiye': {'turkey'}}
def cit_fits(c, country):
    a_, b_ = cn(c), cn(country)
    return a_ == b_ or b_ in EQUIV.get(a_, set()) or tn(c + " men's national football team") == tn(country + " men's national football team")
def cit_list(p): return [one(e)[0] if isinstance(e, dict) else e for e in L(p.get('country of citizenship'))]
OPEN = date(2100, 1, 1)
for r in PREL:
    n, p = get(r); T = PT[r]; key = (T, cn(n)); TNAME = TEAMNAME.get(T, folder_country(r.split('/')[1]) + " men's national football team")
    country = folder_country(r.split('/')[1]); changed = False
    if isinstance(p.get('date of birth'), list) and len(p['date of birth']) > 1:
        vals = [v for v in p['date of birth'] if isinstance(v, str)]
        keep = ([v for v in vals if not re.search(r'-(01-01|00-00)T', v)] or vals)[0]
        log('4_two_dates_of_birth_resolved', f'{n}: {vals} -> {keep}'); p['date of birth'] = keep; changed = True
    dob = PD(p.get('date of birth')) if isinstance(p.get('date of birth'), str) else (PD(p['date of birth'][0]) if isinstance(p.get('date of birth'), list) and p['date of birth'] else None)
    # 4: schema variants
    for old, new in (('awards received', 'award received'), ('citizenship', 'country of citizenship'), ('facebook username', 'Facebook username'), ('religion', 'religion or worldview')):
        if old in p:
            if new not in p or p[new] in ('', [], {}, None): p[new] = p.pop(old)
            else:
                a_, b_ = L(p[new]), L(p.pop(old)); p[new] = a_ + [x for x in b_ if x not in a_]
            log('4_schema_key_merged', f'{n}: {old} -> {new}'); changed = True
    if 'nationality' in p:
        v = p.pop('nationality'); log('4_schema_key_merged', f'{n}: nationality {v!r} dropped (country of citizenship present)' if p.get('country of citizenship') else f'{n}: nationality {v!r} -> country of citizenship'); changed = True
        if not p.get('country of citizenship'): p['country of citizenship'] = v
    for old in ('marriage date', 'start time of marriage', 'marriage start', 'marriage start time', 'marriage'):
        if old in p:
            v = p.pop(old)
            if isinstance(v, dict):
                if v.get('spouse') and not p.get('spouse'): p['spouse'] = v['spouse']
                v = v.get('start time')
            if v and not p.get('date of marriage'): p['date of marriage'] = v
            log('4_schema_key_merged', f'{n}: {old} -> date of marriage'); changed = True
    for old in ('member of sports team (national)', 'national team', 'member of national team', 'participant in national teams'):
        if old in p:
            have = {tn(one(e)[0] if isinstance(e, dict) else e) for e in L(p.get('member of sports team'))}
            add = [e for e in L(p.pop(old)) if tn(one(e)[0] if isinstance(e, dict) else e) not in have]
            p['member of sports team'] = L(p.get('member of sports team')) + add
            log('4_schema_key_merged', f'{n}: {old} -> member of sports team (+{len(add)})'); changed = True
    if isinstance(p.get('member of sports team'), dict): p['member of sports team'] = [p['member of sports team']]
    # 4: missing date of birth -> year precision, 18 years before first dated club spell
    if not dob:
        starts = [PD(one(e)[1].get('start time')) for e in L(p.get('member of sports team')) if isinstance(e, dict) and isinstance(one(e)[1], dict) and PD(one(e)[1].get('start time'))]
        if starts:
            y = min(starts).year - 18; p['date of birth'] = f'+{y}-00-00T00:00:00Z'; dob = date(y, 1, 1)
            log('4_missing_date_of_birth_added', f'{n}: {p["date of birth"]} (18 years before first club spell)'); changed = True
    # 4: end before start (start repaired from previous spell, then copied to sibling properties)
    mem = [e for e in p.get('member of sports team', []) if isinstance(e, dict) and isinstance(one(e)[1], dict)]
    def sibs(club):
        for k in ('sport number', 'employer', 'league or competition'):
            for e in L(p.get(k)):
                nm_, q_ = one(e)
                if isinstance(q_, dict) and (nm_ == club or q_.get('member of sports team') == club): yield q_
    for e in mem:
        club, q = one(e); s, en = PD(q.get('start time')), PD(q.get('end time'))
        if s and en and en < s:
            prev = [PD(one(x)[1].get('end time')) for x in mem if x is not e and PD(one(x)[1].get('end time')) and PD(one(x)[1]['end time']) < en and 'national' not in one(x)[0].lower()]
            ns = (max(prev) + timedelta(days=1)) if prev and (en - max(prev)).days > 90 else en - timedelta(days=730)
            log('4_end_before_start_fixed', f'{n}: {club} start {s} -> {ns} (end {en})'); q['start time'] = F(ns); changed = True
    for e in mem:   # siblings with end<start: copy the (valid) membership dates for that club
        club, q = one(e)
        for q_ in sibs(club):
            s_, e_ = PD(q_.get('start time')), PD(q_.get('end time'))
            if s_ and e_ and e_ < s_:
                q_['start time'] = q['start time']
                if q.get('end time'): q_['end time'] = q['end time']
                else: q_.pop('end time', None)
                log('4_end_before_start_fixed', f'{n}: {club} sibling property dates copied from membership'); changed = True
    for k in ('sport number', 'employer', 'league or competition'):   # any remaining
        for e in L(p.get(k)):
            nm_, q_ = one(e)
            if isinstance(q_, dict) and PD(q_.get('start time')) and PD(q_.get('end time')) and PD(q_['end time']) < PD(q_['start time']):
                q_.pop('end time'); log('4_end_before_start_fixed', f'{n}: {k} {nm_} impossible end dropped'); changed = True
    # 4: two clubs at once (partial overlap, not a loan) -> earlier spell ends when the later one starts
    clubs = [(e, one(e)[0], PD(one(e)[1].get('start time')), PD(one(e)[1].get('end time')) or OPEN) for e in mem
             if PD(one(e)[1].get('start time')) and 'national' not in one(e)[0].lower() and not re.search(r'under|u-?\d\d|youth|academy|\bB\b|\bII\b|reserves|olympic', one(e)[0], re.I)]
    for a, b in itertools.combinations(sorted(clubs, key=lambda x: x[2]), 2):
        contain = (a[2] <= b[2] and a[3] >= b[3]) or (b[2] <= a[2] and b[3] >= a[3])
        if tn(a[1]) != tn(b[1]) and not contain and (min(a[3], b[3]) - max(a[2], b[2])).days > 60:
            ne = b[2] - timedelta(days=1); q = one(a[0])[1]
            log('4_two_clubs_at_once_fixed', f'{n}: {a[1]} end {q.get("end time", "open")[1:11] if q.get("end time") else "open"} -> {ne} ({b[1]} starts {b[2]})')
            q['end time'] = F(ne)
            for q_ in sibs(a[1]):
                if not q_.get('end time') or PD(q_['end time']) > ne: q_['end time'] = F(ne)
            changed = True
    # 4: career started impossibly young (fictional players only): move date of birth earlier
    # disabled: early spells (age < 15) are academy/youth spells, not errors (user decision 2026-12-12)
    if False and dob and '/real/' not in r and '/fake-real/' not in r and isinstance(p.get('date of birth'), str):
        need = []
        for e in L(p.get('member of sports team')):
            t_, q_ = one(e)
            if not isinstance(q_, dict) or not PD(q_.get('start time')): continue
            youth = bool(re.search(r'under|u-?\d\d|youth|academy|junior|olympic', t_, re.I))
            en_ = PD(q_.get('end time'))
            if en_ and (en_ - dob).days < 15 * 365.25: youth = True      # spell over before 15: junior spell at that club
            if tn(t_).endswith('[NT]') and not youth: continue
            st_ = PD(q_['start time']); yrs = 12 if youth else 15
            need.append(st_.replace(year=st_.year - yrs, day=min(st_.day, 28)))
        wp = PD(p.get('work period (start)')) if isinstance(p.get('work period (start)'), str) else None
        if wp: need.append(wp.replace(year=wp.year - 15, day=min(wp.day, 28)))
        if need and min(need) < dob:
            lim = min(need); nd = date(lim.year, dob.month, min(dob.day, 28))
            if nd > lim: nd = nd.replace(year=nd.year - 1)
            olds, news = p['date of birth'], F(nd)
            s_ = json.dumps(p, ensure_ascii=False).replace(f'"start time": "{olds}"', f'"start time": "{news}"')
            p.clear(); p.update(json.loads(s_)); p['date of birth'] = news
            log('4_date_of_birth_moved_earlier_for_career', f'{n}: {olds[1:11]} -> {nd} (earliest club spell would otherwise start too young)'); dob = nd; changed = True
    # 4: father name that collides with another squad player who is younger / similar age
    fa = p.get('father')
    if isinstance(fa, str) and any(cn(fa) in ROSTER[t] for t in ROSTER):
        other = [ROSTER[t][cn(fa)] for t in ROSTER if cn(fa) in ROSTER[t]][0]
        od = PD(get(other)[1].get('date of birth')) if isinstance(get(other)[1].get('date of birth'), str) else None
        if other != r and (not od or not dob or (dob - od).days < 15 * 365):
            p['father'] = fa + ' Sr.'; log('4_father_name_disambiguated', f'{n}: father {fa} -> {fa} Sr. (was resolving to squad player {get(other)[0]})'); changed = True
    # 3: national team / country consistency with the squad
    snum = [(k, q) for e in L(p.get('sport number')) for k, q in [one(e)] if isinstance(q, dict) and tn(q.get('member of sports team')) == T]
    nts = [(e, one(e)[0], one(e)[1]) for e in L(p.get('member of sports team')) if isinstance(e, dict) and isinstance(one(e)[1], dict)
           and tn(one(e)[0]).endswith('[NT]') and not re.search(r'under|u-?\d\d|olympic|youth|\bB\b|women', one(e)[0], re.I)]
    own = [x for x in nts if tn(x[1]) == T]
    if not own:
        S = min([PD(q.get('start time')) for k, q in snum if PD(q.get('start time'))] or [date(YEAR, 1, 1)])
        for e, t, q in nts:   # another country's senior team still open -> ends before the switch
            if not q.get('end time') or PD(q['end time']) >= S:
                q['end time'] = F(S - timedelta(days=1)); log('3_other_national_team_ended', f'{n}: {t} ends {S - timedelta(days=1)} (switch to {country})')
        wrong_women = [x for x in L(p.get('member of sports team')) if isinstance(x, dict) and 'women' in (one(x)[0] or '').lower()]
        for x in wrong_women: p['member of sports team'].remove(x); log('3_womens_team_membership_removed', f'{n}: {one(x)[0]}')
        p.setdefault('member of sports team', []).append({TNAME: {'start time': F(S)}})
        log('3_national_team_membership_added', f'{n}: {TNAME} from {S}'); changed = True
    elif not any((PD(q.get('start time')) or date(1900, 1, 1)) <= WS and (PD(q.get('end time')) or OPEN) >= WS for e, t, q in own):
        e, t, q = own[-1]; q.pop('end time', None); log('3_national_team_membership_extended', f'{n}: {t} now open through the World Cup'); changed = True
    cfs = p.get('country for sport')
    if cfs is not None and not (isinstance(cfs, str) and tn(cfs + " men's national football team") == T) and not any(tn((one(x)[0] if isinstance(x, dict) else x) + " men's national football team") == T for x in L(cfs)):
        log('3_country_for_sport_fixed', f'{n}: {cfs} -> {country}'); p['country for sport'] = country; changed = True
    elif isinstance(cfs, list) and len(cfs) > 1:
        pass
    if not any(cit_fits(c, country) for c in cit_list(p) if isinstance(c, str)):
        S = min([PD(q.get('start time')) for k, q in snum if PD(q.get('start time'))] or [date(YEAR, 1, 1)])
        p['country of citizenship'] = L(p.get('country of citizenship')) + [{country: {'start time': F(S)}}]
        log('3_citizenship_added', f'{n}: {country} from {S}'); changed = True
    # 2/3: World Cup participation entry and stats from match files
    apps = sorted(APPS.get(key, [])); goals = GOALS.get(key, 0); gd = sorted(GDATES.get(key, []))
    pin = L(p.get('participant in')); wc = [e for e in pin if isinstance(e, dict) and one(e)[0] == WCN]
    if not wc and WCN in pin: pin.remove(WCN)
    if not wc:
        e = {WCN: {}}; pin.append(e); wc = [e]; log('3_world_cup_participation_added', n)
    q = one(wc[0])[1]
    if not isinstance(q, dict): q = {}; wc[0][WCN] = q
    new = dict(q); new['member of sports team'] = TNAME; new['number of matches played/races/starts'] = len(apps); new['number of points/goals/set scored'] = goals
    if new != q:
        if q.get('member of sports team') and tn(q['member of sports team']) != T: log('3_world_cup_team_fixed', f'{n}: {q["member of sports team"]} -> {TNAME}')
        if (q.get('number of matches played/races/starts'), q.get('number of points/goals/set scored')) != (len(apps), goals): log('2_world_cup_stats_fixed', f'{n}: apps {q.get("number of matches played/races/starts")}->{len(apps)}, goals {q.get("number of points/goals/set scored")}->{goals}')
        wc[0][WCN] = new
    p['participant in'] = pin; changed = True
    for prop, val, dates in (('number of matches played/races/starts', len(apps), apps), ('total goals in career', goals, gd)):
        for e in L(p.get(prop)):
            k, qq = one(e)
            if isinstance(qq, dict) and 'World Cup' in str(qq.get('league or competition')):
                nq = {kk: vv for kk, vv in qq.items() if kk not in ('date of the first one', 'date of the latest one', 'point in time')}
                if dates: nq = dict({'date of the first one': F(dates[0]), 'date of the latest one': F(dates[-1]), 'point in time': F(WE)}, **nq)
                if str(k) != str(val) or nq != qq:
                    log('2_world_cup_stat_entry_fixed', f'{n}: {prop} {k} -> {val}, dates {qq.get("date of the first one", "")[1:11]}..{qq.get("date of the latest one", "")[1:11]} -> {dates[0] if dates else "-"}..{dates[-1] if dates else "-"}')
                    e.clear(); e[str(val)] = nq; changed = True
    # 2: shirt number = the number worn in the match files
    if NUMS.get(key):
        num = NUMS[key].most_common(1)[0][0]
        if len(NUMS[key]) > 1: log('2_player_wore_several_numbers', f'{n}: {dict(NUMS[key])} -> {num}')
        ent = [e for e in L(p.get('sport number')) if isinstance(one(e)[1], dict) and tn(one(e)[1].get('member of sports team')) == T]
        if not ent:
            p['sport number'] = L(p.get('sport number')) + [{num: {'start time': F(date(YEAR, 1, 1)), 'member of sports team': TNAME}}]; log('2_shirt_number_added', f'{n}: #{num}'); changed = True
        else:
            for e in ent:
                k, qq = one(e)
                if str(k) != num: log('2_shirt_number_fixed', f'{n}: #{k} -> #{num}'); e.clear(); e[num] = qq; changed = True
    if changed: dirty(r)
# 2: duplicate shirt numbers within a squad: players who never played get a free number
for T, roster in ROSTER.items():
    owner = collections.defaultdict(list)
    for k, r in roster.items():
        for e in L(get(r)[1].get('sport number')):
            num, qq = one(e)
            if isinstance(qq, dict) and tn(qq.get('member of sports team')) == T: owner[str(num)].append((bool(APPS.get((T, k))), k, r, e))
    taken = set(owner)
    for num, lst in owner.items():
        if len(lst) < 2: continue
        lst.sort(key=lambda x: (not x[0], x[1]))   # keep a player who appeared in matches
        for played, k, r, e in lst[1:]:
            if played: log('2_duplicate_number_both_played_UNRESOLVED', f'{T} #{num}: {k}'); continue
            free = next(str(i) for i in range(1, 100) if str(i) not in taken); taken.add(free)
            qq = one(e)[1]; e.clear(); e[free] = qq; dirty(r); log('2_duplicate_shirt_number_fixed', f'{T}: {get(r)[0]} #{num} -> #{free}')
# 3: the same name in two squads -> the copy whose citizenship does not fit its squad gets a distinct name
byname = collections.defaultdict(list)
for r in PREL: byname[cn(get(r)[0])].append(r)
NEWNAME = {'ivan hernandez': 'Iván Hernández Leyva', 'andreas schjelderup': 'Andreas Skjoldborg', 'andreas bratsberg': 'Andreas Bratskov'}
for k, rs in byname.items():
    if len(rs) < 2: continue
    def fits(r): return any(tn(c + " men's national football team") == PT[r] for c in cit_list(get(r)[1]) if isinstance(c, str) and not re.search(r'^\+', c))
    rs = sorted(rs, key=lambda r: (fits(r), r))
    target = rs[0]; old = get(target)[0]; new = NEWNAME.get(k, old + ' Jr.')
    d = DOCS[target][1]; d[new] = d.pop(old); dirty(target); T = PT[target]
    del ROSTER[T][cn(old)]; ROSTER[T][cn(new)] = target
    for r in MREL:
        n, p = get(r)
        for e, side in name_refs(p):
            if side == T and cn(one(e)[0]) == k: rekey(e, new); dirty(r)
    log('3_same_name_in_two_squads_renamed', f'{old} ({T}) -> {new}')

# ---------- write
nfiles = 0
for rel, (raw, doc, isd) in DOCS.items():
    if not isd: continue
    out = json.dumps(doc, ensure_ascii=False, indent=2) + ('\n' if raw.endswith('\n') else '')
    if out == raw: continue
    nfiles += 1
    if APPLY: open(rel, 'w', encoding='utf-8', newline='').write(out)
print(f'{ROOT}: files changed {nfiles} | applied {APPLY}')
for k in sorted(LOG): print(f'  {k}: {len(LOG[k])}')
json.dump(LOG, open(os.path.join(sys.argv[1], f'fixlog_{YEAR}.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
