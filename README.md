# ParallelEvents

Dataset for the paper **Parallel Universes for Temporal Evaluation and Knowledge Updating in LLMs**
(Jonathan Zheng, Zirui Shao, Alan Ritter, Wei Xu; Georgia Institute of Technology and Zhejiang University).

ParallelEvents is a benchmark for evaluating knowledge insertion in large language models. It simulates coherent trajectories of fictional yet realistic future events (elections, disasters, sports tournaments, economic crises, films and city governance). Because the events never happened, there is no data contamination from pretraining corpora and no conflict with knowledge the model already holds. That makes controlled comparisons across models and studies possible over time.

## Contents

| Folder | Domain | What it simulates |
|---|---|---|
| `sports/` | Sports | The 2034 FIFA World Cup (full knowledge graph), a 2050 World Cup variant, the 2030 NBA Finals and Super Bowl LXIX |
| `election/` | Elections | A 2032 United Kingdom general election, in two scenarios (`close` and `landslide`), with parties and politicians |
| `disasters/` | Natural disasters | Cause-and-effect pairs (e.g. typhoon → flooding, earthquake → city fire), split into `predictable` and `random`, plus one-off events |
| `economic_crisis/` | Economic crises | An AI-driven supply-chain crisis and the companies and events around it |
| `movies/` | Film | A fictional 2031 film (*Echoes of Eden*), its cast, crew, soundtrack and awards |
| `cities/` | Cities | Local governments and officials of Qingyang, Cypress, South Whittier and San Tan Heights |
| `evaluation_questions.csv` | All | 2,639 evaluation questions with reference answers |

## Knowledge-graph format

Each JSON file holds one entity in a Wikidata-style format: the entity's name maps to its properties. A property's value is either a plain value or a list of values with qualifiers (start/end times, team, sport number, and so on).

```json
{
  "Mycael Pontes": {
    "instance of": "human",
    "date of birth": "+2004-03-12T00:00:00Z",
    "member of sports team": [
      {"Chelsea F.C.": {"start time": "+2031-07-01T00:00:00Z", "number of matches played/races/starts": 128}}
    ]
  }
}
```

Dates follow Wikidata's `+YYYY-MM-DDT00:00:00Z` form; `00` for a month or day means that part is unknown.

## World Cup datasets

| | `sports/world cup/` | `sports/world_cup_2050/` |
|---|---|---|
| Tournament | 2034 FIFA World Cup, Saudi Arabia, 10 Nov – 19 Dec 2034 | 2050 FIFA World Cup, China, 10 Jun – 19 Jul 2050 |
| Players | about 1,200 across 48 squads | the same squads, with dates shifted by 16 years |
| Real players | `real/` subfolders keep real players' names | `fake-real/` subfolders replace them with invented names |

Each has the folders `players/`, `coach/`, `men association football team/`, `matches/` (all 104 matches), `main/` (tournament, groups and knockout stage), `countries/` and `referees/`.

Both World Cup datasets were checked and fixed for internal consistency. Notes and scripts are in each dataset's `_coach_consistency/` and `_audit/` folders.
- **Coaches:** every team has one head coach at a time, no coach leads two teams at once, and teammates agree on their coach.
- **Tournament:** group tables, totals and awards agree with the match results.
- **Players:** World Cup statistics come from the match files.
- **Squads:** each player's nationality and national-team entries match their squad.
- **Biographies:** dates are in order.

## Evaluation questions

`evaluation_questions.csv` has the columns:

| Column | Meaning |
|---|---|
| `id` | Question number (1–2639) |
| `question` | The question |
| `answer` | Reference answer |
| `type` | `singlehop` (one fact), `multihop` (chains a fictional fact with real-world knowledge) or `causal` (consequences of a fictional event) |
| `domain` | `sports`, `disasters`, `cities`, `election`, `movies` or `economic_crisis` |

| Domain | Causal | Multihop | Single-hop | Total |
|---|---:|---:|---:|---:|
| sports | 237 | 238 | 462 | 937 |
| disasters | 210 | 210 | 254 | 674 |
| cities | 160 | 158 | 133 | 451 |
| election | 63 | 61 | 186 | 310 |
| movies | 40 | 40 | 72 | 152 |
| economic_crisis | 40 | 40 | 35 | 115 |
| **Total** | **750** | **747** | **1,142** | **2,639** |

The World Cup questions refer to the 2034 dataset.

## Citation

If you use ParallelEvents, please cite:

```bibtex
@article{zheng2026parallelevents,
  title  = {Parallel Universes for Temporal Evaluation and Knowledge Updating in LLMs},
  author = {Zheng, Jonathan and Shao, Zirui and Ritter, Alan and Xu, Wei},
  year   = {2026}
}
```
