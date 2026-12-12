# Consistency audit and fixes (2026-12-12)

Originals of every folder from before these fixes are in `backup_before_fixes/`. `changes_by_file.json` lists every changed file and the properties that changed in it.

## Rules used
**Source of truth.** The match files are the truth for World Cup events: appearances, goals, dates and shirt numbers. The squad folders are the truth for who plays for which country.

**Section 1: tournament and match logic**
- Group tables, tournament goal and attendance totals, and the top scorer's tally are recomputed from the match files.
- The Argentina and France results that were "TBD" are filled in; teams that had a final ranking have it recomputed.
- The `has part(s` key typo is fixed, and the three shootout-goal key names become one (`number of penalty goals`, with `penalty shoot-out` for the list).
- Duplicate line-up entries are replaced by squad players who did not otherwise play.
- 2050 only: the Saudi Arabia slot that had been renamed "China" is Saudi Arabia again, and the venue list is corrected.

**Section 2: player World Cup stats**
- Each player's World Cup apps, goals, first/latest dates and shirt number are set from the match files.
- Match references using a different spelling are pointed at the squad player's file. In 2050, real-player names are mapped to their stand-ins using `real2fake_2034_to_2050.json`.

**Section 3: squads**
- Every squad player has a senior membership in their squad's national team, a World Cup participation entry, a matching "country for sport", and citizenship of that country.
- An earlier senior national team of another country ends the day before.
- Same-name players in two squads are renamed (Iván Hernández Leyva; Andreas Skjoldborg).
- Player files with broken entity names (Wikidata IDs, wrong script, first name only) take the full name used in the match files.

**Section 4: biography and dates**
- An end before a start is repaired from the previous spell.
- Two clubs at once: the earlier spell ends when the later one starts, unless it is a loan.
- Fathers who collide with a squad player's name get " Sr.".
- A missing date of birth is set at year precision, 18 years before the first club spell.
- Duplicate key names are merged, and multi-value entries are split.

## Left as is
- Age at the World Cup (as requested).
- Club spells that start before age 15, for real and fictional players alike. They are academy/youth spells (the senior career, `work period (start)`, begins later), so birth dates are unchanged. The checker still lists them under `P_career_start_before_age_15` / `P_club_membership_before_age_12`; read those as academy spells, not errors.
- National-team coaches are not added to players' head-coach lists (as requested).

## Rerun
Run in this order: `fix_audit.py`, `post_fix.py`, `regen_hc.py`, then `audit2.py` to check (each takes `<this dir> <dataset dir> [--apply]`). The fixes are idempotent; a second run changes 0 files.
