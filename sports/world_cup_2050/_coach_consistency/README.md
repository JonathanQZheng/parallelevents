# Head-coach consistency fix (2026-12-12)

Originals of every edited file: `backup_original/`. `scripts/pipeline.py` always reads from that backup, so rerunning it is safe.

Run from `sports/`: `python <dir>/_coach_consistency/scripts/pipeline.py "<dir>" <WC date> --apply`, then check with `python .../verify.py .../scripts "<dir>" <WC date>`.
The WC date is 2034-06-15 for `world cup` and 2050-06-15 for `world_cup_2050`.

## Rules
- **The 48 national-team coaches are locked.** Each one heads their national team through the World Cup. Their own careers were made consistent:
  - A job that overlaps the next job now ends the day before it.
  - The senior national-team start moves after any job that started later, or that would otherwise be cut to under 90 days.
  - An end date earlier than its start is treated as a year typo (end = start + 2 years). Only João Silveira has this.
  - Team-file start dates now match the coach files. Saudi Arabia's Renard stint is split around Bonadéi's interim month; in 2050 Renard's start date was also shifted to 2035.
  - Full list: `national_coach_changes.txt`.
- **Club coaches.** Each team gets one timeline. Locked stints win; elsewhere the coach is the majority of the players' entries. Every coach who is not locked gets an invented name, and a real coach is split into separate identities wherever stints would overlap. Output: `coach_tenures_by_team.json`, `coaches.json`.
- **Players.** `head coach` is rebuilt for every dated club membership, plus any youth or national team the player already listed. Every entry carries `member of sports team`. Old and new lists side by side: `head_coach_replacements.json`.

## Verified after the fix (verify.py, overlap >= 1 day)
- Same team, two coaches at once: 0.
- Same coach, two teams at once: 0.
- Team-months where teammates name different coaches: 0.
- Club-months where the club's coach is known but the player's file lacks it: 0.
- National-team coach at the WC: coach file and team file agree 48/48.
- No player field other than `head coach` changed.
