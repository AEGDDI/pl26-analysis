# Premier League 2026/27 analysis

[![Update after each gameweek](https://github.com/AEGDDI/pl26-analysis/actions/workflows/update.yml/badge.svg)](https://github.com/AEGDDI/pl26-analysis/actions/workflows/update.yml)

FPL projections and statistical analysis of the 2026/27 Premier League season, built from the official Fantasy Premier League (FPL) API and updated automatically after every gameweek.

The pipeline does three things:

1. **Checks the data.** It rebuilds every match score from the players' goals and own goals, checks that every match has xG for both clubs and is counted in the team model, and checks player season totals against their match-by-match histories.
2. **Projects FPL points.** It fits an opponent-adjusted team model, projects every fixture in the next five gameweeks, and projects FPL points for every player.
3. **Runs statistical tests.** It compares points with goal difference, xG difference and expected points, and looks at finishing and goalkeeping luck, home advantage, the effect of adjusting for opponents, and rest days.

## Latest results

A GitHub Action reruns everything twice a week and commits the results:

- **[Live report](https://aegddi.github.io/pl26-analysis/out/report.html)** ([`out/report.html`](out/report.html)): interactive report (fixture heatmap, filterable player table, luck and strength charts, statistical findings, data checks). It is a single file that opens offline in any browser. To send it as a document, print it to PDF (A4 landscape).
- [`out/summary.txt`](out/summary.txt): the full printed summary.
- [`out/*.csv`](out/): the tables behind the report.

The commit history of `out/` records how the projections moved through the season.

## How it updates

[`.github/workflows/update.yml`](.github/workflows/update.yml) runs every Tuesday and Friday at 06:00 UTC (after the Monday games, and after midweek gameweeks), and can also be started by hand from the Actions tab. It:

1. downloads the latest FPL data (`fpl_fetch.py`);
2. tries Understat for a cross-check (`understat_fetch.py`; skipped if the site is unavailable);
3. runs the analysis and builds the report;
4. commits `out/` if anything changed.

## Setup

Requires Python 3.10+.

```
pip install -r requirements.txt
```

## Usage

```
python fpl_fetch.py                 # latest FPL data into data/fpl/ (about 500 player histories, 1 minute)
python understat_fetch.py           # optional: Understat match xG into data/understat/
python -X utf8 analysis.py > out/summary.txt
python build_report.py              # out/report.html
python -X utf8 backtest.py          # optional: rolling back-test of the team model
```

`analysis.py` also accepts a GoalSoon workbook (`premier-league-2627-sofar.xlsx` in the project folder, or a path as the first argument). It is used only if it covers the same matches as the FPL data, and then adds two tests that need event data: goal timing and referees.

## Outputs

| File | Contents |
| --- | --- |
| `summary.txt` | Printed summary |
| `fixture_projections.csv` | Expected goals, clean-sheet and win chance for each club in each upcoming fixture |
| `team_next5.csv` | Each club's totals over the next five gameweeks |
| `players_fpl.csv` | Players with 180+ minutes: price, ownership, xG, xA, projected points, points per £m |
| `team_luck.csv` | Points, expected points, goal and xG difference, shooting % plus save %, opponent-adjusted strength |
| `report.html` | Standalone report built from `out/dash/*.json` |
| `backtest_summary.csv`, `backtest_matches.csv`, `backtest_grid.csv` | Back-test scores by forecaster, every prediction, and the shrinkage × goals-weight grid |

## Method

**Match data.** FPL publishes each player's history match by match, including Opta expected goals. Adding up the xG of a club's players in a match gives the club's xG for that match, and the opponent's xG gives its xG against. Over the first ten gameweeks these totals agree with the GoalSoon workbook's club xG with r = 0.99.

**Expected points.** For each match, the two clubs' xG are treated as the means of two independent Poisson distributions, giving win, draw and loss chances and so expected points.

**Team model.** Each side's expected goals in a fixture are a product of four factors:

```
home goals = μ × home edge × home attack × away defence
away goals = μ ×             away attack × home defence
```

| Factor | Meaning | How it is calculated |
| --- | --- | --- |
| μ | Goals an average club scores away to an average club | Estimated once from goals and once from xG, together with the attack and defence strengths, then mixed |
| Home edge | How much more the home side scores | Half this season's ratio of home to away goals, half a long-run 1.25 |
| Attack | 1 = average, above 1 = scores more | Goals (or xG) for, divided by what an average attack would have produced against the same opponents at the same venues |
| Defence | 1 = average, below 1 = concedes less | Goals (or xG) against, divided by what an average defence would have conceded to the same opponents at the same venues |

The steps are:

1. **Adjust for opponents.** Attack and defence depend on each other (a goal against a good defence is worth more), so `fit_strength` starts with every club at 1 and updates the attacks and then the defences, recalculating the expected goals each time, until every club's expected totals match its actual ones. This gives the maximum-likelihood fit of a Poisson model, which needs only each club's totals for and against and the fixtures played. Strengths are scaled so that their geometric mean is 1.
2. **Mix goals and xG.** The fit is done once on goals and once on xG, and the two are averaged on the log scale with weights of 25% and 75% (the mix that best predicted the rest of earlier seasons in the GoalSoon back-test). μ is mixed in the same way.
3. **Pull towards average.** Early in the season, part of every club's gap from average is luck, so the log of each strength is multiplied by n / (n + K), where n is matches played. The GoalSoon back-test found that about 71% of the gap after 10 matches carried on over the rest of the season, which gives K = 4.08. The share kept is therefore 0.71 after 10 matches, 0.79 after 15 and 0.90 after 38. Using the same K at other points of the season is an assumption, not re-measured.

**Fixtures.** Goals for the two sides are treated as independent Poisson variables with the means above. The chance of each score is the product of the two Poisson probabilities, and adding up the scores gives the win, draw and loss chances. Clean-sheet chance = exp(−expected goals against).

**Worked example: Manchester City v Hull, gameweek 16** (data to gameweek 15, 150 matches).

- Home edge: 233 home goals / 186 away goals = 1.253, so 0.5 × 1.253 + 0.5 × 1.25 = 1.251.
- μ: 1.122 from goals and 1.307 from xG, mixed to 1.258.
- Hull's attack: 0.959 from goals (21 scored) and 0.712 from xG (16.8), mixed to 0.767. After 15 matches 0.786 of the log gap is kept, so 0.767^0.786 = 0.812.
- City: 1.258 × 1.251 × 1.234 (City attack) × 0.930 (Hull defence) = 1.81 expected goals.
- Hull: 1.258 × 0.812 (Hull attack) × 0.907 (City defence) = 0.93 expected goals.
- Chances: City 58%, draw 23%, Hull 19%.

**Players.** A player's expected goals in a fixture = his share of his club's xG per 90 minutes × the club's expected goals in that fixture × his usual share of the minutes × FPL's chance of playing. Assists are worked out the same way from xA. Points use FPL's own scoring rules, read from the API, including appearance points, goals conceded, saves (scaled by the opponent's strength), defensive contributions (10 for defenders, 12 for others, with a Poisson spread), bonus per start, and yellow cards.

**Shooting % and save %.** FPL has no shots data, so shots on target are rebuilt as goals by the club's own players plus the opponent goalkeeper's saves.

**Rest days.** Days since the club's previous league match; points per game after short rest (4 days or less) are compared with the same club's points after longer rest. European and cup matches are not in the FPL data, so rest counts league matches only.

## Back-test

`backtest.py` checks the team model on this season's data without looking ahead. For each gameweek k from 3 to 14 it fits the model on gameweeks 1 to k only, predicts every match of gameweek k + 1, and scores the win/draw/loss chances against the results: 120 matches in all. It is run by hand, so this section covers data to gameweek 15.

| Forecaster | Log-loss | Brier | RPS | Accuracy |
| --- | --- | --- | --- | --- |
| Model (25% goals / 75% xG, pulled to average) | **1.041** | **0.625** | **0.209** | 47% |
| Model without pulling to average | 1.047 | 0.630 | 0.210 | 48% |
| xG only, pulled to average | 1.053 | 0.634 | 0.213 | 43% |
| Goals only, pulled to average | 1.062 | 0.639 | 0.217 | 43% |
| Home advantage only (all clubs equal) | 1.090 | 0.661 | 0.226 | 43% |
| Base rates (share of home wins, draws, away wins so far) | 1.094 | 0.663 | 0.228 | 40% |

Lower is better for log-loss, Brier and RPS.

- **Against the baselines.** The model beats both on every score. Its log-loss is 0.049 lower than the home-advantage-only baseline, with a paired bootstrap 95% interval for the gap of −0.089 to −0.008.
- **Between versions of the model.** The differences are too small to separate with 120 matches. In particular, the data do not yet show that xG predicts better than goals, or that the mix beats either one.
- **Settings.** Across a grid of K (0 to 15) and goals weight (0 to 1), the chosen settings (K = 4.08, 25% goals) are within 0.002 of the lowest log-loss. They come from earlier seasons and were not tuned on these matches.
- **Goals and draws.** The model expects 2.76 goals per match against 2.78 scored. It gives draws an average chance of 25%, while 29% of the matches were drawn; with 120 matches this gap could be chance, but independent Poisson goals are also known to understate draws.
- **Correction, 17 December 2026.** Until this date `fit_strength` updated attack and defence from the same expected goals, so the overall level never settled and the model expected about 13% too many goals. Club strengths were not affected, but earlier versions of the projections in this repository were. The scores above use the corrected model.

## Limitations

- Early in the season every estimate is noisy, and the back-test covers only 120 matches of one season.
- The team model uses season totals, so it does not yet weight recent form, although the per-match xG needed for that is now available.
- Minutes, availability and bonus come from season averages, not recent matches.
- Defensive actions vary more from match to match than a Poisson distribution allows, so defensive-contribution points are approximate.
- The FPL API is public but unofficial and undocumented, so its fields can change.

## Data sources

- Official Fantasy Premier League API: `bootstrap-static`, `fixtures`, and `element-summary/{player}` (match histories with Opta xG). Public, no login.
- Understat (optional cross-check). In December 2026 the site was down for maintenance and its certificate had expired, so the pipeline skips it until it returns.
- GoalSoon weekly workbook (optional; third-party, not included).
