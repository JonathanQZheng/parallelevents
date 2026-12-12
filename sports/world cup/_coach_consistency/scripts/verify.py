import json,glob,re,sys,collections,itertools
from datetime import date,timedelta
sys.path.insert(0,sys.argv[1]); from norm import tn,cn
OPEN=date(2100,1,1)
import os; os.chdir(sys.argv[2]); WC=date.fromisoformat(sys.argv[3])
def PD(t):
    m=re.match(r'[+-]?(\d{4})-(\d{2})-(\d{2})',t or '') if isinstance(t,str) else None
    return date(int(m[1]),max(1,int(m[2])),max(1,int(m[3]))) if m else None
def L(x): return [x] if isinstance(x,dict) else (x or [])
facts=[]   # (team, coach, start, end, source, entity)
members=collections.defaultdict(list)  # team -> (player, s, e)
noqual=0; malformed=0
for f in glob.glob('players/**/*.json',recursive=True):
    n,p=list(json.load(open(f,encoding='utf-8')).items())[0]
    for e in L(p.get('member of sports team')):
        if isinstance(e,dict):
            for t,q in e.items():
                q=q if isinstance(q,dict) else {}
                s=PD(q.get('start time'))
                if s: members[tn(t)].append((n,s,PD(q.get('end time')) or OPEN))
    for e in L(p.get('head coach')):
        if not isinstance(e,dict) or len(e)!=1: malformed+=1; continue
        c,q=list(e.items())[0]
        if not q.get('member of sports team'): noqual+=1; continue
        facts.append((tn(q['member of sports team']),cn(c),PD(q['start time']),PD(q.get('end time')) or OPEN,'player',n))
for f in glob.glob('coach/*.json'):
    n,p=list(json.load(open(f,encoding='utf-8')).items())[0]
    for e in p['coach of sports team']:
        t,q=list(e.items())[0]; facts.append((tn(t),cn(n),PD(q['start time']),PD(q.get('end time')) or OPEN,'coach',n))
for f in glob.glob('men association football team/*.json'):
    t,p=list(json.load(open(f,encoding='utf-8')).items())[0]
    for e in p['head coach']:
        c,q=list(e.items())[0]; facts.append((tn(t),cn(c),PD(q['start time']),PD(q.get('end time')) or OPEN,'team',t))
print(f'facts: {len(facts)} ({collections.Counter(x[4] for x in facts)}) | player entries w/o team qualifier: {noqual} | malformed: {malformed}')
bad_dates=[x for x in facts if not x[2] or x[3]<=x[2]]; print('facts with missing/inverted dates:',len(bad_dates))
ov=lambda a,b:(min(a[3],b[3])-max(a[2],b[2])).days
# 1) team uniqueness: same team, different coach, overlapping (>=1 day)
byT=collections.defaultdict(list)
for x in facts: byT[x[0]].append(x)
c1=[(a,b) for L_ in byT.values() for a,b in itertools.combinations(L_,2) if a[1]!=b[1] and ov(a,b)>0]
print(f'[1] same team, two different coaches overlapping: {len(c1)} pairs in {len({a[0] for a,b in c1})} teams'); [print('    ',a,'\n     ',b) for a,b in c1[:3]]
# 2) coach uniqueness: same coach, two teams overlapping
byC=collections.defaultdict(list)
for x in facts: byC[x[1]].append(x)
c2=[(a,b) for L_ in byC.values() for a,b in itertools.combinations(L_,2) if a[0]!=b[0] and ov(a,b)>0]
print(f'[2] same coach, two teams overlapping: {len(c2)} pairs, {len({a[1] for a,b in c2})} coaches'); [print('    ',a,'\n     ',b) for a,b in c2[:3]]
# 3) shared across teammates: for every (team, player-day), do teammates on that team at that day name the same coach? sample on the 1st of every month
days=[date(y,m,1) for y in range(WC.year-20,WC.year+1) for m in range(1,13)]
cov_tot=cov_has=0; teamday_multi=0; teamday=0; gaps=collections.Counter()
pf=collections.defaultdict(list)
for x in facts:
    if x[4]=='player': pf[(x[0],x[5])].append(x)
for T,ms in members.items():
    if not any(x[4]=='player' for x in byT.get(T,[])): continue  # team never had any coach info
    for d in days:
        on=[pl for pl,s,e in ms if s<=d<e]
        if len(on)<1: continue
        named=set(); 
        for pl in on:
            cs={x[1] for x in pf.get((T,pl),[]) if x[2]<=d<x[3]}
            cov_tot+=1
            if cs: cov_has+=1; named|=cs
            else: gaps[T]+=1
        if len(on)>=2: teamday+=1; teamday_multi+= len(named)>1
print(f'[3] team-months with >=2 players present: {teamday}; of those where players name different coaches: {teamday_multi}')
print(f'    player-months on a team that has coach info: {cov_tot}; with a head-coach entry: {cov_has} ({cov_has/cov_tot:.1%})')
# 4) locked coach/team facts agree with players at World Cup date
d=WC; off={x[0]:x[1] for x in facts if x[4]=='coach' and '[NT]' in x[0] and x[2]<=d<x[3]}
tf={x[0]:x[1] for x in facts if x[4]=='team' and x[2]<=d<x[3]}
print(f'[4] NT coach at WC: coach-file vs team-file agree {sum(off[t]==tf.get(t) for t in off)}/{len(off)}')
print('bad dates:',bad_dates)
print('teams in [1]:',{a[0] for a,b in c1})
# gaps where the TEAM has a known coach that month (from any source), but this player's file lacks it
known=collections.defaultdict(list)
for x in facts: known[x[0]].append(x)
g_known=0; g_tot=0; kinds=collections.Counter(); players_g=set()
for T,ms in members.items():
    for pl,s,e in ms:
        for d in days:
            if not (s<=d<e): continue
            has={x[1] for x in pf.get((T,pl),[]) if x[2]<=d<x[3]}
            if has: continue
            g_tot+=1
            if any(x[2]<=d<x[3] for x in known.get(T,[])):
                g_known+=1; players_g.add(pl); kinds['national senior' if '[NT]' in T else ('youth/other national' if 'national' in T or re.search(r'u ?\d\d',T) else 'club')]+=1
print(f'player-months with no coach entry: {g_tot}; of which the team HAS a known coach that month: {g_known} ({len(players_g)} players) by kind {dict(kinds)}')
