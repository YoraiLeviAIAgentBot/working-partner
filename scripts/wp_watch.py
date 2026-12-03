#!/usr/bin/env python3
"""See what the reflection hooks decided, newest last. Usage: python3 wp_watch.py [N] [--session SID]
One line per review: time, decision (FIRED / worth=no / pass), gap, question, quoted text."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wp_common as wp
n = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 10
sid = sys.argv[sys.argv.index("--session") + 1] if "--session" in sys.argv else None
rows = [r for r in wp.read_log(wp.load_config()) if r.get("hook") in ("review_bank", "charter", "context_guard", "brief")
        and (not sid or r.get("session") == sid)][-n:]
for r in rows:
    g = (r.get("gaps") or [{}])[0]
    if r.get("hook") != "review_bank":
        print(r.get("ts", "")[11:16], r.get("hook"), r.get("changed") or r.get("picks") or r.get("share") or "")
        continue
    d = "FIRED" if (r.get("fired") or r.get("blocked")) else ("worth=no" if r.get("worth") is False else "pass")
    print(r.get("ts", "")[11:16], "review", d, g.get("type", ""), (g.get("question") or "")[:70], ("| " + g["quote"][:70]) if g.get("quote") else "")
