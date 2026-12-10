"""Optional: download match-level xG from Understat, used by analysis.py as a cross-check.

Usage:  python understat_fetch.py [season]      (season = starting year, default 2026)
Saves data/understat/matches.json as a list of
  {"date", "home", "away", "home_goals", "away_goals", "home_xg", "away_xg"}.

Understat has no official API. This script tries its JSON endpoint and then the
league page's embedded data. If both fail (for example, while the site is down for
maintenance), it prints a message and exits without error, and analysis.py simply
skips the Understat cross-check.
"""
import codecs
import json
import re
import sys
import urllib.request
from pathlib import Path

SEASON = sys.argv[1] if len(sys.argv) > 1 else "2026"
OUT = Path("data/understat")
UA = {"User-Agent": "Mozilla/5.0", "X-Requested-With": "XMLHttpRequest"}


def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf8", "replace")


def from_api():
    data = json.loads(fetch(f"https://understat.com/getLeagueData/EPL/{SEASON}"))
    return data["dates"]


def from_page():
    html = fetch(f"https://understat.com/league/EPL/{SEASON}")
    m = re.search(r"datesData\s*=\s*JSON\.parse\('(.+?)'\)", html)
    if not m:
        raise ValueError("no datesData on the league page")
    return json.loads(codecs.decode(m.group(1), "unicode_escape"))


def main():
    dates = None
    for source in (from_api, from_page):
        try:
            dates = source()
            break
        except Exception as e:                   # site down, layout changed, or blocked
            print(f"Understat {source.__name__} failed: {e}")
    if dates is None:
        print("Understat unavailable; skipping (analysis.py will run without it).")
        return
    rows = [dict(date=d["datetime"][:10], home=d["h"]["title"], away=d["a"]["title"],
                 home_goals=int(d["goals"]["h"]), away_goals=int(d["goals"]["a"]),
                 home_xg=float(d["xG"]["h"]), away_xg=float(d["xG"]["a"]))
            for d in dates if d.get("isResult")]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "matches.json").write_text(json.dumps(rows), encoding="utf8")
    print(f"saved {OUT / 'matches.json'} ({len(rows)} matches)")


if __name__ == "__main__":
    main()
