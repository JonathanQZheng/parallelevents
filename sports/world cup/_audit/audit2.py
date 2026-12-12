# Broad consistency audit of a World Cup KG folder. usage: python audit2.py <scripts_dir> <root>
import json, glob, sys, os, re, collections, itertools
from datetime import date
sys.path.insert(0, sys.argv[1]); from norm import tn as _tn, cn as _cn, strip
def tn(x):
    if isinstance(x, list): x = x[0] if x else ""
    t = _tn(x) if isinstance(x, str) else ""
    return {"united states of america [NT]": "united states [NT]", "people s republic of china [NT]": "china [NT]", "china pr [NT]": "china [NT]", "korea republic [NT]": "south korea [NT]"}.get(t, t)
def cn(x):
    if isinstance(x, list): x = x[0] if x else ""
    return _cn(x) if isinstance(x, str) else ""
os.chdir(sys.argv[2])
R = collections.defaultdict(list)       # check -> list of example strings
N = collections.Counter()               # check -> denominator
def bad(k, msg): R[k].append(msg)
def PD(t):
    m = re.match(r'[+-]?(\d{4})-(\d{2})-(\d{2})', t or '') if isinstance(t, str) else None
    return (int(m[1]), int(m[2]), int(m[3])) if m else None
def D(t):
    x = PD(t); return date(x[0], max(1, x[1]), max(1, x[2])) if x else None
def L(x): return [x] if isinstance(x, dict) else (x if isinstance(x, list) else ([] if x in (None, '') else [x]))
def ent(x):
    out = []
    for e in L(x):
        if isinstance(e, dict):
            for n, q in e.items(): out.append((n, q if isinstance(q, dict) else {}))
        elif isinstance(e, str): out.append((e, {}))
    return out
def load(f): return list(json.load(open(f, encoding='utf-8')).items())[0]
YEAR = max(int(y) for y in re.findall(r'(20\d\d) FIFA World Cup', ' '.join(os.listdir('main'))))
WCNAME = f'{YEAR} FIFA World Cup'
_, wc = load(f'main/{WCNAME}.json')
WS, WE = D(wc['start time']), D(wc['end time'])
def MNO(n):
    m=re.search(r'Match (\d+)',n)
    return int(m[1]) if m else (103 if 'third place' in n.lower() else 104)
def team_of_folder(folder):
    c = re.sub(rf'^{YEAR} | National Football Team$', '', folder); c = re.sub(r'^\d{4} ', '', c)
    return tn(c + " men's national football team")

# ---------------- players
players = {}   # cn(name) -> list of dicts
squad = collections.defaultdict(set)
for f in glob.glob('players/**/*.json', recursive=True):
    n, p = load(f); folder = f.replace('\\', '/').split('/')[1]
    T = team_of_folder(folder)
    players.setdefault(cn(n), []).append(dict(name=n, p=p, T=T, f=f)); squad[T].add(cn(n))
N['players'] = sum(len(v) for v in players.values())
for k, v in players.items():
    if len(v) > 1: bad('P_duplicate_player_name', f"{v[0]['name']}: {[x['f'] for x in v]}")
for T, s in squad.items():
    N['squads'] += 1
    if not 23 <= len(s) <= 26: bad('P_squad_size_outside_23_26', f'{T}: {len(s)}')
# ---------------- matches
matches = []
for f in glob.glob('matches/*.json'):
    n, p = load(f); matches.append((n, p))
