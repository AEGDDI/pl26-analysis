"""Download the public Fantasy Premier League data used by analysis.py.

Usage:  python fpl_fetch.py
Saves to data/fpl/ (no login needed):
  bootstrap-static.json  players, clubs, gameweeks, scoring rules
  fixtures.json          every fixture, with scores once played
  histories.json         match-by-match history (incl. xG) of every player who has played
"""
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = "https://fantasy.premierleague.com/api/"
OUT = Path("data/fpl")


def get(path, tries=4):
    req = urllib.request.Request(BASE + path, headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)              # parsed as data only
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt == tries - 1:
                raise
            print(f"  retry {path} after {e}")
            time.sleep(2 ** attempt)


def save(name, data):
    (OUT / f"{name}.json").write_text(json.dumps(data), encoding="utf8")
    print("saved", OUT / f"{name}.json")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    boot = get("bootstrap-static/")
    save("bootstrap-static", boot)
    save("fixtures", get("fixtures/"))
    ids = [e["id"] for e in boot["elements"] if e["minutes"] > 0]
    hist = {}
    for i, pid in enumerate(ids, 1):
        hist[pid] = get(f"element-summary/{pid}/")["history"]
        if i % 100 == 0:
            print(f"  {i}/{len(ids)} player histories")
        time.sleep(0.05)                         # be polite to the API
    save("histories", hist)


if __name__ == "__main__":
    main()
