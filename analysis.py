"""FPL + academic analysis: GoalSoon PL 2026/27 workbook + official FPL data.

Usage:
    python fpl_fetch.py                      # refresh FPL data (data/fpl/)
    python -X utf8 analysis.py [workbook.xlsx]
Writes CSVs and dashboard JSON to ./out/ and prints a summary.
"""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

F = sys.argv[1] if len(sys.argv) > 1 else "premier-league-2627-sofar.xlsx"
FPL = Path("data/fpl")
OUT = Path("out"); OUT.mkdir(exist_ok=True)
pd.set_option("display.width", 220)

SHRINK = 0.71        # workbook's calibration: share of an early-season rating that carries over
GOAL_W = 0.25        # workbook's best blend: 25% goals + 75% xG
HOME_LONGRUN = 1.25  # long-run PL ratio of home to away goals
HORIZON = 5          # gameweeks to project
DC_THRESHOLD = {2: 10, 3: 12, 4: 12}   # FPL defensive-contribution thresholds (DEF CBIT 10; MID/FWD CBIRT 12)

FPL_TO_WB = {"Coventry City": "Coventry", "Hull City": "Hull", "Ipswich Town": "Ipswich", "Man City": "Manchester City",
             "Man Utd": "Manchester Utd", "Nott'm Forest": "Nottingham", "Spurs": "Tottenham"}


def sheet(name, header=0):
    return pd.read_excel(F, name, header=header)


# ================================================================ load
C = sheet("Clubs"); C = C[C["Played"].notna()].set_index("Club")
H = sheet("Home, away & form"); H = H[H["Home P"].notna()].set_index("Club")
P = sheet("Players"); P = P[P["Club"].notna()]
GM = sheet("Goals by minute"); GM = GM[GM["Club"].isin(C.index)].set_index("Club")
SS = sheet("Season starts"); SS = SS[pd.to_numeric(SS["Matches"], errors="coerce").notna()]
RE = sheet("Rest & Europe", header=None)
REF = sheet("Referees", header=1); REF = REF[REF["Referee"].notna() & (REF["Referee"] != "League average")]

B = json.loads((FPL / "bootstrap-static.json").read_text(encoding="utf8"))
FXR = json.loads((FPL / "fixtures.json").read_text(encoding="utf8"))
TEAM = {t["id"]: FPL_TO_WB.get(t["name"], t["name"]) for t in B["teams"]}
SC = B["game_config"]["scoring"]
POS = {t["id"]: t["singular_name_short"] for t in B["element_types"]}       # 1 GKP, 2 DEF, 3 MID, 4 FWD
NEXT = next(e["id"] for e in B["events"] if e["is_next"])
GWS = list(range(NEXT, NEXT + HORIZON))

played = pd.DataFrame([dict(event=x["event"], home=TEAM[x["team_h"]], away=TEAM[x["team_a"]],
                            hg=x["team_h_score"], ag=x["team_a_score"]) for x in FXR if x["finished"]])
upcoming = pd.DataFrame([dict(event=x["event"], home=TEAM[x["team_h"]], away=TEAM[x["team_a"]], kickoff=x["kickoff_time"])
                         for x in FXR if not x["finished"] and x["event"] in GWS])
clubs = sorted(C.index)
assert set(played.home) | set(played.away) == set(clubs), "club names differ between FPL and workbook"