matches.sort(key=lambda x: MNO(x[0]))
appear = collections.Counter(); goals_ev = collections.Counter(); app_team = collections.defaultdict(set)
pdates = collections.defaultdict(list)
refday = collections.defaultdict(list); venueday = collections.defaultdict(list)
results = {}   # match no -> (teamA, teamB, gA, gB, winner)
SO_KEYS = ('penalty shootout goals', 'number of penalty goals scored', 'number of penalty goals')
so_keys_used = collections.Counter()
total_goals = 0; total_att = 0
for n, p in matches:
    no = MNO(n); N['matches'] += 1
    teams = ent(p['participating team']); Ts = [tn(t) for t, _ in teams]
    g = {tn(t): q.get('number of points/goals/set scored') for t, q in teams}
    so = {}
    for t, q in teams:
        for k in SO_KEYS:
            if k in q: so[tn(t)] = q[k]; so_keys_used[k] += 1
    total_goals += sum(v for v in g.values() if isinstance(v, int)); total_att += p.get('attendance', 0) or 0
    d = D(p.get('point in time'))
    sd = list(p['start time'])[0] if isinstance(p.get('start time'), dict) else p.get('start time')
    if D(sd) != d: bad('M_start_time_vs_point_in_time', f'{n}: {sd} vs {p.get("point in time")}')
    if not (WS <= d <= WE): bad('M_date_outside_tournament', f'{n}: {d}')
    # title teams vs participating teams
    tt = re.search(r', (.+) v (.+)$', n)
    if tt and {tn(tt[1] + " men's national football team"), tn(tt[2] + " men's national football team")} != set(Ts):
        bad('M_title_vs_participating_team', f'{n}: {Ts}')
    # goal events per team
    ev = collections.Counter()
    for s, q in ent(p.get('points/goal scored by')):
        side = tn(q.get('applies to part', '')); ev[side] += 1; N['goal_events'] += 1
        own = 'own goal' in json.dumps(q).lower()
        goals_ev[cn(s)] += 0 if own else 1
        if side not in Ts: bad('M_goal_for_team_not_in_match', f'{n}: {s} -> {q.get("applies to part")}')
        if not own and cn(s) in players and all(x['T'] != side for x in players[cn(s)]): bad('M_scorer_not_in_scoring_team_squad', f'{n}: {s} scored for {side}; squad {players[cn(s)][0]["T"]}')
        if cn(s) not in players: bad('M_scorer_not_a_known_player', f'{n}: {s} ({side})')
        mt = re.match(r'(\d+)', str(q.get('match time of event', '')))
        iv = q.get('match interval', '')
        if mt:
            m_ = int(mt[1])
            if 'extra' in iv: ok_ = 90 <= m_ <= 135
            else: ok_ = not (('first half' in iv and m_ > 45 + 15) or ('second half' in iv and not 45 <= m_ <= 90 + 15))
            if not ok_:
                bad('M_goal_minute_vs_half', f'{n}: {s} {q.get("match time of event")} {iv}')
    for t in Ts:
        N['team_scores'] += 1
        if g.get(t) != ev.get(t, 0): bad('M_score_vs_goal_events', f'{n}: {t} score {g.get(t)} but {ev.get(t, 0)} goal events')
    # participants
    parts = ent(p.get('participant'))
    seen = collections.Counter(); nums = collections.defaultdict(list); seen_names = set()
    for s, q in parts:
        side = tn(q.get('member of sports team', '')); seen[side] += 1; N['participants'] += 1
        if cn(s) in seen_names: bad('M_participant_listed_twice', f'{n}: {s}')
        seen_names.add(cn(s))
        appear[cn(s)] += 1; app_team[cn(s)].add(side); pdates[cn(s)].append((d, n))
        nums[side].append(q.get('sport number'))
        if cn(s) not in players: bad('M_participant_not_a_known_player', f'{n}: {s} ({side})')
        elif all(x['T'] != side for x in players[cn(s)]): bad('M_participant_team_vs_squad', f'{n}: {s} for {side}; squad {players[cn(s)][0]["T"]}')
        else:
            # shirt number vs player file's national-team sport number
            pl = players[cn(s)][0]['p']
            nt = [str(k) for k, qq in ent(pl.get('sport number')) if tn(qq.get('member of sports team', '')) == side]
            if nt and q.get('sport number') is not None and str(q['sport number']) not in nt: bad('M_shirt_number_vs_player_file', f'{n}: {s} wears {q["sport number"]} in match, player file says {nt}')
    for t in Ts:
        if not 11 <= seen.get(t, 0) <= 16: bad('M_participants_per_team_not_11_16', f'{n}: {t} has {seen.get(t, 0)}')
        dup = [x for x, c in collections.Counter(nums[t]).items() if c > 1 and x is not None]
        if dup: bad('M_duplicate_shirt_numbers_in_match', f'{n}: {t} numbers {dup}')
    stray = set(seen) - set(Ts)
    if stray: bad('M_participant_team_not_in_match', f'{n}: {stray}')
    # winner
    a, b = Ts; w = tn(p['winner']) if isinstance(p.get('winner'), str) else None
    exp = a if g[a] > g[b] else b if g[b] > g[a] else None
    if exp is None and so: exp = a if so.get(a, 0) > so.get(b, 0) else b if so.get(b, 0) > so.get(a, 0) else None
    stage = p.get('part of', '')
    if exp is None and 'Group' in stage:
        if w not in (None, '', 'draw') and 'draw' not in str(p.get('winner')).lower(): bad('M_winner_on_draw', f'{n}: {g} winner={p.get("winner")}')
    elif w != exp: bad('M_winner_vs_score', f'{n}: score {g} shootout {so} winner={p.get("winner")}')
    if 'knockout' in stage and g[a] == g[b] and not so: bad('M_knockout_draw_without_shootout', f'{n}: {g}')
    # shootout takers vs stated shootout goals
    sok = p.get('penalty shoot-out') or p.get('penalty shootout')
    if sok:
        for t, lst in sok.items():
            sc = sum(1 for e in lst for _, q in e.items() if q.get('result') == 'scored')
            if so.get(tn(t)) != sc: bad('M_shootout_takers_vs_goals', f'{n}: {t} {sc} scored by takers vs {so.get(tn(t))}')
            for e in lst:
                for s in e:
                    if cn(s) not in {cn(x) for x, q in parts if tn(q.get('member of sports team', '')) == tn(t)}: bad('M_shootout_taker_not_participant', f'{n}: {s}')
    # referees / venue
    for r, q in ent(p.get('referee')): refday[(cn(r), d)].append(n)
    venueday[(p.get('location'), d)].append(n)
    if p.get('location') not in wc.get('location', []): bad('M_venue_not_in_tournament_venues', f'{n}: {p.get("location")}')
    pom = [s for s, q in ent(p.get('statistical leader')) if 'player of the match' in str(q.get('criterion used'))]
    for s in pom:
        if cn(s) not in {cn(x) for x, _ in parts}: bad('M_player_of_match_not_participant', f'{n}: {s}')
    results[no] = (a, b, g[a], g[b], exp, stage, d, n)
