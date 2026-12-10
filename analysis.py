"""FPL projections and statistical analysis of the Premier League 2026/27 season.

Main source: the official Fantasy Premier League API (results, and every player's
match-by-match history with Opta xG), so the analysis updates itself each gameweek.
Optional: Understat match xG (cross-check) and the GoalSoon workbook (extra tests),
used only when present and, for the workbook, only when it covers the same matches.

Usage:
    python fpl_fetch.py                      # refresh FPL data (data/fpl/)
    python understat_fetch.py                # optional: Understat cross-check
    python -X utf8 analysis.py [workbook.xlsx]
Writes CSVs and dashboard JSON to ./out/ and prints a summary.
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

F = sys.argv[1] if len(sys.argv) > 1 else "premier-league-2627-sofar.xlsx"
FPL = Path("data/fpl")
UNDERSTAT = Path("data/understat/matches.json")
OUT = Path("out"); OUT.mkdir(exist_ok=True)
pd.set_option("display.width", 220)

# Regression to the mean: the GoalSoon workbook's back-test found that 71% of a club's
# rating gap after 10 matches carried over. Written as n / (n + K), that gives K = 4.08,
# so the pull towards average weakens as the season goes on.
SHRINK_K = 10 * (1 - 0.71) / 0.71
GOAL_W = 0.25        # workbook's best blend: 25% goals + 75% xG
HOME_LONGRUN = 1.25  # long-run PL ratio of home to away goals
HORIZON = 5          # gameweeks to project
DC_THRESHOLD = {2: 10, 3: 12, 4: 12}   # FPL defensive-contribution thresholds (DEF CBIT 10; MID/FWD CBIRT 12)

FPL_TO_WB = {"Coventry City": "Coventry", "Hull City": "Hull", "Ipswich Town": "Ipswich", "Man City": "Manchester City",
             "Man Utd": "Manchester Utd", "Nott'm Forest": "Nottingham", "Spurs": "Tottenham"}
UNDERSTAT_NAMES = {"Manchester United": "Manchester Utd", "Nottingham Forest": "Nottingham",
                   "Wolverhampton Wanderers": "Wolves", "Newcastle United": "Newcastle"}

# ================================================================ load FPL
B = json.loads((FPL / "bootstrap-static.json").read_text(encoding="utf8"))
FXR = json.loads((FPL / "fixtures.json").read_text(encoding="utf8"))
HIST = json.loads((FPL / "histories.json").read_text(encoding="utf8"))
TEAM = {t["id"]: FPL_TO_WB.get(t["name"], t["name"]) for t in B["teams"]}
SC = B["game_config"]["scoring"]
POS = {t["id"]: t["singular_name_short"] for t in B["element_types"]}       # 1 GKP, 2 DEF, 3 MID, 4 FWD
nxt = [e["id"] for e in B["events"] if e["is_next"]]
if not nxt:
    sys.exit("No upcoming gameweek in the FPL data: the season is over.")
NEXT = nxt[0]
GWS = [g for g in range(NEXT, NEXT + HORIZON) if g <= max(e["id"] for e in B["events"])]

played = pd.DataFrame([dict(fid=x["id"], event=x["event"], kickoff=x["kickoff_time"], home=TEAM[x["team_h"]],
                            away=TEAM[x["team_a"]], hg=x["team_h_score"], ag=x["team_a_score"])
                       for x in FXR if x["finished"]])
upcoming = pd.DataFrame([dict(event=x["event"], home=TEAM[x["team_h"]], away=TEAM[x["team_a"]], kickoff=x["kickoff_time"])
                         for x in FXR if not x["finished"] and x["event"] in GWS])
clubs = sorted(TEAM.values())

# ================================================================ per-match team stats from player histories
fx_side = {x["id"]: (TEAM[x["team_h"]], TEAM[x["team_a"]]) for x in FXR}
hrows = []
for pid, hist in HIST.items():
    for h in hist:
        if h["fixture"] not in fx_side or h["minutes"] == 0:
            continue
        home, away = fx_side[h["fixture"]]
        hrows.append(dict(pid=int(pid), fid=h["fixture"], side="h" if h["was_home"] else "a",
                          xg=float(h["expected_goals"]), goals=h["goals_scored"], og=h["own_goals"], saves=h["saves"]))
PH = pd.DataFrame(hrows)
side = PH.groupby(["fid", "side"])[["xg", "goals", "og", "saves"]].sum().unstack("side").fillna(0)
side.columns = [f"{side_}_{stat}" for stat, side_ in side.columns]
played = played.merge(side, left_on="fid", right_index=True, how="left").fillna(0)
played["hxg"], played["axg"] = played["h_xg"], played["a_xg"]


def match_probs(a, b, n=12):
    M = np.outer(stats.poisson.pmf(range(n), a), stats.poisson.pmf(range(n), b))
    return np.tril(M, -1).sum(), np.trace(M), np.triu(M, 1).sum()


probs = np.array([match_probs(r.hxg, r.axg) for r in played.itertuples()])
played["h_xpts"] = 3 * probs[:, 0] + probs[:, 1]
played["a_xpts"] = 3 * probs[:, 2] + probs[:, 1]

# long format: one row per club per match
res = pd.concat([
    played.assign(club=played.home, opp=played.away, ha="H", gf=played.hg, ga=played.ag, xgf=played.hxg, xga=played.axg,
                  xpts=played.h_xpts, own_goals=played.h_goals, opp_goals=played.a_goals,
                  saves=played.h_saves, opp_saves=played.a_saves),
    played.assign(club=played.away, opp=played.home, ha="A", gf=played.ag, ga=played.hg, xgf=played.axg, xga=played.hxg,
                  xpts=played.a_xpts, own_goals=played.a_goals, opp_goals=played.h_goals,
                  saves=played.a_saves, opp_saves=played.h_saves)])
res["pts"] = np.where(res.gf > res.ga, 3, np.where(res.gf == res.ga, 1, 0))
g = res.groupby("club")
C = pd.DataFrame({"Played": g.size(), "Won": g.pts.apply(lambda s: (s == 3).sum()),
                  "Drawn": g.pts.apply(lambda s: (s == 1).sum()), "Lost": g.pts.apply(lambda s: (s == 0).sum()),
                  "Points": g.pts.sum(), "Goals": g.gf.sum(), "Conceded": g.ga.sum(),
                  "xG": g.xgf.sum(), "xG against": g.xga.sum(), "Expected points": g.xpts.sum()}).reindex(clubs)
# shots on target are not in the FPL data; on target = goals by the club's own players + the opponents' saves
on_target = g.own_goals.sum() + g.opp_saves.sum()
C["Shooting %"] = 100 * g.own_goals.sum() / on_target
C["Save %"] = 100 * g.saves.sum() / (g.saves.sum() + g.opp_goals.sum())
hg_, ag_ = res[res.ha == "H"].groupby("club"), res[res.ha == "A"].groupby("club")
H = pd.DataFrame({"Home GF": hg_.gf.sum(), "Away GF": ag_.gf.sum(),
                  "Home pts/game": hg_.pts.mean(), "Away pts/game": ag_.pts.mean()}).reindex(clubs)
N_GAMES = C["Played"].mean()
SHRINK = N_GAMES / (N_GAMES + SHRINK_K)

# ================================================================ optional sources
WB_STATUS = "not present"
WB_OK = False
if Path(F).exists():
    Cw = pd.read_excel(F, "Clubs"); Cw = Cw[Cw["Played"].notna()]
    wb_matches = int(Cw["Played"].sum() / 2)
    WB_OK = wb_matches == len(played)
    WB_STATUS = (f"used for extra tests ({wb_matches} matches, same as FPL)" if WB_OK else
                 f"ignored: it covers {wb_matches} matches, FPL has {len(played)}")


def sheet(name, header=0):
    return pd.read_excel(F, name, header=header)


US_STATUS, us_r, us_n = "not available", None, 0
if UNDERSTAT.exists():
    U = pd.DataFrame(json.loads(UNDERSTAT.read_text(encoding="utf8")))
    U["home"] = U["home"].map(lambda s: UNDERSTAT_NAMES.get(s, s))
    U["away"] = U["away"].map(lambda s: UNDERSTAT_NAMES.get(s, s))
    m = played.merge(U, on=["home", "away"], how="inner")
    us_n = len(m)
    if us_n >= 10:
        us_r = round(np.corrcoef(np.r_[m.hxg, m.axg], np.r_[m.home_xg, m.away_xg])[0, 1], 3)
        US_STATUS = f"{us_n} of {len(played)} matches matched; match xG correlation with FPL (Opta) r = {us_r}"
    else:
        US_STATUS = f"only {us_n} matches matched by club name; check the name mapping"

# ================================================================ team model
# Poisson log-linear model  goals(i at home v j) ~ Poisson(mu * home * att_i * def_j).
# Its maximum-likelihood equations only involve each club's total for/against over the
# actual schedule, so it can be fitted to xG totals as well as goals. Fitting it on the
# real schedule adjusts every club for the opponents it has met.
def fit_strength(gf, ga, home, iters=500):
    att = pd.Series(1.0, clubs); dfn = pd.Series(1.0, clubs)
    mu = (gf.sum() / (2 * len(played)))
    for _ in range(iters):
        lh = mu * home * att[played.home].values * dfn[played.away].values
        la = mu * att[played.away].values * dfn[played.home].values
        pred_for = pd.Series(lh, played.home.values).groupby(level=0).sum().add(pd.Series(la, played.away.values).groupby(level=0).sum(), fill_value=0)
        pred_ag = pd.Series(lh, played.away.values).groupby(level=0).sum().add(pd.Series(la, played.home.values).groupby(level=0).sum(), fill_value=0)
        att *= gf[clubs] / pred_for[clubs]
        dfn *= ga[clubs] / pred_ag[clubs]
        g = np.exp(np.log(att).mean()); att /= g; mu *= g
        g = np.exp(np.log(dfn).mean()); dfn /= g; mu *= g
    return mu, att, dfn


home_ratio = 0.5 * (H["Home GF"].sum() / H["Away GF"].sum()) + 0.5 * HOME_LONGRUN
mu_g, att_g, def_g = fit_strength(C["Goals"], C["Conceded"], home_ratio)
mu_x, att_x, def_x = fit_strength(C["xG"], C["xG against"], home_ratio)
# blend on the log scale, then shrink towards average (regression to the mean)
att = np.exp(SHRINK * (GOAL_W * np.log(att_g) + (1 - GOAL_W) * np.log(att_x)))
dfn = np.exp(SHRINK * (GOAL_W * np.log(def_g) + (1 - GOAL_W) * np.log(def_x)))
mu = np.exp(GOAL_W * np.log(mu_g) + (1 - GOAL_W) * np.log(mu_x))
mu_h, mu_a = mu * home_ratio, mu        # expected goals for an average home / away side
TEAMS = pd.DataFrame(dict(attack=att, defence=dfn, attack_raw_xg=att_x, defence_raw_xg=def_x)).round(3)
TEAMS["net"] = (np.log(TEAMS.attack) - np.log(TEAMS.defence)).round(3)

rows = []
for _, f in upcoming.iterrows():
    lh = mu_h * att[f.home] * dfn[f.away]
    la = mu_a * att[f.away] * dfn[f.home]
    pw, pd_, pl = match_probs(lh, la)
    rows.append(dict(club=f.home, event=f.event, opp=f.away, ha="H", xGF=lh, xGA=la, cs=np.exp(-la), win=pw, draw=pd_))
    rows.append(dict(club=f.away, event=f.event, opp=f.home, ha="A", xGF=la, xGA=lh, cs=np.exp(-lh), win=pl, draw=pd_))
FX = pd.DataFrame(rows).sort_values(["club", "event"])
FX.to_csv(OUT / "fixture_projections.csv", index=False)
team5 = FX.groupby("club").agg(exp_goals_for=("xGF", "sum"), exp_goals_against=("xGA", "sum"),
                               exp_clean_sheets=("cs", "sum"), exp_wins=("win", "sum")).round(2)
team5.to_csv(OUT / "team_next5.csv")

# ================================================================ players (official FPL data)
E = pd.DataFrame(B["elements"])
num = ["minutes", "starts", "goals_scored", "assists", "expected_goals", "expected_assists", "saves", "bonus",
       "yellow_cards", "defensive_contribution", "recoveries", "now_cost", "selected_by_percent", "total_points", "ep_next"]
E[num] = E[num].apply(pd.to_numeric, errors="coerce").fillna(0)
E["club"] = E["team"].map(TEAM)
E["pos"] = E["element_type"].map(POS)
E["price"] = E["now_cost"] / 10
team_games = C["Played"]
E["games"] = E["club"].map(team_games)
team_xg = E.groupby("club")["expected_goals"].sum()          # Opta team xG (sum of its current players)

# availability for the next gameweeks: FPL's own chance-of-playing flag
chance = pd.to_numeric(E["chance_of_playing_next_round"], errors="coerce")
E["avail"] = np.where(chance.notna(), chance / 100, np.where(E["status"] == "a", 1.0, 0.0))
E["start_rate"] = (E["starts"] / E["games"]).clip(0, 1)
E["mins_pm"] = (E["minutes"] / E["games"]).clip(0, 90)
sub_mins = (E["minutes"] - 85 * E["starts"]).clip(lower=0)
E["sub_rate"] = (sub_mins / 20 / (E["games"] - E["starts"]).replace(0, np.nan)).fillna(0).clip(0, 1) * (1 - E["start_rate"])
on = E["minutes"] > 0
E["xg_share"] = np.where(on, (E["expected_goals"] / E["minutes"] * 90) / E["club"].map(team_xg / team_games), 0)
E["xa_share"] = np.where(on, (E["expected_assists"] / E["minutes"] * 90) / E["club"].map(team_xg / team_games), 0)


def e_floor_div(lam, k, n=25):
    """E[floor(X/k)] for X ~ Poisson(lam)."""
    x = np.arange(n)
    return float((np.floor(x / k) * stats.poisson.pmf(x, lam)).sum())


proj = []
for _, p in E[E["minutes"] > 0].iterrows():
    fx = FX[FX["club"] == p.club]
    tot = 0.0; per_gw = {}
    pos = p.pos
    for _, f in fx.iterrows():
        m = p.avail * p.mins_pm / 90                             # expected share of the match on the pitch
        long = p.avail * p.start_rate                              # P(60+ minutes) ~ starts
        pts = SC["long_play"] * long + SC["short_play"] * p.avail * p.sub_rate
        pts += SC["goals_scored"][pos] * p.xg_share * f.xGF * m
        pts += SC["assists"] * p.xa_share * f.xGF * m
        pts += SC["clean_sheets"][pos] * f.cs * long
        if pos in ("GKP", "DEF"):
            pts += SC["goals_conceded"][pos] * e_floor_div(f.xGA, 2) * long
        if pos == "GKP" and p.minutes > 0:
            save_rate = p.saves / p.minutes * 90 * f.xGA / (C.loc[p.club, "xG against"] / C.loc[p.club, "Played"])
            pts += SC["saves"] * e_floor_div(save_rate, 3) * long
        if pos in ("DEF", "MID", "FWD") and p.minutes > 0:
            actions = p.defensive_contribution + (p.recoveries if pos != "DEF" else 0)
            rate = actions / p.minutes * 90
            pts += SC["defensive_contribution"][pos] * stats.poisson.sf(DC_THRESHOLD[p.element_type] - 1, rate) * long
        pts += SC["bonus"] * p.bonus / max(p.starts, 1) * long
        pts += SC["yellow_cards"] * p.yellow_cards / max(p.minutes, 1) * 90 * m
        per_gw[f.event] = per_gw.get(f.event, 0) + pts
        tot += pts
    proj.append(dict(id=p.id, proj_next5=tot, proj_next_gw=per_gw.get(NEXT, 0)))
E = E.merge(pd.DataFrame(proj), on="id", how="left").fillna({"proj_next5": 0, "proj_next_gw": 0})
E["value"] = E["proj_next5"] / E["price"]
E["finishing_gap"] = E["goals_scored"] - E["expected_goals"]
E["name"] = E["web_name"]
pcols = ["id", "name", "pos", "club", "price", "selected_by_percent", "status", "avail", "minutes", "goals_scored", "assists",
         "expected_goals", "expected_assists", "finishing_gap", "proj_next_gw", "proj_next5", "value", "ep_next", "news"]
PL = E[E["minutes"] >= 180].sort_values("proj_next5", ascending=False)[pcols].copy()
PL.round(2).to_csv(OUT / "players_fpl.csv", index=False)
model_vs_fpl_r = round(np.corrcoef(PL["proj_next_gw"], PL["ep_next"])[0, 1], 3)

# ================================================================ statistical tests
acad = {}
d = pd.DataFrame({"pts": C["Points"], "gd": C["Goals"] - C["Conceded"],
                  "xgd": C["xG"] - C["xG against"], "xpts": C["Expected points"]})
acad["corr_points"] = d.corr().loc["pts"].round(3).to_dict()
d["pdo"] = (C["Shooting %"] + C["Save %"]).round(2)
acad["pdo_vs_pts_minus_xpts_r"] = round(np.corrcoef(d["pdo"], d["pts"] - d["xpts"])[0, 1], 3)
hp, ap = H["Home pts/game"], H["Away pts/game"]
acad["home_adv_ppg"] = round((hp - ap).mean(), 3)
acad["home_adv_wilcoxon_p"] = round(stats.wilcoxon(hp, ap).pvalue, 4)
acad["home_goal_ratio"] = round(H["Home GF"].sum() / H["Away GF"].sum(), 3)
# opponent adjustment: how much does the schedule change the xG-based strength ranking?
raw_net = np.log(C["xG"] / C["xG"].mean()) - np.log(C["xG against"] / C["xG against"].mean())
adj_net = np.log(att_x) - np.log(def_x)
acad["schedule_adj_rank_corr"] = round(stats.spearmanr(raw_net[clubs], adj_net[clubs])[0], 3)
# finishing persistence check across players: goals vs xG (FPL, 450+ min)
q = E[E["minutes"] >= 450]
acad["player_goals_xg_r"] = round(np.corrcoef(q["goals_scored"], q["expected_goals"])[0, 1], 3)
# rest: points per game after a short (<= 4 days) vs longer league break, within the same club
res = res.sort_values(["club", "kickoff"])
res["rest_days"] = pd.to_datetime(res["kickoff"]).groupby(res["club"]).diff().dt.total_seconds() / 86400
rr = res[res.rest_days.notna()].assign(short=lambda x: x.rest_days <= 4)
by = rr.groupby(["club", "short"]).pts.mean().unstack()
both = by.dropna()
acad["rest_within"] = round((both[True] - both[False]).mean(), 3) if len(both) else None
acad["rest_clubs"] = len(both)
d["opp_adj_net"] = adj_net.round(3)
d.assign(pts_minus_xpts=d.pts - d.xpts).round(2).to_csv(OUT / "team_luck.csv", index_label="club")

minutes_rows = pd.DataFrame(columns=["bin", "goals", "expected"])
if WB_OK:                                       # tests that need the workbook's event data
    GM = sheet("Goals by minute"); GM = GM[GM["Club"].isin(clubs)].set_index("Club")
    tot = GM.filter(like="Scored ").iloc[:, :6].sum()
    dur = np.array([15, 15, 18, 15, 15, 21]); exp_ = tot.sum() * dur / dur.sum()
    acad["minute_chi2_p_stoppage_adjusted"] = round(stats.chisquare(tot.values, exp_).pvalue, 4)
    minutes_rows = pd.DataFrame(dict(bin=[c.replace("Scored ", "") for c in tot.index], goals=tot.values.astype(int),
                                     expected=exp_.round(1)))
    REF = sheet("Referees", header=1); REF = REF[REF["Referee"].notna() & (REF["Referee"] != "League average")]
    REF = REF[pd.to_numeric(REF["Matches this season"], errors="coerce") >= 3].copy()
    hw = (REF["Matches this season"].astype(float) * REF["Home win %"].astype(float) / 100).round()
    acad["referee_homewin_chi2_p"] = round(stats.chi2_contingency(np.vstack([hw, REF["Matches this season"].astype(float) - hw]))[1], 3)

# ================================================================ data checks
hist_goals = PH.groupby("pid").goals.sum()
hist_xg = PH.groupby("pid").xg.sum()
Ei = E.set_index("id")
common = hist_goals.index.intersection(Ei.index)
goals_ok = int((hist_goals[common] == Ei.loc[common, "goals_scored"]).sum())
xg_ok = int(((hist_xg[common] - Ei.loc[common, "expected_goals"]).abs() < 0.05).sum())
score_ok = ((played.h_goals + played.a_og == played.hg) & (played.a_goals + played.h_og == played.ag))
xg_cover = ((played.hxg > 0) & (played.axg > 0))
fx_per_club = FX.groupby("club").size()
checks = [
    dict(area="Table", check="Wins + draws + losses = played, and 3W + D = points",
         status="pass" if ((C.Won + C.Drawn + C.Lost == C.Played).all() and (3 * C.Won + C.Drawn == C.Points).all()) else "issue",
         detail=f"All 20 clubs, {len(played)} matches"),
    dict(area="Table", check="League goals scored = goals conceded", status="pass" if C.Goals.sum() == C.Conceded.sum() else "issue",
         detail=f"{int(C.Goals.sum())} = {int(C.Conceded.sum())}"),
    dict(area="Match data", check="Player goals + opponents' own goals = the official score of every match",
         status="pass" if score_ok.all() else "issue", detail=f"{int(score_ok.sum())} of {len(played)} matches"),
    dict(area="Match data", check="Every match has xG for both clubs (from player histories)",
         status="pass" if xg_cover.all() else "issue", detail=f"{int(xg_cover.sum())} of {len(played)} matches"),
    dict(area="Players", check="Season goals = sum of each player's match goals",
         status="pass" if goals_ok == len(common) else "minor", detail=f"{goals_ok} of {len(common)} players"),
    dict(area="Players", check="Season xG = sum of each player's match xG (within 0.05)",
         status="pass" if xg_ok == len(common) else "minor", detail=f"{xg_ok} of {len(common)} players"),
    dict(area="Fixtures", check=f"Next gameweeks ({GWS[0]}–{GWS[-1]}) have a fixture for every club",
         status="pass" if (fx_per_club.reindex(clubs).fillna(0) == len(GWS)).all() else "minor",
         detail=(f"{len(upcoming)} matches" if (fx_per_club.reindex(clubs).fillna(0) == len(GWS)).all() else
                 "Blank or double gameweeks: " + ", ".join(f"{c} {int(n)}" for c, n in fx_per_club.reindex(clubs).fillna(0).items() if n != len(GWS)))),
    dict(area="Understat", check="Match xG cross-check against Understat",
         status="pass" if us_r is not None and us_r > 0.8 else "minor", detail=US_STATUS),
    dict(area="Workbook", check="GoalSoon workbook", status="pass" if WB_OK else "minor", detail=WB_STATUS),
]

# ================================================================ print
print(f"Data to GW {NEXT - 1} ({len(played)} matches); next GW {NEXT}; model mu={mu:.2f}, "
      f"home ratio={home_ratio:.3f}, shrink={SHRINK:.3f}, goals weight={GOAL_W}")
print("\n=== Team strength (opponent-adjusted, shrunk; >1 attack good, <1 defence good) ===")
print(TEAMS.sort_values("net", ascending=False).to_string())
print(f"\n=== GW{GWS[0]}-{GWS[-1]} team projections ===")
print(team5.sort_values("exp_clean_sheets", ascending=False).to_string())
for pos in ["FWD", "MID", "DEF", "GKP"]:
    print(f"\n=== {pos}: projected FPL points GW{GWS[0]}-{GWS[-1]} ===")
    print(PL[PL.pos == pos].head(10).drop(columns="news").round(2).to_string(index=False))
print(f"\nOur next-GW projection vs FPL's own ep_next: r = {model_vs_fpl_r}")
print("\n=== Luck: points vs expected points ===")
print(d.assign(pts_minus_xpts=d.pts - d.xpts).sort_values("pts_minus_xpts").round(2).to_string())
print("\n=== Biggest xG underperformers (450+ min) ===")
print(E[E.minutes >= 450].sort_values("finishing_gap")[["name", "club", "goals_scored", "expected_goals", "finishing_gap"]].head(8).round(2).to_string(index=False))
print("\n=== Statistical tests ===")
for k, v in acad.items():
    print(f"{k}: {v}")
print("\n=== Checks ===")
for c in checks:
    print(f"[{c['status']}] {c['check']}: {c['detail']}")

# ================================================================ dashboard export
code = Path(__file__).read_text(encoding="utf8")
DASH = OUT / "dash"; DASH.mkdir(exist_ok=True)
sources = "FPL API (bootstrap-static, fixtures, player histories)"
sources += "; Understat" if us_r is not None else ""
sources += f"; {Path(F).name}" if WB_OK else ""
meta = [dict(label="analysis.py", value=code, type="code", lang="python"), dict(label="Input", value=sources)]


def dump(name, df):
    rows = json.loads(df.to_json(orient="records", double_precision=3))
    (DASH / f"{name}.json").write_text(json.dumps(dict(rows=rows, meta=meta), ensure_ascii=False), encoding="utf8")


dump("luck", d.assign(pts_minus_xpts=d.pts - d.xpts).round(2).reset_index().rename(columns={"index": "club"}))
dump("next5", team5.reset_index())
dump("fixtures", FX[["club", "event", "opp", "ha", "xGF", "xGA", "cs", "win"]].round(3))
dump("teams", TEAMS.reset_index().rename(columns={"index": "club"}))
pl_out = PL.copy()
pl_out["avail_pct"] = (pl_out["avail"] * 100).round().astype(int)
pl_out["selected_by_percent"] = pl_out["selected_by_percent"].round(1)
dump("players", pl_out.drop(columns=["avail"]).round(2))
tests = [
    dict(id="corr_gd", test="Correlation of points with goal difference", estimate=acad["corr_points"]["gd"], p=None),
    dict(id="corr_xgd", test="Correlation of points with xG difference", estimate=acad["corr_points"]["xgd"], p=None),
    dict(id="corr_xpts", test="Correlation of points with expected points", estimate=acad["corr_points"]["xpts"], p=None),
    dict(id="pdo", test="Finishing + goalkeeping luck vs points above expected (r)", estimate=acad["pdo_vs_pts_minus_xpts_r"], p=None),
    dict(id="sched", test="Rank agreement of xG strength before and after adjusting for opponents (Spearman)", estimate=acad["schedule_adj_rank_corr"], p=None),
    dict(id="player_xg", test="Player goals vs official xG, 450+ minutes (r)", estimate=acad["player_goals_xg_r"], p=None),
    dict(id="model_fpl", test="Our next-gameweek projection vs FPL's own expected points (r)", estimate=model_vs_fpl_r, p=None),
    dict(id="home", test="Home minus away points per game", estimate=acad["home_adv_ppg"], p=acad["home_adv_wilcoxon_p"]),
    dict(id="home_goals", test="Home goals per away goal", estimate=acad["home_goal_ratio"], p=None),
    dict(id="rest", test=f"Short (≤4 days) minus longer league rest, same club (points per game, {acad['rest_clubs']} clubs)",
         estimate=acad["rest_within"], p=None),
]
if WB_OK:
    tests += [dict(id="minutes", test="Goals spread evenly over time (stoppage-adjusted)", estimate=None, p=acad["minute_chi2_p_stoppage_adjusted"]),
              dict(id="referee", test="Referees differ in home win rate", estimate=None, p=acad["referee_homewin_chi2_p"])]
dump("tests", pd.DataFrame(tests))
dump("minutes", minutes_rows)
dump("checks", pd.DataFrame(checks))
print("\nDashboard files written to", DASH)