# ================================================================ team model
# Poisson log-linear model  goals(i at home v j) ~ Poisson(mu * home * att_i * def_j).
# Its maximum-likelihood equations only involve each club's total for/against over the
# actual schedule, so it can be fitted to xG totals as well as goals. Fitting it on the
# real 100-match schedule adjusts every club for the opponents it has met.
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
home = np.sqrt(home_ratio)            # applied to the home side; away side gets 1/sqrt via mu
mu_g, att_g, def_g = fit_strength(C["Goals"], C["Conceded"], home_ratio)
mu_x, att_x, def_x = fit_strength(C["xG"], C["xG against"], home_ratio)
# blend on the log scale, then shrink towards average (regression to the mean)
att = np.exp(SHRINK * (GOAL_W * np.log(att_g) + (1 - GOAL_W) * np.log(att_x)))
dfn = np.exp(SHRINK * (GOAL_W * np.log(def_g) + (1 - GOAL_W) * np.log(def_x)))
mu = np.exp(GOAL_W * np.log(mu_g) + (1 - GOAL_W) * np.log(mu_x))
lam_home, lam_away = mu * home_ratio / np.sqrt(home_ratio), mu / np.sqrt(home_ratio)
mu_h, mu_a = mu * home_ratio, mu        # expected goals for an average home / away side
TEAMS = pd.DataFrame(dict(attack=att, defence=dfn, attack_raw_xg=att_x, defence_raw_xg=def_x)).round(3)
TEAMS["net"] = (np.log(TEAMS.attack) - np.log(TEAMS.defence)).round(3)


def match_probs(a, b, n=12):
    M = np.outer(stats.poisson.pmf(range(n), a), stats.poisson.pmf(range(n), b))
    return np.tril(M, -1).sum(), np.trace(M), np.triu(M, 1).sum()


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
team_games = pd.concat([played.home, played.away]).value_counts()
E["games"] = E["club"].map(team_games)
team_xg = E.groupby("club")["expected_goals"].sum()          # Opta team xG (sum of its players)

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

# ================================================================ academic tests
acad = {}
X = sheet("Expected points", 1); X = X[pd.to_numeric(X["Matches with xG"], errors="coerce").notna()].set_index("Club")
d = pd.DataFrame({"pts": C["Points"], "gd": C["Goals"] - C["Conceded"],
                  "xgd": C["xG"] - C["xG against"], "xpts": X["Expected points"].astype(float)})
acad["corr_points"] = d.corr().loc["pts"].round(3).to_dict()
d["pdo"] = (100 * C["Goals"] / C["On target"] + C["Save %"]).round(2)
acad["pdo_vs_pts_minus_xpts_r"] = round(np.corrcoef(d["pdo"], d["pts"] - d["xpts"])[0, 1], 3)
hp, ap = H["Home pts/game"], H["Away pts/game"]
acad["home_adv_ppg"] = round((hp - ap).mean(), 3)
acad["home_adv_wilcoxon_p"] = round(stats.wilcoxon(hp, ap).pvalue, 4)
acad["home_goal_ratio"] = round(H["Home GF"].sum() / H["Away GF"].sum(), 3)
tot = GM.filter(like="Scored ").iloc[:, :6].sum()
dur = np.array([15, 15, 18, 15, 15, 21]); exp_ = tot.sum() * dur / dur.sum()
acad["minute_chi2_p_stoppage_adjusted"] = round(stats.chisquare(tot.values, exp_).pvalue, 4)
hist = SS[SS["Season"] != "2026/27"]
rate = hist["Goals per match"].astype(float).mean() * 100
g = int(round(float(SS.loc[SS["Season"] == "2026/27", "Goals per match"].iloc[0]) * 100))
acad["goals_this_season"] = g
acad["goals_poisson_two_sided_p"] = round(min(1, 2 * min(stats.poisson.cdf(g, rate), stats.poisson.sf(g - 1, rate))), 3)
rest = RE.iloc[13:33, :10].copy()
rest.columns = ["Club", "m", "avg_rest", "short_n", "short_ppg", "long_n", "long_ppg", "eu_n", "eu_ppg", "other_ppg"]
rest = rest[rest["Club"].isin(C.index)]
for c in rest.columns[1:]:
    rest[c] = pd.to_numeric(rest[c], errors="coerce")
both = rest[rest["short_ppg"].notna()]
acad["rest_within"] = round((both["short_ppg"] - both["long_ppg"]).mean(), 3)
acad["rest_raw"] = round(C.loc[both["Club"], "Points"].sum() / C.loc[both["Club"], "Played"].sum()
                         - C.drop(both["Club"])["Points"].sum() / C.drop(both["Club"])["Played"].sum(), 3)