for k, v in refday.items():
    if len(v) > 1: bad('M_official_two_matches_same_day', f'{k[0]} {k[1]}: {v}')
for k, v in venueday.items():
    if len(v) > 1: bad('M_venue_two_matches_same_day', f'{k}: {v}')
for k, v in pdates.items():
    c = collections.Counter(x[0] for x in v)
    for dd, cc in c.items():
        if cc > 1: bad('M_player_two_matches_same_day', f'{k} {dd}')
    if len(app_team[k]) > 1: bad('M_player_for_two_teams', f'{k}: {app_team[k]}')
refs = {cn(load(f)[0]) for f in glob.glob('referees/*.json')}
for (r, d) in refday:
    N['officials'] += 0
missing_ref = {r for (r, d) in refday if r not in refs}
for r in sorted(missing_ref): bad('M_official_without_referee_file', r)
N['officials'] = len({r for r, d in refday})
# ---------------- group tables
for f in sorted(glob.glob('main/*Group *.json')):
    n, p = load(f); N['groups'] += 1
    ms = [results[MNO(m)] for m in (p.get('has part(s)') or p.get('has part(s') or [])]
    calc = collections.defaultdict(lambda: collections.Counter())
    for a, b, ga, gb, w, *_ in ms:
        for t, gf, gc in ((a, ga, gb), (b, gb, ga)):
            c = calc[t]; c['P'] += 1; c['GF'] += gf; c['GA'] += gc; c['W' if gf > gc else 'L' if gf < gc else 'D'] += 1
    stated = {tn(t): q for t, q in ent(p['participating team'])}
    if set(stated) != set(calc): bad('G_teams_vs_group_matches', f'{n}: {set(stated) ^ set(calc)}')
    for t, q in stated.items():
        c = calc.get(t, {})
        for key, ck in (('number of matches played/races/starts', 'P'), ('number of wins', 'W'), ('number of draws/ties', 'D'), ('number of losses', 'L'), ('number of points/goals/set scored', 'GF'), ('number of points/goals conceded', 'GA')):
            N['group_cells'] += 1
            if q.get(key) != c.get(ck, 0): bad('G_table_vs_match_results', f'{n}: {t} {key} stated {q.get(key)} computed {c.get(ck, 0)}')
    pts = {t: 3 * c['W'] + c['D'] for t, c in calc.items()}
    order = sorted(calc, key=lambda t: (-pts[t], -(calc[t]['GF'] - calc[t]['GA']), -calc[t]['GF']))
    for i, t in enumerate(order):
        if t in stated and stated[t].get('ranking') != i + 1:
            # ties on pts+GD+GF are ambiguous; only flag clear cases
            o = order[i - 1] if i else None
            bad('G_ranking_vs_points', f'{n}: {t} ranked {stated[t].get("ranking")} but {pts[t]} pts, GD {calc[t]["GF"] - calc[t]["GA"]} -> position {i + 1}')
    for m in (p.get('has part(s)') or p.get('has part(s') or []):
        mm = results[MNO(m)]
        if mm[5] != n: bad('G_match_part_of_mismatch', f'{m}: part of {mm[5]} but listed in {n}')
        if not (D(p['start time']) <= mm[6] <= D(p['end time'])): bad('G_match_date_outside_group_window', f'{m}: {mm[6]} not in {p["start time"][1:11]}..{p["end time"][1:11]}')
