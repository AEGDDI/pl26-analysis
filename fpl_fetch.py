"""Download the public Fantasy Premier League data used by analysis.py.

Usage:  python fpl_fetch.py
Saves data/fpl/bootstrap-static.json and data/fpl/fixtures.json (no login needed).
"""
import json
import urllib.request
from pathlib import Path

BASE = "https://fantasy.premierleague.com/api/"
OUT = Path("data/fpl"); OUT.mkdir(parents=True, exist_ok=True)

for name in ["bootstrap-static", "fixtures"]:
    req = urllib.request.Request(BASE + name + "/", headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)          # parsed as data only
    (OUT / f"{name}.json").write_text(json.dumps(data), encoding="utf8")
    print("saved", OUT / f"{name}.json")
