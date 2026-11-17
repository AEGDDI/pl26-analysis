# Premier League 2026/27 analysis

FPL projections and statistical analysis of the 2026/27 Premier League season. It combines a weekly GoalSoon workbook with the official Fantasy Premier League (FPL) data.

The script does three things:

1. **Checks the data.** It runs consistency checks on the workbook and rebuilds the table and player goals from the official FPL results as an independent check.
2. **Projects FPL points.** It fits an opponent-adjusted team model, projects every fixture in the next five gameweeks, and projects FPL points for every player.
3. **Runs statistical tests.** It looks at expected points against real points, finishing and goalkeeping luck, home advantage, goal timing, rest days and referees.

## Setup

Requires Python 3.10+.

```
pip install -r requirements.txt
```

The GoalSoon workbook is not included in this repo. Put your own copy in the project folder as `premier-league-2627-sofar.xlsx`, or pass its path when you run the analysis.

## Usage

```
python fpl_fetch.py                 # download the latest FPL data into data/fpl/
python -X utf8 analysis.py          # or: python -X utf8 analysis.py path/to/workbook.xlsx
```

Re-run both after each gameweek and each workbook update.

## Outputs

Everything is written to `out/`:

| File | Contents |
| --- | --- |
| `summary.txt` | Printed summary, if you redirect the output to it |
| `fixture_projections.csv` | Expected goals, clean-sheet and win chance for each club in each upcoming fixture |
| `team_next5.csv` | Each club's totals over the next five gameweeks |
| `players_fpl.csv` | Players with 180+ minutes: price, ownership, xG, xA, projected points, points per £m |
| `team_luck.csv` | Points, expected points, goal and xG difference, shooting % plus save %, opponent-adjusted strength |
| `dash/*.json` | The same results as `{rows, meta}` files for a dashboard; `meta` carries the script's source |

## Method

**Team strength.** A Poisson model: goals = average × home edge × attack × opponent's defence. It is fitted on the matches actually played, so each club is adjusted for the opponents it has faced. The model's fitting equations only need each club's season totals for and against, so it can be fitted on xG as well as on goals. The goals fit and the xG fit are mixed 25% goals and 75% xG on the log scale. That is the mix the workbook found best predicted the rest of earlier seasons.

**Pulling towards average.** After 10 games, part of every club's gap from average is luck. In earlier seasons about 71% of a club's gap after 10 matches carried on over the rest of the season, so each club's gap is multiplied by 0.71 (`SHRINK`). The 0.71 comes from the workbook's own back-test of its rating. It has not been re-measured for this model.

**Home edge.** The average of this season's home-to-away goal ratio and a long-run 1.25.

**Fixtures.** The home side's expected goals come from the formula above. Clean-sheet chance = exp(−expected goals against). Win, draw and loss chances come from two independent Poisson distributions.

**Players.** A player's expected goals in a fixture = his share of his club's xG per 90 minutes × the club's expected goals in that fixture × his usual share of the minutes × FPL's chance of playing. Assists are worked out the same way from xA. Points use FPL's own scoring rules, read from the API, including:

- appearance points
- goals conceded
- saves (scaled by the opponent's strength)
- defensive contributions (2025/26 thresholds: 10 for defenders, 12 for others, with a Poisson spread)
- bonus per start
- yellow cards

## Data issues found in the workbook

- **Head-to-head sheet:** every fixture involving Man City or Man Utd says "no league meeting since 2000", which is a club-name mismatch in the source.
- **Late-window transfers:** 7 players who moved late in the 2026 summer window are still listed at their old clubs, including Ndiaye, Enzo Fernández and Marmoush. FPL has the right clubs. This also explains small differences between player goals and club goals.
- **Missing matches:** the goal-timing and game-state sheets cover 96–98 of the 100 matches.

All other checks pass, including the table rebuilt from the official FPL results.

## Limitations

- Ten matches is a small sample. Every estimate here is noisy.
- Per-match xG isn't available, only season totals, so the team model can't weight recent form.
- Minutes, availability and bonus come from season averages, not recent matches.
- Defensive actions vary more from match to match than a Poisson distribution allows, so defensive-contribution points are approximate.

## Data sources

- GoalSoon weekly workbook (not included; third-party data).
- Official Fantasy Premier League API (`bootstrap-static`, `fixtures`). It is public and needs no login. It is unofficial and undocumented, so its fields can change.