# ---------------- knockout progression
ko = sorted(k for k, v in results.items() if 'knockout' in v[5] or k > 72)
winners = {k: results[k][4] for k in ko}; losers = {k: ({results[k][0], results[k][1]} - {results[k][4]}).pop() if results[k][4] else None for k in ko}
group_q = set()
for k, v in results.items():
    if k <= 72: pass
tables = {}
for f in glob.glob('main/*Group *.json'):
    n, p = load(f)
    for t, q in ent(p['participating team']): tables[tn(t)] = q.get('ranking')
r32 = [k for k in ko if k <= 88]; r16 = [k for k in ko if 89 <= k <= 96]; qf = [k for k in ko if 97 <= k <= 100]; sf = [k for k in ko if 101 <= k <= 102]
for k in r32:
    for t in results[k][:2]:
        if tables.get(t) not in (1, 2, 3): bad('K_r32_team_not_top3_in_group', f'Match {k}: {t} group rank {tables.get(t)}')
def prev_round(rnd, nxt):
    w = {winners[k] for k in rnd}
    for k in nxt:
        for t in results[k][:2]:
            if t not in w: bad('K_team_advanced_without_winning_previous_round', f'{results[k][7]}: {t}')
prev_round(r32, r16); prev_round(r16, qf); prev_round(qf, sf)
final = [k for k in ko if results[k][7].endswith('final') or k == max(ko)]
sfw = {winners[k] for k in sf}; sfl = {losers[k] for k in sf}
fin = results[max(ko)]
if set(fin[:2]) != sfw: bad('K_final_teams_vs_semifinal_winners', f'{fin[7]}: {fin[:2]} vs SF winners {sfw}')
third = [k for k in ko if set(results[k][:2]) == sfl]
if not third: bad('K_no_third_place_match_between_sf_losers', f'SF losers {sfl}; matches 103: {results.get(103, ("?",))[:2]}')
tw = tn(list(wc['winner'])[0] if isinstance(wc.get('winner'), dict) else wc.get('winner', ''))
if tw != fin[4]: bad('K_tournament_winner_vs_final', f'{tw} vs final winner {fin[4]}')
played = collections.Counter()
for k, v in results.items(): played[v[0]] += 1; played[v[1]] += 1
# ---------------- tournament totals / leaders
if str(len(matches)) != str(wc.get('number of matches played/races/starts')): bad('T_match_count', f'{len(matches)} vs {wc.get("number of matches played/races/starts")}')
if str(total_goals) != str(wc.get('number of points/goals/set scored')): bad('T_total_goals_vs_matches', f'sum of match scores {total_goals} vs stated {wc.get("number of points/goals/set scored")}')
if str(total_att) != str(wc.get('attendance')): bad('T_total_attendance_vs_matches', f'sum {total_att} vs stated {wc.get("attendance")}')
top = goals_ev.most_common(5)
for s, q in ent(wc.get('statistical leader')):
    if cn(s) not in players: bad('T_award_winner_not_a_known_player', f'{s} ({q.get("criterion used")})')
    elif q.get('member of sports team') and all(x['T'] != tn(q['member of sports team']) for x in players[cn(s)]): bad('T_award_winner_team_mismatch', s)
    if 'goals' in str(q.get('criterion used')):
        if q.get('number of points/goals/set scored') != goals_ev[cn(s)] or goals_ev[cn(s)] < top[0][1]: bad('T_golden_boot_vs_match_goals', f'{s} stated {q.get("number of points/goals/set scored")}, match files {goals_ev[cn(s)]}; top scorers {top}')
