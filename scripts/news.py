#!/usr/bin/env python3
"""Collect the last two days of industry news for the paper. Free, no key, no Apify cost.

Two public feeds:
  - Google News, one search per topic in config.json's news.topics
  - Hacker News, stories with 30 or more points on the same topics (off with news.hacker_news = false)
Neither carries posts from X. Claude looks for those itself with web search while writing the
paper (see SKILL.md, "Industry news"), because X has no free feed.

Saves runs/<run>/news.json and prints a numbered list. Claude picks the few stories that matter
and writes them into editorial.json as industry_news; render.py checks each one has its source.

Usage:
  python3 scripts/news.py                 collect for the latest run
  python3 scripts/news.py --topics "Claude Code, AI video"   use these instead of config.json's
"""
from __future__ import annotations

import argparse
import datetime as _dt
import email.utils
import json
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (UserError, fmt_age, hours_between, iso, load_config, now_utc, parse_time,  # noqa: E402
                    resolve_run, run_main, runs_dir, strip_long_dashes, write_json)

UA = {"User-Agent": "creator-newspaper-skill/2.0"}
MAX_BYTES = 5_000_000


def get(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
        return r.read(MAX_BYTES)


def google_news(topic: str, hours: int) -> List[Dict[str, Any]]:
    days = max(1, -(-hours // 24))
    q = urllib.parse.urlencode({"q": "%s when:%dd" % (topic, days), "hl": "en-US", "gl": "US", "ceid": "US:en"})
    raw = get("https://news.google.com/rss/search?" + q).decode("utf-8")
    # A feed never needs a DOCTYPE; refusing one blocks entity-expansion tricks in the XML parser.
    if "<!DOCTYPE" in raw or "<!ENTITY" in raw:
        raise ValueError("unexpected feed format")
    out = []
    for it in ET.fromstring(raw.encode("utf-8")).iter("item"):
        source = (it.findtext("source") or "").strip()
        title = (it.findtext("title") or "").strip()
        if source and title.endswith(" - " + source):
            title = title[: -len(source) - 3]
        try:
            when = email.utils.parsedate_to_datetime(it.findtext("pubDate") or "")
        except (TypeError, ValueError):
            continue
        out.append({"title": title, "source": source or "Google News", "url": (it.findtext("link") or "").strip(),
                    "published_at": iso(when), "topic": topic, "feed": "Google News"})
    return out


def hacker_news(topic: str, since: _dt.datetime) -> List[Dict[str, Any]]:
    q = urllib.parse.urlencode({"query": topic, "tags": "story", "hitsPerPage": 10,
                                "numericFilters": "points>=30,created_at_i>%d" % int(since.timestamp())})
    hits = json.loads(get("https://hn.algolia.com/api/v1/search_by_date?" + q).decode("utf-8")).get("hits", [])
    return [{"title": h.get("title") or "", "source": "Hacker News", "points": h.get("points"),
             "url": h.get("url") or "https://news.ycombinator.com/item?id=%s" % h.get("objectID"),
             "published_at": iso(parse_time(h.get("created_at"))), "topic": topic, "feed": "Hacker News"} for h in hits]


def key(title: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", title.lower()).split()[:9])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run")
    ap.add_argument("--topics", help="comma separated, instead of config.json's news.topics")
    args = ap.parse_args()
    cfg = load_config()
    n = cfg["news"]
    topics = [t.strip() for t in args.topics.split(",")] if args.topics else [str(t).strip() for t in n["topics"]]
    topics = [t for t in topics if t]
    if not topics:
        raise UserError("No news topics yet. Add 3 to 6 search words for the niche to news.topics in config.json.")
    run_id = resolve_run(args.run)
    now = now_utc()
    since = now - _dt.timedelta(hours=int(n["hours"]))
    found: List[Dict[str, Any]] = []
    problems: List[str] = []
    for t in topics:
        feeds = [("Google News", lambda: google_news(t, int(n["hours"])))]
        if n.get("hacker_news", True):
            feeds.append(("Hacker News", lambda: hacker_news(t, since)))
        for name, fn in feeds:
            try:  # one dead feed must not cost the reader the others
                found.append({"_batch": fn()})
            except Exception as exc:  # noqa: BLE001
                problems.append("%s for %r did not answer: %s" % (name, t, exc))
    seen, items = {}, []
    for batch in found:
        kept = 0
        for it in sorted(batch["_batch"], key=lambda x: x["published_at"] or "", reverse=True):
            when = parse_time(it["published_at"])
            if not it["title"] or not it["url"].startswith("https://") and not it["url"].startswith("http://"):
                continue
            if not when or when < since:
                continue
            k = key(it["title"])
            if k in seen:
                seen[k]["also"] = seen[k].get("also", 0) + 1
                continue
            if kept >= int(n["max_per_topic"]):
                break
            it["title"] = strip_long_dashes(it["title"])
            seen[k] = it
            items.append(it)
            kept += 1
    items.sort(key=lambda x: x["published_at"], reverse=True)
    for i, it in enumerate(items, 1):
        it["id"] = "n%d" % i
    write_json(runs_dir() / run_id / "news.json",
               {"collected_at": iso(now), "hours": int(n["hours"]), "topics": topics, "items": items, "problems": problems})
    for it in items:
        print("%-4s %-9s %s (%s)%s" % (it["id"], fmt_age(hours_between(parse_time(it["published_at"]), now)),
                                       it["title"], it["source"],
                                       ", %s points" % it["points"] if it.get("points") else ""))
    print("\n%d stories from the last %d hours on: %s" % (len(items), int(n["hours"]), ", ".join(topics)))
    for p in problems:
        print("PROBLEM: " + p)
    return 0 if items or not problems else 4


if __name__ == "__main__":
    run_main(main)
