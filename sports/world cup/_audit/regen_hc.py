# Rebuild players' head-coach lists from the saved canonical coach timeline after membership dates changed.
# usage: python regen_hc.py <scripts_dir> <root> [--apply]
import json, glob, sys, os, re, collections
from datetime import date
sys.path.insert(0, sys.argv[1]); from norm import tn, cn
ROOT = sys.argv[2]; APPLY = '--apply' in sys.argv; os.chdir(ROOT)
OPEN = date(2100, 1, 1)
def PD(t):
    m = re.match(r'[+-]?(\d{4})-(\d{2})-(\d{2})', t or '') if isinstance(t, str) else None
    return date(int(m[1]), max(1, int(m[2])), max(1, int(m[3]))) if m else None
F = lambda d: f'+{d}T00:00:00Z'
def ent(x):
    out = []
    for e in ([x] if isinstance(x, dict) else (x or [])):
        if isinstance(e, dict):
            for n, q in e.items(): out.append((n, q if isinstance(q, dict) else {}))
    return out
ten = json.load(open('_coach_consistency/coach_tenures_by_team.json', encoding='utf-8'))
RT = collections.defaultdict(list)
for team, runs in ten.items():
    for r in runs: RT[tn(team)].append((date.fromisoformat(r['start']), date.fromisoformat(r['end']) if r['end'] else OPEN, r['coach']))
changed = 0
for f in glob.glob('players/**/*.json', recursive=True):
    raw = open(f, encoding='utf-8').read(); d = json.loads(raw); n = list(d)[0]; p = d[n]
    src = os.path.join('_audit', 'backup_before_fixes', f)
    hp = list(json.load(open(src, encoding='utf-8')).values())[0] if os.path.exists(src) else p
    used = {tn(q.get('member of sports team')) for c, q in ent(hp.get('head coach'))}
    new = []
    for t, q in ent(p.get('member of sports team')):
        T = tn(t); ms = PD(q.get('start time'))
        if not ms or (T not in used and (T.endswith('[NT]') or 'national' in T)): continue
        me = PD(q.get('end time')) or OPEN
        for s0, e0, c in sorted(RT.get(T, [])):
            s, e = max(ms, s0), min(me, e0)
            if (e - s).days > 0:
                x = {'start time': F(s)}
                if e < OPEN: x['end time'] = F(e)
                x['member of sports team'] = t
                new.append({c: x})
    new.sort(key=lambda x: list(x.values())[0]['start time'])
    if new != (p.get('head coach') or []) and (new or p.get('head coach')):
        changed += 1
        if APPLY:
            p['head coach'] = new
            open(f, 'w', encoding='utf-8', newline='').write(json.dumps(d, ensure_ascii=False, indent=2) + ('\n' if raw.endswith('\n') else ''))
print(f'{ROOT}: head-coach lists rebuilt {changed} | applied {APPLY}')