# ---------------- player-level WC stats vs matches, dates, identity
for k, v in players.items():
    for x in v:
        p = x['p']; n = x['name']
        wcp = [q for t, q in ent(p.get('participant in')) if t == WCNAME]
        if not wcp: bad('P_no_world_cup_participation', f"{n} ({x['f']})")
        else:
            q = wcp[0]; N['player_wc_stats'] += 1
            mp = q.get('number of matches played/races/starts'); gs = q.get('number of points/goals/set scored')
            if mp is not None and mp != appear[k]: bad('P_wc_matches_vs_match_files', f'{n}: file {mp}, appears in {appear[k]} matches (team played {played[x["T"]]})')
            if isinstance(mp, int) and mp > played[x['T']]: bad('P_wc_matches_more_than_team_played', f'{n}: {mp} > {played[x["T"]]}')
            if gs is not None and gs != goals_ev[k]: bad('P_wc_goals_vs_match_files', f'{n}: file {gs}, match files {goals_ev[k]}')
            if q.get('member of sports team') and tn(q['member of sports team']) != x['T']: bad('P_wc_team_vs_squad_folder', f"{n}: {q['member of sports team']} vs {x['T']}")
        for key in ('total goals in career', 'number of matches played/races/starts'):
            for val, q in ent(p.get(key)):
                if 'World Cup' in str(q.get('league or competition')):
                    for dk in ('date of the first one', 'date of the latest one'):
                        dd = D(q.get(dk))
                        if dd and not (WS <= dd <= WE): bad('P_wc_stat_dates_outside_tournament', f'{n}: {key} {dk} {dd} (tournament {WS}..{WE})')
        # national team membership at WC
        nt = [(t, q) for t, q in ent(p.get('member of sports team')) if tn(t) == x['T']]
        if not nt: bad('P_no_membership_in_own_national_team', n)
        else:
            ok = any((D(q.get('start time')) or date(1900, 1, 1)) <= WS and (D(q.get('end time')) or date(2100, 1, 1)) >= WS for t, q in nt)
            if not ok: bad('P_national_membership_not_covering_wc', f'{n}: {[(q.get("start time"), q.get("end time")) for t, q in nt]}')
        # dates
        dob = D(p.get('date of birth'))
        if dob:
            age = (WS - dob).days / 365.25
            if not 16 <= age <= 45: bad('P_age_at_wc_implausible', f'{n}: {age:.1f}')
            for t, q in ent(p.get('member of sports team')):
                s = D(q.get('start time'))
                if s and (s - dob).days / 365.25 < 12 and not re.search(r'under|u-?1\d|youth|academy|junior', t, re.I): bad('P_club_membership_before_age_12', f'{n}: {t} at {(s - dob).days / 365.25:.1f}')
            for t, q in ent(p.get('award received')):
                s = D(q.get('point in time'))
                if s and s < dob: bad('P_award_before_birth', f'{n}: {t} {s}')
            wp = D(p.get('work period (start)'))
            if wp and (wp - dob).days < 15 * 365: bad('P_career_start_before_age_15', f'{n}: {wp}')
        else: bad('P_missing_date_of_birth', n)
        # club membership overlaps (two senior clubs at once, ignoring loans and national teams)
        clubs = [(t, D(q.get('start time')), D(q.get('end time')) or date(2100, 1, 1)) for t, q in ent(p.get('member of sports team'))
                 if D(q.get('start time')) and 'national' not in t.lower() and not re.search(r'under|u-?\d\d|youth|academy|B\b|II\b|reserves|olympic', t, re.I)]
        for a, b in itertools.combinations(clubs, 2):
            contain = (a[1] <= b[1] and a[2] >= b[2]) or (b[1] <= a[1] and b[2] >= a[2])
            if tn(a[0]) != tn(b[0]) and not contain and (min(a[2], b[2]) - max(a[1], b[1])).days > 60: bad('P_two_clubs_at_once', f'{n}: {a[0]} {a[1]}..{a[2] if a[2].year < 2100 else ""} & {b[0]} {b[1]}..{b[2] if b[2].year < 2100 else ""}'); break
        # country for sport vs national team
        cfs = p.get('country for sport')
        if isinstance(cfs, str) and tn(cfs + " men's national football team") != x['T']: bad('P_country_for_sport_vs_squad', f'{n}: {cfs} vs {x["T"]}')
        # national shirt number duplicates handled below
