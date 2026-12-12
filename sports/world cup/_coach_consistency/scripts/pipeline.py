# Head-coach consistency pipeline for a World Cup KG folder.
# usage: python pipeline.py <root> <wc-date YYYY-MM-DD> [--apply]
# Run on ORIGINAL data (it backs up to <root>/_coach_consistency/backup_original on first run and always reads from the backup).
import json, glob, sys, os, re, shutil, random, itertools, collections
from datetime import date, timedelta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from norm import tn, cn

ROOT = sys.argv[1]; WC = date.fromisoformat(sys.argv[2]); APPLY = '--apply' in sys.argv
OUT = os.path.join(ROOT, '_coach_consistency'); BK = os.path.join(OUT, 'backup_original')
OPEN = date(2100, 1, 1); MIN = date(1900, 1, 1)
DIRS = ['players', 'coach', "men association football team"]
os.makedirs(OUT, exist_ok=True)
if not os.path.isdir(BK):
    for d in DIRS: shutil.copytree(os.path.join(ROOT, d), os.path.join(BK, d))
log = []

def PD(t):
    m = re.match(r'[+-]?(\d{4})-(\d{2})-(\d{2})', t or '') if isinstance(t, str) else None
    return date(int(m[1]), max(1, int(m[2])), max(1, int(m[3]))) if m else None
F = lambda d: f'+{d}T00:00:00Z'
def L(x): return [x] if isinstance(x, dict) else (x or [])
def ent(x):
    out = []
    for e in L(x):
        if isinstance(e, dict):
            for n, q in e.items(): out.append((n, q if isinstance(q, dict) else {}))
        elif isinstance(e, str): out.append((e, {}))
    return out
def load(rel):
    raw = open(os.path.join(BK, rel), encoding='utf-8').read(); return raw, json.loads(raw)
def save(rel, d, raw):
    if APPLY:
        open(os.path.join(ROOT, rel), 'w', encoding='utf-8', newline='').write(
            json.dumps(d, ensure_ascii=False, indent=2) + ('\n' if raw.endswith('\n') else ''))
def rels(d): return sorted(os.path.relpath(f, BK) for f in glob.glob(os.path.join(BK, d, '**', '*.json'), recursive=True))
isnt = lambda T: T.endswith('[NT]')

# ---------- 1. national-team coaches: make careers consistent, keep NT stint through the WC
coachdocs = {}; ntst = {}
for rel in rels('coach'):
    raw, d = load(rel); n, p = list(d.items())[0]
    st = [(list(e)[0], list(e.values())[0]) for e in p['coach of sports team']]
    for t, q in st:   # inverted dates: assume end-year typo, end = start + 2y (same month/day as given end)
        if q.get('end time') and PD(q['end time']) < PD(q['start time']):
            e0, s0 = PD(q['end time']), PD(q['start time'])
            new = date(s0.year + 2, e0.month, min(e0.day, 28)); log.append(f'{n}: {t} end {e0} < start {s0}; end -> {new}'); q['end time'] = F(new)
    fin = [x for x in st if isnt(tn(x[0])) and 'end time' not in x[1]]
    assert len(fin) == 1, (n, fin)
    ft, fq = fin[0]
    for _ in range(10):
        changed = False
        later = [x for x in st if x is not fin[0] and PD(x[1]['start time']) >= PD(fq['start time'])]
        # an earlier job that would be cut to < 90 days -> NT starts after it instead
        short = [x for x in st if x is not fin[0] and PD(x[1]['start time']) < PD(fq['start time'])
                 and x[1].get('end time') and PD(x[1]['end time']) >= PD(fq['start time'])
                 and (PD(fq['start time']) - PD(x[1]['start time'])).days < 90]
        if later or short:
            new = max(PD(x[1]['end time']) for x in later + short) + timedelta(days=1)
            log.append(f"{n}: senior NT start {fq['start time'][1:11]} -> {new}"); fq['start time'] = F(new); changed = True
        if not changed: break
    seq = sorted(st, key=lambda x: PD(x[1]['start time']))
    for a, b in zip(seq, seq[1:]):
        nb = PD(b[1]['start time'])
        if 'end time' not in a[1] or PD(a[1]['end time']) >= nb:
            log.append(f"{n}: {a[0]} end {a[1].get('end time', 'open')[1:11]} -> {nb - timedelta(days=1)} (next: {b[0]})")
            a[1]['end time'] = F(nb - timedelta(days=1))
    assert PD(fq['start time']) <= WC
    ntst[tn(ft)] = (n, [(x[1]['start time'], x[1].get('end time')) for x in seq if tn(x[0]) == tn(ft)])
    coachdocs[rel] = (raw, d, n, seq)
