#!/usr/bin/env python3
"""Print everything the newspaper has saved, in one read, so Claude can answer questions from it.

Used for "What are the top 10 posts that I should film today, and why?" and any other question
about the niche. It reads only this skill's own files and calls nothing.

What it prints, newest and strongest first:
  - the industry news in the latest paper, and how many tracked creators already covered each story
  - topics the latest papers found crowded
  - every reel posted in the last --days days: numbers, how it did against its creator's usual,
    its first spoken words and its link
  - ideas already suggested, so the same one is not suggested twice

Usage:
  python3 scripts/ask.py                 the last 14 days
  python3 scripts/ask.py --days 30       further back
  python3 scripts/ask.py --reel KEY      one reel in full: transcript, caption, contact sheet
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (UserError, data_dir, fmt_age, fmt_int, home, hours_between, load_config,  # noqa: E402
                    local_date, now_utc, parse_time, read_json, run_main, runs_dir)
from render import watch_info  # noqa: E402


def editorials(hist: Dict[str, Any], count: int) -> List[Dict[str, Any]]:
    out = []
    for ed in reversed(hist.get("editions", [])[-count:]):
        for rid in reversed(ed.get("runs") or []):
            e = read_json(runs_dir() / rid / "editorial.json", None)
            if e:
                feed = read_json(runs_dir() / rid / "news.json", {}) or {}
                out.append({"edition": ed["id"], "e": e, "feed": {n["id"]: n for n in feed.get("items", [])}})
                break
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--days", type=float, default=14)
    ap.add_argument("--reel")
    args = ap.parse_args()
    cfg = load_config()
    reels = read_json(data_dir() / "reels.json", {})
    if not reels:
        raise UserError("Nothing saved yet. Make the first newspaper, then ask again.")
    labels = read_json(data_dir() / "labels.json", {})
    latest: Dict[str, Dict[str, Any]] = {}
    for rd in sorted(read_json(data_dir() / "readings.json", []), key=lambda x: x.get("read_at") or ""):
        latest[rd["key"]] = rd

    if args.reel:
        if args.reel not in reels:
            raise UserError("No saved reel has the key %r." % args.reel)
        r, w = reels[args.reel], watch_info(reels[args.reel])
        print("%s  @%s  %s\nCaption: %s\n\nTranscript:\n%s" % (args.reel, r["creator"], r["url"], r.get("caption") or "(none)",
                                                              w.get("_transcript_text") or "(not transcribed)"))
        if w.get("contact_sheet"):
            print("\nLOOK AT: %s" % (home() / w["contact_sheet"]))
        return 0

    now = now_utc()
    print("NICHE: %s. WANTS TO LEARN: %s. TODAY: %s." % (cfg.get("niche") or "?", cfg.get("what_to_learn") or "?", local_date()))
    eds = editorials(read_json(data_dir() / "history.json", {}), 3)

    print("\n## Industry news in the latest paper")
    news = (eds[0]["e"].get("industry_news") or []) if eds else []
    for s in news:
        src = eds[0]["feed"].get(s.get("news_id")) or {}  # a story picked from the feed keeps its link there, not in the editorial
        ks = [k for k in s.get("covered_by") or [] if k in reels]
        who = sorted({reels[k]["creator"] for k in ks})
        print("- %s | %s | %s | covered by %d tracked creator%s%s" % (
            s.get("headline"), src.get("source") or s.get("source_name"), src.get("url") or s.get("source_url"), len(who), "" if len(who) == 1 else "s",
            (": @" + ", @".join(who)) if who else " (open lane)"))
    if not news:
        print("- none saved. Run scripts/news.py and search the web before answering a question about today.")

    print("\n## Topics in the last papers (3 or more creators = crowded)")
    any_theme = False
    for x in eds:
        for t in x["e"].get("themes") or []:
            who = sorted({reels[k]["creator"] for k in t.get("reel_keys") or [] if k in reels})
            any_theme = True
            print("- [%s] %s: %d creators%s. %s" % (x["edition"], t.get("name"), len(who),
                                                    " CROWDED" if len(who) >= int(cfg["crowded_creators"]) else "", t.get("summary")))
    if not any_theme:
        print("- none yet")

    rows = []
    for k, r in reels.items():
        posted = parse_time(r.get("posted_at"))
        if not posted or hours_between(posted, now) > args.days * 24:
            continue
        rows.append((labels.get(k, {}).get("ratio") or 0, (latest.get(k) or {}).get("views") or 0, k, r))
    rows.sort(key=lambda x: (-x[0], -x[1]))
    print("\n## Reels posted in the last %g days (%d), strongest against their creator's usual first" % (args.days, len(rows)))
    for ratio, views, k, r in rows:
        lab, lt, w = labels.get(k), latest.get(k) or {}, watch_info(r)
        did = "%s, %.2fx usual" % (lab["label"], ratio) if ratio else (lab["label"] if lab else "too young to judge")
        first = " ".join((w.get("_transcript_text") or "").split()[:28])
        print("- %s @%s | %s views at %s | %s | %s" % (k, r["creator"], fmt_int(lt.get("views")), fmt_age(lt.get("age_hours")), did, r["url"]))
        print("    first words: %s" % (first or "(not transcribed) caption: " + (r.get("caption") or "")[:140].replace("\n", " ")))

    ideas = sorted((home() / "ideas").glob("*.md"))[-5:] if (home() / "ideas").exists() else []
    print("\n## Ideas already suggested (do not repeat one unless something new happened)")
    for p in ideas:
        heads = [ln.lstrip("# ").strip() for ln in p.read_text(encoding="utf-8").splitlines() if ln.startswith("## ")]
        print("- %s: %s" % (p.name, "; ".join(heads)))
    if not ideas:
        print("- none yet")
    print("\nSave the answer to: %s" % (home() / "ideas" / (local_date() + ".md")))
    return 0


if __name__ == "__main__":
    run_main(main)