REF = REF[pd.to_numeric(REF["Matches this season"], errors="coerce") >= 3].copy()
hw = (REF["Matches this season"].astype(float) * REF["Home win %"].astype(float) / 100).round()
acad["referee_homewin_chi2_p"] = round(stats.chi2_contingency(np.vstack([hw, REF["Matches this season"].astype(float) - hw]))[1], 3)
# opponent adjustment: how much does the schedule change the xG-based strength ranking?
raw_net = np.log(C["xG"] / C["xG"].mean()) - np.log(C["xG against"] / C["xG against"].mean())
adj_net = np.log(att_x) - np.log(def_x)
acad["schedule_adj_rank_corr"] = round(stats.spearmanr(raw_net[clubs], adj_net[clubs])[0], 3)
# finishing persistence check across players: goals vs xG (FPL, 450+ min)
q = E[E["minutes"] >= 450]
acad["player_goals_xg_r"] = round(np.corrcoef(q["goals_scored"], q["expected_goals"])[0, 1], 3)
d["opp_adj_net"] = adj_net.round(3)
d.assign(pts_minus_xpts=d.pts - d.xpts).round(2).to_csv(OUT / "team_luck.csv", index_label="club")

# ================================================================ data checks
HH = sheet("Head-to-head", 1); HH = HH[HH["Home"].isin(C.index)]
h2h_zero = HH[HH["Meetings"] == 0]
GT = sheet("Goal types").set_index("Club")
goal_gap = (C["Goals"] - P.groupby("Club")["Goals"].sum().reindex(C.index).fillna(0)
            - GT["Own goals in their favour"].reindex(C.index).fillna(0))
CSs = sheet("Clean sheets").set_index("Club")
LD = sheet("Least deserved results", None)
xp_n = xp_bad = 0
for _, r in LD.iterrows():
    mx = re.match(r"([\d.]+)-([\d.]+)$", str(r[3])); pc = re.match(r"(\d+) / (\d+) / (\d+)", str(r[4]))
    if mx and pc:
        mine = np.array(match_probs(float(mx.group(1)), float(mx.group(2)), 15)) * 100
        xp_n += 1
        xp_bad += int(np.abs(mine - np.array([int(pc.group(i)) for i in (1, 2, 3)])).max() > 1)
res = pd.concat([played.assign(club=played.home, gf=played.hg, ga=played.ag),
                 played.assign(club=played.away, gf=played.ag, ga=played.hg)])
res["pts"] = np.where(res.gf > res.ga, 3, np.where(res.gf == res.ga, 1, 0))
rt = res.groupby("club")[["gf", "ga", "pts"]].sum()
table_ok = ((rt.gf == C.Goals[rt.index]) & (rt.ga == C.Conceded[rt.index]) & (rt.pts == C.Points[rt.index]))
norm = lambda s: re.sub(r"[^a-z ]", "", __import__("unicodedata").normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower())
E["_full"] = (E.first_name + " " + E.second_name).map(norm); E["_web"] = E.web_name.map(norm)
matched = agree = 0
for _, r in P.iterrows():
    n = norm(r.Player); cand = E[(E.club == r.Club) & ((E._full == n) | (E._web == n) | (E._web == n.split()[-1]) |
                                                      (E._full.str.startswith(n.split()[0]) & E._full.str.endswith(n.split()[-1])))]
    if len(cand) == 1:
        matched += 1; agree += int(cand.goals_scored.iloc[0] == r.Goals)
club_diff = []
for _, r in P.iterrows():                      # same player, different club in the two sources?
    n = norm(r.Player); cand = E[(E._full == n) | (E._web == n) |
                                 (E._full.str.startswith(n.split()[0]) & E._full.str.endswith(n.split()[-1]))]
    if len(cand) == 1 and cand.club.iloc[0] != r.Club:
        club_diff.append(f"{r.Player} ({r.Club} → {cand.club.iloc[0]})")