# shirt numbers within a national squad (player files)
for T, s in squad.items():
    nums = collections.defaultdict(list)
    for k in s:
        for x in players[k]:
            if x['T'] != T: continue
            for num, q in ent(x['p'].get('sport number')):
                if tn(q.get('member of sports team', '')) == T: nums[num].append(x['name'])
    for num, who in nums.items():
        if len(who) > 1: bad('P_duplicate_shirt_number_in_national_squad', f'{T} #{num}: {who}')
# ---------------- generic: any qualifier with end < start, anywhere
for f in glob.glob('**/*.json', recursive=True):
    if f.startswith('_') or 'archive' in f: continue
    def walk(o, path):
        if isinstance(o, dict):
            s, e = D(o.get('start time')) if isinstance(o.get('start time'), str) else None, D(o.get('end time')) if isinstance(o.get('end time'), str) else None
            if s and e and e < s: bad('X_end_before_start', f'{f}: {path}')
            for k, v in o.items(): walk(v, path + '/' + k[:30])
        elif isinstance(o, list):
            for v in o: walk(v, path)
    walk(json.load(open(f, encoding='utf-8')), '')
# relatives that are other entities: symmetry father/child
names = {k: v[0] for k, v in players.items()}
for k, v in players.items():
    p = v[0]['p']
    for fa in L(p.get('father')):
        if isinstance(fa, str) and cn(fa) in names:
            ch = [cn(c) for c, _ in ent(names[cn(fa)]['p'].get('child'))]
            fd, cd = D(names[cn(fa)]['p'].get('date of birth')), D(p.get('date of birth'))
            bad('P_father_is_another_squad_player', f"{v[0]['name']} (b.{cd}) -> father {fa} (b.{fd}, squad {names[cn(fa)]['T']}); reciprocal child: {k in ch}")
# team captains
for f in glob.glob('men association football team/*.json'):
    n, p = load(f)
    for c in L(p.get('team captain')):
        if isinstance(c, str) and cn(c) not in squad.get(tn(n), set()): bad('T_team_captain_not_in_squad', f'{n}: {c}')
    for t, q in ent(p.get('participant in')):
        if t == WCNAME and 'TBD' in json.dumps(q): bad('T_team_wc_result_TBD', n)
# schema: same concept, different key names
SCH = {'shootout goals key': list(so_keys_used.items()),
       'shootout list key': [(k, sum(1 for n, p in matches if k in p)) for k in ('penalty shoot-out', 'penalty shootout')]}
kc = collections.Counter()
for k, v in players.items():
    for kk in v[0]['p']: kc[kk] += 1
for f in glob.glob('main/*.json'):
    if 'has part(s' in load(f)[1]: bad('S_key_typo_has_part', f)
for grp in (('award received', 'awards received'), ('date of marriage', 'marriage date', 'start time of marriage', 'marriage start', 'marriage start time', 'marriage'),
            ('Facebook username', 'facebook username'), ('member of sports team (national)', 'national team', 'member of national team', 'participant in national teams'),
            ('country of citizenship', 'citizenship', 'nationality'), ('religion or worldview', 'religion')):
    SCH[' / '.join(grp)] = [(g, kc[g]) for g in grp if kc[g]]
# ---------------- report
print(f'=== {os.getcwd()}  (tournament {WS}..{WE})')
print('denominators:', dict(N))
for k in sorted(R):
    print(f'\n[{k}] {len(R[k])}')
    for m in R[k][:4]: print('    ', m[:230])
print('\n[schema variants]'); [print('    ', k, v) for k, v in SCH.items() if len(v) > 1]
json.dump({k: v for k, v in R.items()}, open(os.path.join(sys.argv[1], f'audit2_{YEAR}.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