teamdocs = {}
for rel in rels("men association football team"):
    raw, d = load(rel); t, p = list(d.items())[0]
    coach, stints = ntst[tn(t)]
    old = [e for e in p['head coach'] if cn(list(e)[0]) == cn(coach)]
    key = list(old[0])[0] if old else coach
    new = [{key: dict({'start time': s}, **({'end time': e} if e else {}))} for s, e in stints]
    if json.dumps(old) != json.dumps(new):
        log.append(f"{t}: {coach} {[list(x.values())[0].get('start time', '')[1:11] for x in old]} -> {[(s[1:11], (e or '')[1:11]) for s, e in stints]}")
        p['head coach'] = [e for e in p['head coach'] if cn(list(e)[0]) != cn(coach)] + new
    teamdocs[rel] = (raw, d, t)

# ---------- 2. facts
recs = []
locked = []
for rel, (raw, d, n, seq) in coachdocs.items():
    for t, q in seq: locked.append(dict(T=tn(t), team=t, C=cn(n), coach=n, S=PD(q['start time']), E=PD(q.get('end time')) or OPEN))
for rel, (raw, d, t) in teamdocs.items():
    for c, q in ent(d[t]['head coach']):
        locked.append(dict(T=tn(t), team=t, C=cn(c), coach=c, S=PD(q.get('start time')) or MIN, E=PD(q.get('end time')) or OPEN))
lockname = {}
for r in locked: lockname.setdefault(r['C'], r['coach'])
players = {}
nested = 0
for rel in rels('players'):
    raw, d = load(rel); n, p = list(d.items())[0]; players[rel] = (raw, d, n)
    mem = [(t, PD(q.get('start time')), PD(q.get('end time')) or OPEN) for t, q in ent(p.get('member of sports team'))]
    hcs = []
    for c, q in ent(p.get('head coach')):
        if q and all(isinstance(v, dict) for v in q.values()) and not any(k in q for k in ('start time', 'end time', 'member of sports team')):
            nested += 1
            for c2, q2 in q.items(): hcs.append((c2, dict(q2, **{'member of sports team': c})))
        else: hcs.append((c, q))
    starts = sorted({PD(q.get('start time')) for c, q in hcs if PD(q.get('start time'))})
    for c, q in hcs:
        s = PD(q.get('start time')); e = PD(q.get('end time'))
        if not s: continue
        if not e:
            nx = [x for x in starts if x > s]; e = nx[0] if nx else OPEN
        team = q.get('member of sports team'); cs, ce = s, e
        if not team:
            cands = []
            for t, ms, me in mem:
                if not ms: continue
                ov = (min(e, me) - max(s, ms)).days
                if ov > 0: cands.append((ov, not isnt(tn(t)), t, max(s, ms), min(e, me)))
            pool = [x for x in cands if x[1]] or cands
            if not pool: continue
            pool.sort(reverse=True); _, _, team, cs, ce = pool[0]
        if ce > cs: recs.append(dict(T=tn(team), team=team, C=cn(c), coach=c, S=cs, E=ce, file=rel))

# ---------- 3. timeline: locked wins; elsewhere majority of player votes (locked names excluded)
LT = collections.defaultdict(list)
for r in locked: LT[r['T']].append(r)
VT = collections.defaultdict(list)
for r in recs:
    if r['C'] not in lockname: VT[r['T']].append(r)
runs = []
for T in set(LT) | set(VT):
    pts = sorted({x for r in VT[T] + LT[T] for x in (r['S'], r['E'])})
    segs = []
    for a, b in zip(pts, pts[1:]):
        lk = [r for r in LT[T] if r['S'] <= a and r['E'] >= b]
        if lk: c, lkd = lk[0]['C'], True
        else:
            v = collections.Counter(r['C'] for r in VT[T] if r['S'] <= a and r['E'] >= b)
            if not v: continue
            c, lkd = max(v.items(), key=lambda x: (x[1], x[0]))[0], False
        if segs and segs[-1][2] == c and segs[-1][1] == a: segs[-1][1] = b
        else: segs.append([a, b, c, lkd])
    ch = True
    while ch:
        ch = False
        for i, s in enumerate(segs):
            if s[3] or (s[1] - s[0]).days >= 45: continue
            nb = [j for j in (i - 1, i + 1) if 0 <= j < len(segs) and not segs[j][3] and (segs[j][0] == s[1] or segs[j][1] == s[0])]
            if nb:
                n_ = segs[nb[0]]; n_[0] = min(n_[0], s[0]); n_[1] = max(n_[1], s[1]); segs.pop(i); ch = True; break
        m = []
        for s in segs:
            if m and m[-1][2] == s[2] and m[-1][1] == s[0]: m[-1][1] = s[1]
            else: m.append(s)
        segs = m
    for a, b, c, lkd in segs: runs.append(dict(T=T, S=a, E=b, orig=c, locked=lkd))
byc = collections.defaultdict(list)
for r in runs:
    if not r['locked']: byc[r['orig']].append(r)
for c, Ls in byc.items():
    Ls.sort(key=lambda r: r['S']); ends = []
    for r in Ls:
        for k, last in enumerate(ends):
            if r['S'] >= last: r['ident'] = (c, k); ends[k] = r['E']; break
        else: r['ident'] = (c, len(ends)); ends.append(r['E'])