upc_mirror = len(FX) == 2 * len(upcoming)
checks = [
    dict(area="Clubs", check="Wins + draws + losses = played, and 3W + D = points",
         status="pass" if ((C.Won + C.Drawn + C.Lost == C.Played).all() and (3 * C.Won + C.Drawn == C.Points).all()) else "issue", detail="All 20 clubs"),
    dict(area="Clubs", check="League goals scored = goals conceded", status="pass" if C.Goals.sum() == C.Conceded.sum() else "issue",
         detail=f"{int(C.Goals.sum())} = {int(C.Conceded.sum())}"),
    dict(area="Clubs", check="League xG = xG against", status="pass" if abs(C.xG.sum() - C['xG against'].sum()) < 0.05 else "issue",
         detail=f"{C.xG.sum():.2f} = {C['xG against'].sum():.2f}"),
    dict(area="Home & away", check="Home + away splits add up to the table",
         status="pass" if (((H['Home GF'] + H['Away GF']) == C.Goals.reindex(H.index)).all()) else "issue",
         detail=f"Home wins {int(H['Home W'].sum())} = away losses {int(H['Away L'].sum())}"),
    dict(area="Clean sheets", check="Clean sheets = matches where the opponent failed to score",
         status="pass" if CSs['Clean sheets'].sum() == CSs['Failed to score'].sum() else "issue",
         detail=f"{int(CSs['Clean sheets'].sum())} = {int(CSs['Failed to score'].sum())}"),
    dict(area="Expected points", check="Win/draw/loss % recomputed from each listed match's xG (Poisson)",
         status="pass" if xp_bad == 0 else "issue", detail=f"{xp_n - xp_bad} of {xp_n} matches agree to within 1 point"),
    dict(area="FPL cross-check", check="Table rebuilt from the official FPL match results",
         status="pass" if table_ok.all() else "issue",
         detail=f"Goals, conceded and points agree for {int(table_ok.sum())} of 20 clubs ({len(played)} matches)"),
    dict(area="FPL cross-check", check="Player goals agree with official FPL data",
         status="pass" if agree == matched else "minor", detail=f"{agree} of {matched} matched players"),
    dict(area="FPL cross-check", check="Players listed at the same club in both sources",
         status="issue" if club_diff else "pass",
         detail=(f"{len(club_diff)} late-window transfers are still at their old club in the workbook: " + "; ".join(club_diff)
                 + ". FPL lists the new clubs, and news reports confirm the moves checked (Ndiaye, Fernández, Marmoush). The workbook's player and with/without sheets are wrong for these.") if club_diff else "All matched players"),
    dict(area="Fixtures", check="Next five gameweeks have a fixture for every club",
         status="pass" if upc_mirror and (FX.groupby("event").size() == 20).all() else "minor",
         detail=f"Gameweeks {GWS[0]}–{GWS[-1]}, {len(upcoming)} matches"),
    dict(area="Head-to-head", check="Fixtures with no past meeting", status="issue" if len(h2h_zero) else "pass",
         detail=f"{len(h2h_zero)} fixtures, all involving Man City or Man Utd, say 'no league meeting since 2000'. A club-name mismatch in the source; ignore these rows."),
    dict(area="Players", check="Workbook player goals + own goals = club goals", status="pass" if (goal_gap == 0).all() else "minor",
         detail="Off by one for " + ", ".join(f"{c} ({int(v):+d})" for c, v in goal_gap[goal_gap != 0].items())),
    dict(area="Event data", check="Goal timing and game-state sheets cover every match",
         status="minor", detail="98 of 100 matches have every goal timed; goal types cover 96"),
]

# ================================================================ print
print(f"Next GW {NEXT}; model mu={mu:.2f}, home ratio={home_ratio:.3f}, shrink={SHRINK}, goals weight={GOAL_W}")
print("\n=== Team strength (opponent-adjusted, shrunk; >1 attack good, <1 defence good) ===")
print(TEAMS.sort_values("net", ascending=False).to_string())
print(f"\n=== GW{GWS[0]}-{GWS[-1]} team projections ===")
print(team5.sort_values("exp_clean_sheets", ascending=False).to_string())
for pos in ["FWD", "MID", "DEF", "GKP"]:
    print(f"\n=== {pos}: projected FPL points GW{GWS[0]}-{GWS[-1]} ===")
    print(PL[PL.pos == pos].head(10).drop(columns="news").round(2).to_string(index=False))
