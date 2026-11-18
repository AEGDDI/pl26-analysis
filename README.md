# Premier League 2026/27 analysis

FPL projections and statistical analysis of the 2026/27 Premier League season. It combines a weekly GoalSoon workbook with the official Fantasy Premier League (FPL) data.

The script does three things:

1. **Checks the data.** It runs consistency checks on the workbook and rebuilds the table and player goals from the official FPL results as an independent check.
2. **Projects FPL points.** It fits an opponent-adjusted team model, projects every fixture in the next five gameweeks, and projects FPL points for every player.
3. **Runs statistical tests.** It looks at expected points against real points, finishing and goalkeeping luck, home advantage, goal timing, rest days and referees.

## Results after gameweek 10

Interactive dashboard: [PL 26/27 Matchweek 10 Report](https://claude.ai/artifact/9DM59GRJLsinonEZU1TXZA). It is private, so it opens only for people it has been shared with.

To share the results with someone outside Claude, run `python build_report.py` and send them `out/report.html`. It is a single file that opens in any browser, offline, with no account needed.

The figures below are a snapshot from 17 November 2026 (data to gameweek 10, projections for gameweeks 11–15). Re-running the scripts replaces them in `out/`, but not in this README.

### FPL: next five gameweeks (11–15)

**Clean-sheet outlook.** Arsenal are best, with 1.89 expected clean sheets, followed by Brighton (1.49) and Tottenham (1.45). Crystal Palace (0.67) and Newcastle (0.71) are worst.

**Attack outlook.** Brighton are expected to score most (10.0 goals), then Aston Villa (9.8) and Manchester Utd (9.4).

**Top projected players** (FPL points over the five gameweeks):

| Position | Player | Club | Price | Owned | Points |
| --- | --- | --- | --- | --- | --- |
| GKP | Trafford | Leeds | £5.0m | 6.5% | 23.9 |
| GKP | Raya | Arsenal | £6.2m | 47.6% | 21.2 |
| DEF | De Cuyper | Brighton | £5.5m | 48.0% | 26.7 |
| DEF | Gabriel | Arsenal | £8.1m | 26.2% | 26.6 |
| DEF | Van Hecke | Tottenham | £5.1m | 14.9% | 25.4 |
| MID | Tavernier | Bournemouth | £6.7m | 31.6% | 33.8 |
| MID | Rudoni | Coventry | £4.9m | 1.3% | 29.6 |
| MID | McGinn | Aston Villa | £5.4m | 3.7% | 29.3 |
| FWD | Haaland | Manchester City | £15.8m | 78.8% | 30.0 |
| FWD | Barry | Everton | £5.7m | 10.9% | 28.8 |
| FWD | Isak | Liverpool | £9.3m | 25.2% | 27.6 |

**Best value** (points per £m, 450+ minutes): Rudoni 6.0, McGinn 5.4, Barry 5.1, Tavernier 5.0, Le Fée 5.0.

**Owned by under 10%:** Rudoni, McGinn, Le Fée, Dewsbury-Hall, Enciso and Iwobi.

**Due a goal** (goals well below official xG): Gonzalo García (1 goal from 4.05 xG), Wissa (1 from 3.41) and Igor Thiago (2 from 4.12).

**Scoring above their chances:** Isak (7 from 4.88), N. Jackson (6 from 3.46) and Haaland (9 from 7.06). Expect most of them to slow down.

### Luck: points against expected points

| Club | Points | Expected points | Difference |
| --- | --- | --- | --- |
| Arsenal | 27 | 19.4 | +7.6 |
| Brighton | 22 | 17.2 | +4.8 |
| Sunderland | 8 | 14.6 | −6.6 |
| Nottingham | 9 | 16.4 | −7.4 |

### Statistical findings

| Finding | Result |
| --- | --- |
| Correlation of points with goal difference / xG difference / expected points | 0.88 / 0.68 / 0.70 |
| Finishing + goalkeeping luck (shooting % + save %) vs points above expected | r = 0.79 |
| xG strength ranking before vs after adjusting for opponents (Spearman) | 0.90 |
| Player goals vs official xG, 450+ minutes | r = 0.86 |
| Our next-gameweek projection vs FPL's own expected points | r = 0.67 |
| Home advantage | +0.33 points per game (Wilcoxon p = 0.02); 1.28 home goals per away goal |
| Goals spread evenly over the match (stoppage-adjusted chi-square) | p = 0.03, not even: 158 of 269 timed goals in the second half |
| Scoring rate vs the previous ten season starts | 273 goals, p = 0.70, normal |
| Rest days | Clubs with short-rest matches win 0.33 more points per game, but only 0.11 more comparing each club with itself. Mostly stronger European clubs, not the rest |
| Referees differ in home win rate | p = 0.88, no evidence |

At this point of the season, points still contain a lot of luck. Clubs whose finishing and goalkeeping are running hot sit above their expected points, and earlier seasons show such gaps mostly close.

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
python build_report.py              # optional: out/report.html, a standalone page to send to anyone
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
| `report.html` | Standalone report built from `dash/*.json` by `build_report.py`: fixture heatmap, filterable player table, luck and strength charts, statistical findings and data checks. No internet or account needed |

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
