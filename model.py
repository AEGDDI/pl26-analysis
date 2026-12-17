"""Team model shared by analysis.py and backtest.py."""
import numpy as np
import pandas as pd
from scipy import stats

SHRINK_K = 10 * (1 - 0.71) / 0.71   # 71% of the gap from average after 10 matches persists
GOAL_W = 0.25                        # blend: 25% goals + 75% xG (log scale)
HOME_LONGRUN = 1.25                  # long-run PL ratio of home to away goals


def is_played(x):
    """True once an FPL fixture has ended.

    FPL sets `finished_provisional` at full time but `finished` only after bonus points are
    confirmed, which can be a day later. Player histories already include the match by then,
    so relying on `finished` alone would drop a whole gameweek from the team model.
    """
    return bool(x["finished"] or x.get("finished_provisional"))


def match_probs(a, b, n=12):
    """Home win, draw, away win probabilities for two independent Poisson means."""
    M = np.outer(stats.poisson.pmf(range(n), a), stats.poisson.pmf(range(n), b))
    return np.tril(M, -1).sum(), np.trace(M), np.triu(M, 1).sum()


def fit_strength(played, clubs, gf, ga, home, iters=500):
    """Poisson log-linear model goals(i home v j) ~ Poisson(mu * home * att_i * def_j).

    Its maximum-likelihood equations only involve each club's totals for and against
    over the actual schedule, so it can be fitted to goal totals or to xG totals.
    """
    # A club with zero goals for (or against) after a few matches would get a strength of
    # exactly 0; floor the totals at a twentieth of a goal so early-season fits stay finite.
    idx = {c: i for i, c in enumerate(clubs)}
    h = played.home.map(idx).to_numpy(); a = played.away.map(idx).to_numpy(); n = len(clubs)
    gf_ = np.maximum(gf.reindex(clubs).to_numpy(float), 0.05)
    ga_ = np.maximum(ga.reindex(clubs).to_numpy(float), 0.05)
    att = np.ones(n); dfn = np.ones(n)
    mu = gf.sum() / (2 * len(played))
    for _ in range(iters):
        lh = mu * home * att[h] * dfn[a]
        la = mu * att[a] * dfn[h]
        att *= gf_ / (np.bincount(h, lh, n) + np.bincount(a, la, n))
        # refresh the expected goals before updating defence: updating both from the same
        # expectations corrects the overall level twice, so it swings back and forth forever
        lh = mu * home * att[h] * dfn[a]
        la = mu * att[a] * dfn[h]
        dfn *= ga_ / (np.bincount(a, lh, n) + np.bincount(h, la, n))
        g = np.exp(np.log(att).mean()); att /= g; mu *= g
        g = np.exp(np.log(dfn).mean()); dfn /= g; mu *= g
    att = pd.Series(att, clubs); dfn = pd.Series(dfn, clubs)
    return mu, att, dfn


def team_model(played, clubs, goal_w=GOAL_W, shrink_k=SHRINK_K, home_longrun=HOME_LONGRUN):
    """Fit the blended, shrunk team model on `played` (columns home, away, hg, ag, hxg, axg).

    Returns mu_h, mu_a, att, dfn, home_ratio, shrink.
    """
    gf = (played.groupby("home").hg.sum().add(played.groupby("away").ag.sum(), fill_value=0)).reindex(clubs).fillna(0)
    ga = (played.groupby("home").ag.sum().add(played.groupby("away").hg.sum(), fill_value=0)).reindex(clubs).fillna(0)
    xgf = (played.groupby("home").hxg.sum().add(played.groupby("away").axg.sum(), fill_value=0)).reindex(clubs).fillna(0)
    xga = (played.groupby("home").axg.sum().add(played.groupby("away").hxg.sum(), fill_value=0)).reindex(clubs).fillna(0)
    n_games = 2 * len(played) / len(clubs)
    shrink = n_games / (n_games + shrink_k)
    home_ratio = 0.5 * (played.hg.sum() / played.ag.sum()) + 0.5 * home_longrun
    mu_g, att_g, def_g = fit_strength(played, clubs, gf, ga, home_ratio)
    mu_x, att_x, def_x = fit_strength(played, clubs, xgf, xga, home_ratio)
    att = np.exp(shrink * (goal_w * np.log(att_g) + (1 - goal_w) * np.log(att_x)))
    dfn = np.exp(shrink * (goal_w * np.log(def_g) + (1 - goal_w) * np.log(def_x)))
    mu = np.exp(goal_w * np.log(mu_g) + (1 - goal_w) * np.log(mu_x))
    return dict(mu_h=mu * home_ratio, mu_a=mu, att=att, dfn=dfn, home_ratio=home_ratio, shrink=shrink,
                att_x=att_x, def_x=def_x)


def predict(m, home, away):
    """Expected goals and H/D/A probabilities for one fixture under fitted model m."""
    lh = m["mu_h"] * m["att"][home] * m["dfn"][away]
    la = m["mu_a"] * m["att"][away] * m["dfn"][home]
    return (lh, la) + match_probs(lh, la)