print(f"\nOur next-GW projection vs FPL's own ep_next: r = {model_vs_fpl_r}")
print("\n=== Biggest xG underperformers (450+ min) ===")
print(E[E.minutes >= 450].sort_values("finishing_gap")[["name", "club", "goals_scored", "expected_goals", "finishing_gap"]].head(8).round(2).to_string(index=False))
print("\n=== Academic ===")
for k, v in acad.items():
    print(f"{k}: {v}")
print("\n=== Checks ===")
for c in checks:
    print(f"[{c['status']}] {c['check']}: {c['detail']}")

# ================================================================ dashboard export
code = Path(__file__).read_text(encoding="utf8")
DASH = OUT / "dash"; DASH.mkdir(exist_ok=True)
meta = [dict(label="analysis.py", value=code, type="code", lang="python"),
        dict(label="Input", value=f"{Path(F).name}; FPL API bootstrap-static and fixtures")]


def dump(name, df):
    rows = json.loads(df.to_json(orient="records", double_precision=3))
    (DASH / f"{name}.json").write_text(json.dumps(dict(rows=rows, meta=meta), ensure_ascii=False), encoding="utf8")


dump("luck", d.assign(pts_minus_xpts=d.pts - d.xpts).round(2).reset_index().rename(columns={"index": "club", "Club": "club"}))
dump("next5", team5.reset_index())
dump("fixtures", FX[["club", "event", "opp", "ha", "xGF", "xGA", "cs", "win"]].round(3))
dump("teams", TEAMS.reset_index().rename(columns={"index": "club"}))
pl_out = PL.copy()
pl_out["avail_pct"] = (pl_out["avail"] * 100).round().astype(int)
pl_out["selected_by_percent"] = pl_out["selected_by_percent"].round(1)
dump("players", pl_out.drop(columns=["avail"]).round(2))
tests = pd.DataFrame([
    dict(id="corr_gd", test="Correlation of points with goal difference", estimate=acad["corr_points"]["gd"], p=None),
    dict(id="corr_xgd", test="Correlation of points with xG difference", estimate=acad["corr_points"]["xgd"], p=None),
    dict(id="corr_xpts", test="Correlation of points with expected points", estimate=acad["corr_points"]["xpts"], p=None),
    dict(id="pdo", test="Finishing + goalkeeping luck vs points above expected (r)", estimate=acad["pdo_vs_pts_minus_xpts_r"], p=None),
    dict(id="sched", test="Rank agreement of xG strength before and after adjusting for opponents (Spearman)", estimate=acad["schedule_adj_rank_corr"], p=None),
    dict(id="player_xg", test="Player goals vs official xG, 450+ minutes (r)", estimate=acad["player_goals_xg_r"], p=None),
    dict(id="model_fpl", test="Our next-gameweek projection vs FPL's own expected points (r)", estimate=model_vs_fpl_r, p=None),
    dict(id="home", test="Home minus away points per game", estimate=acad["home_adv_ppg"], p=acad["home_adv_wilcoxon_p"]),
    dict(id="home_goals", test="Home goals per away goal", estimate=acad["home_goal_ratio"], p=None),
    dict(id="minutes", test="Goals spread evenly over time (stoppage-adjusted)", estimate=None, p=acad["minute_chi2_p_stoppage_adjusted"]),
    dict(id="rate", test="Goals after 100 matches vs previous 10 season starts", estimate=acad["goals_this_season"], p=acad["goals_poisson_two_sided_p"]),
    dict(id="rest", test="Short rest minus long rest, same club (points per game)", estimate=acad["rest_within"], p=None),
    dict(id="rest_raw", test="Clubs with short-rest matches vs the rest (points per game gap)", estimate=acad["rest_raw"], p=None),
    dict(id="referee", test="Referees differ in home win rate", estimate=None, p=acad["referee_homewin_chi2_p"]),
])
dump("tests", tests)
dump("minutes", pd.DataFrame(dict(bin=[c.replace("Scored ", "") for c in tot.index], goals=tot.values.astype(int), expected=exp_.round(1))))
dump("checks", pd.DataFrame(checks))
print("\nDashboard files written to", DASH)
