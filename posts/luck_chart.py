"""Static chart for the post on luck: points minus expected points, by club.

Run from the project folder after analysis.py:  python posts/luck_chart.py
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
info = json.loads((ROOT / "out/dash/info.json").read_text(encoding="utf8"))["rows"][0]
d = pd.read_csv(ROOT / "out/team_luck.csv").sort_values("pts_minus_xpts").reset_index(drop=True)
d["club"] = d.club.replace({"Manchester Utd": "Man Utd", "Manchester City": "Man City", "Nottingham": "Nott'm Forest"})

BG, INK, MUTED, GREY = "#fcfcfb", "#0b0b0b", "#52514e", "#c3c2b7"
ABOVE, BELOW = "#2a78d6", "#e34948"
plt.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans"]

fig = plt.figure(figsize=(7.2, 9), dpi=150, facecolor=BG)
ax = fig.add_axes([0.05, 0.105, 0.9, 0.715], facecolor=BG)
for y, v in enumerate(d.pts_minus_xpts):
    ax.barh(y, v, height=0.62, color=ABOVE if v > 0 else BELOW, zorder=2)
    right = v >= 0
    ax.text(v + (0.15 if right else -0.15), y, f"{v:+.1f}".replace("-", "−"), va="center",
            ha="left" if right else "right", fontsize=10.5, color=INK)
    # club name on the empty side of the zero line
    ax.text(-0.2 if right else 0.2, y, d.club[y], va="center", ha="right" if right else "left", fontsize=11,
            color=INK, weight="bold" if d.club[y] == "Hull" else "normal")
ax.axvline(0, color=GREY, lw=1, zorder=3)
ax.set_xlim(-10, 9); ax.set_ylim(-0.7, len(d) - 0.3); ax.axis("off")

h = d.set_index("club").loc["Hull"]
fig.text(0.05, 0.945, f"Hull have {h.pts_minus_xpts:.0f} more points than their chances suggest", fontsize=17, weight="bold", color=INK)
fig.text(0.05, 0.895, f"Points minus expected points, Premier League 2026/27\nafter gameweek {info['last_gw']} "
         f"({info['matches']} matches)", fontsize=11.5, color=MUTED, linespacing=1.35)
fig.text(0.05, 0.85, "■", fontsize=12, color=BELOW); fig.text(0.08, 0.851, "Fewer points than expected", fontsize=11, color=MUTED)
fig.text(0.42, 0.85, "■", fontsize=12, color=ABOVE); fig.text(0.45, 0.851, "More points than expected", fontsize=11, color=MUTED)
fig.text(0.05, 0.035, "Expected points: each club's xG in a match is turned into win, draw and loss chances.\n"
         "Data: Fantasy Premier League API. Chart and code: github.com/AEGDDI/pl26-analysis", fontsize=9, color=MUTED, linespacing=1.4)
out = ROOT / f"posts/luck_gw{info['last_gw']}.png"
fig.savefig(out, facecolor=BG)
print("Wrote", out)