random.seed(WC.year)
existing = {r['C'] for r in recs} | set(lockname)
for f in glob.glob(os.path.join(ROOT, '**', '*.json'), recursive=True):
    if '_coach_consistency' in f: continue
    try: existing.add(cn(list(json.load(open(f, encoding='utf-8')).keys())[0]))
    except Exception: pass
GIVEN = 'Aurel Benedek Caius Dorian Emeric Fabrizio Gaspard Hektor Ilario Joaquim Kasimir Lorcan Mattis Nando Oriol Pascoe Quillon Silvan Tarik Ulric Valentin Wendel Yorick Zoran Anselm Bastien Cyprian Desmond Eliseo Florin Gideon Horatio Ivo Jarek Kenji Leandro Mirko Niklas Osric Piet Radu Soren Teodor Umberto Vitor Wilmer Xaver Yannick Zeno Akira Bram Cosmin Emil Farid Goran Idris Jovan Kofi Lior Marek Nuno Omar Paolo Rasmus Sandro Tiago Viggo Wouter Yusuf'.split()
PRE = 'Vel Dar Mor Kast Bren Lund Tor Fal Ost Ruv Sel Cor Hald Ber Quin Zav Ner Pell Gal Tav Rond Vask Dell Strom Lar Mend Sav Ard Frel Wend'.split()
SUF = 'enko ovic ardi strom ani eiro berg ez escu ard ens inho ov etti aga ssen mann ier oza ell urek anu ich ola sma ville ovski ado hoff ini'.split()
used = set(existing); idname = {}
def make():
    while True:
        n = f'{random.choice(GIVEN)} {random.choice(PRE)}{random.choice(SUF)}'
        if cn(n) not in used: used.add(cn(n)); return n
for r in sorted(runs, key=lambda r: (str(r.get('ident')), r['T'], r['S'])):
    if r['locked']: r['coach'] = lockname[r['orig']]
    else:
        if r['ident'] not in idname: idname[r['ident']] = make()
        r['coach'] = idname[r['ident']]

# ---------- 4. rebuild each player's head coach: teams they had coach info for + every dated club membership
runsT = collections.defaultdict(list)
for r in runs: runsT[r['T']].append(r)
usedT = collections.defaultdict(set)
for r in recs: usedT[r['file']].add(r['T'])
repl = []; nchanged = 0
fmt = lambda d: None if d >= OPEN else str(d)
for rel, (raw, d, n) in players.items():
    p = d[n]; new = []
    for t, q in ent(p.get('member of sports team')):
        T = tn(t); ms = PD(q.get('start time'))
        if not ms: continue
        if T not in usedT[rel] and (isnt(T) or 'national' in T): continue   # national/youth teams only if the player already listed them
        me = PD(q.get('end time')) or OPEN
        for r in sorted(runsT[T], key=lambda r: r['S']):
            s, e = max(ms, r['S']), min(me, r['E'])
            if (e - s).days > 0:
                x = {'start time': F(s)}
                if e < OPEN: x['end time'] = F(e)
                x['member of sports team'] = t
                new.append({r['coach']: x})
    new.sort(key=lambda x: list(x.values())[0]['start time'])
    if not new and not p.get('head coach'): continue
    repl.append(dict(file=rel.replace('\\', '/'), player=n, original_head_coach=p.get('head coach'), new_head_coach=new))
    if new != p.get('head coach'):
        nchanged += 1
        if 'head coach' in p: p['head coach'] = new
        else: p['head coach'] = new
        save(rel, d, raw)
for rel, (raw, d, n, seq) in coachdocs.items(): save(rel, d, raw)
for rel, (raw, d, t) in teamdocs.items(): save(rel, d, raw)
disp = collections.defaultdict(collections.Counter)
for r in recs + locked: disp[r['T']][r['team']] += 1
disp = {t: c.most_common(1)[0][0] for t, c in disp.items()}
ten = {}
for r in sorted(runs, key=lambda r: (disp[r['T']], r['S'])):
    ten.setdefault(disp[r['T']], []).append(dict(coach=r['coach'], start=str(r['S']), end=fmt(r['E']), locked=r['locked'], replaces=None if r['locked'] else r['orig']))
byn = collections.defaultdict(list)
for r in runs: byn[r['coach']].append(r)
json.dump(ten, open(os.path.join(OUT, 'coach_tenures_by_team.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
json.dump({n: [dict(team=disp[r['T']], start=str(r['S']), end=fmt(r['E'])) for r in sorted(Ls, key=lambda r: r['S'])] for n, Ls in sorted(byn.items())},
          open(os.path.join(OUT, 'coaches.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
json.dump(repl, open(os.path.join(OUT, 'head_coach_replacements.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
open(os.path.join(OUT, 'national_coach_changes.txt'), 'w', encoding='utf-8').write('\n'.join(log) + '\n')
print(f'{ROOT}: national-coach edits {len(log)} | nested-format players {nested} | player coach facts {len(recs)} | runs {len(runs)} | coaches {len(byn)} | players changed {nchanged} | applied {APPLY}')
