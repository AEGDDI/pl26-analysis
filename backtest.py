"""Rolling-origin back-test of the team model's next-gameweek predictions.

For each gameweek k from FIRST_ORIGIN on, the model is fitted only on matches of
gameweeks <= k and used to predict every finished match of gameweek k + 1. The
predictions are scored against the results and compared with simple baselines.

Usage:
    python -X utf8 backtest.py
Writes out/backtest_matches.csv and out/backtest_summary.csv and prints a summary.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from model import GOAL_W, SHRINK_K, is_played, match_probs, team_model

FPL = Path("data/fpl")
OUT = Path("out"); OUT.mkdir(exist_ok=True)
FIRST_ORIGIN = 3          # fit on GW1-3, predict GW4, and so on

# ---------------------------------------------------------------- data (same sources as analysis.py)
B = json.loads((FPL / "bootstrap-static.json").read_text(encoding="utf8"))
FXR = json.loads((FPL / "fixtures.json").read_text(encoding="utf8"))
HIST = json.loads((FPL / "histories.json").read_text(encoding="utf8"))
TEAM = {t["id"]: t["name"] for t in B["teams"]}
clubs = sorted(TEAM.values())

played = pd.DataFrame([dict(fid=x["id"], event=x["event"], home=TEAM[x["team_h"]], away=TEAM[x["team_a"]],
                            hg=x["team_h_score"], ag=x["team_a_score"]) for x in FXR if is_played(x)])
xg = {}
for hist in HIST.values():
    for h in hist:
        if h["minutes"] > 0:
            key = (h["fixture"], "h" if h["was_home"] else "a")
            xg[key] = xg.get(key, 0.0) + float(h["expected_goals"])
played["hxg"] = [xg.get((f, "h"), 0.0) for f in played.fid]
played["axg"] = [xg.get((f, "a"), 0.0) for f in played.fid]
played["result"] = np.select([played.hg > played.ag, played.hg == played.ag], [0, 1], 2)   # 0 H, 1 D, 2 A


# ---------------------------------------------------------------- forecasters: train -> test -> (lh, la, pH, pD, pA)
def model_fc(**kw):
    def fc(train, test):
        m = team_model(train, clubs, **kw)
        out = []
        for r in test.itertuples():
            lh = m["mu_h"] * m["att"][r.home] * m["dfn"][r.away]
            la = m["mu_a"] * m["att"][r.away] * m["dfn"][r.home]
            out.append((lh, la) + match_probs(lh, la))
        return out
    return fc


def home_only(train, test):
    """Every club equal; only the league's average home and away scoring."""
    lh, la = train.hg.mean(), train.ag.mean()
    return [(lh, la) + match_probs(lh, la)] * len(test)


def base_rates(train, test):
    """Share of home wins, draws and away wins so far; goals = league averages."""
    p = np.bincount(train.result, minlength=3) / len(train)
    return [(train.hg.mean(), train.ag.mean(), *p)] * len(test)


FORECASTERS = {
    "model (25% goals / 75% xG, shrunk)": model_fc(),
    "goals only, shrunk": model_fc(goal_w=1.0),
    "xG only, shrunk": model_fc(goal_w=0.0),
    "model, no shrinkage": model_fc(shrink_k=0.0),
    "home advantage only": home_only,
    "base rates": base_rates,
}


def score(df):
    p = df[["pH", "pD", "pA"]].to_numpy()
    p = p / p.sum(1, keepdims=True)
    y = np.eye(3)[df.result.to_numpy()]
    cp, cy = p.cumsum(1)[:, :2], y.cumsum(1)[:, :2]
    return pd.Series({
        "log-loss": -np.mean(np.log(np.clip((p * y).sum(1), 1e-12, None))),
        "Brier": np.mean(((p - y) ** 2).sum(1)),
        "RPS": np.mean(((cp - cy) ** 2).sum(1) / 2),
        "accuracy": np.mean(p.argmax(1) == df.result.to_numpy()),
        "goals MAE": np.mean(np.abs(np.r_[df.lh - df.hg, df.la - df.ag])),
    })


rows = []
last = int(played.event.max())
for k in range(FIRST_ORIGIN, last):
    train, test = played[played.event <= k], played[played.event == k + 1]
    if test.empty:
        continue
    for name, fc in FORECASTERS.items():
        for r, (lh, la, ph, pd_, pa) in zip(test.itertuples(), fc(train, test)):
            rows.append(dict(forecaster=name, origin=k, event=k + 1, home=r.home, away=r.away, hg=r.hg, ag=r.ag,
                             result=r.result, lh=lh, la=la, pH=ph, pD=pd_, pA=pa))
M = pd.DataFrame(rows)
summary = M.groupby("forecaster", sort=False).apply(score, include_groups=False)
n = M.groupby("forecaster", sort=False).size().iloc[0]

# paired bootstrap of the log-loss gap: main model minus the home-only baseline
main, ref = list(FORECASTERS)[0], "home advantage only"
ll = {f: -np.log(np.clip(M[M.forecaster == f][["pH", "pD", "pA"]].to_numpy()[np.arange(n), M[M.forecaster == f].result],
                         1e-12, None)) for f in (main, ref)}
d = ll[main] - ll[ref]
rng = np.random.default_rng(0)
boot = np.array([d[rng.integers(0, n, n)].mean() for _ in range(5000)])

# sensitivity of the main model's log-loss to the shrinkage constant and the goals weight
grid = []
for k_ in (0.0, 2.0, SHRINK_K, 8.0, 15.0):
    for w in (0.0, GOAL_W, 0.5, 1.0):
        fc = model_fc(goal_w=w, shrink_k=k_)
        sub = []
        for k in range(FIRST_ORIGIN, last):
            train, test = played[played.event <= k], played[played.event == k + 1]
            for r, (lh, la, ph, pd_, pa) in zip(test.itertuples(), fc(train, test)):
                sub.append(dict(result=r.result, hg=r.hg, ag=r.ag, lh=lh, la=la, pH=ph, pD=pd_, pA=pa))
        grid.append(dict(shrink_K=round(k_, 2), goal_w=w, **score(pd.DataFrame(sub))[["log-loss", "RPS"]]))
G = pd.DataFrame(grid)

M.to_csv(OUT / "backtest_matches.csv", index=False)
summary.to_csv(OUT / "backtest_summary.csv")
G.to_csv(OUT / "backtest_grid.csv", index=False)

pd.set_option("display.width", 200)
print(f"Rolling back-test: fit on GW1..k, predict GW k+1, k = {FIRST_ORIGIN}..{last - 1}; {n} matches predicted.")
mm = M[M.forecaster == main]      # one row per match (M repeats each match once per forecaster)
obs = np.bincount(mm.result, minlength=3) / n
print(f"Outcome shares in the test matches: H {obs[0]:.1%}, D {obs[1]:.1%}, A {obs[2]:.1%}")
print(f"Average chances given by the model:  H {mm.pH.mean():.1%}, D {mm.pD.mean():.1%}, A {mm.pA.mean():.1%}")
print("\n" + summary.round(4).to_string())
print(f"\nLog-loss gap, model minus home-only: {d.mean():+.4f} "
      f"(95% bootstrap interval {np.percentile(boot, 2.5):+.4f} to {np.percentile(boot, 97.5):+.4f}; "
      f"P(gap < 0) = {np.mean(boot < 0):.0%})")
print("\nSensitivity (log-loss by shrinkage K and goals weight):")
print(G.pivot(index="shrink_K", columns="goal_w", values="log-loss").round(4).to_string())
