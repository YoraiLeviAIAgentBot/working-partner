#!/usr/bin/env python3
"""Replay a whole real session through the gap-first reply review (0.15.1), so the design gets data now.
For each real message of the person and the agent's FIRST reply to it: build the transcript prefix, run review_bank.main()
exactly as the live hook (review_level send-back, fire budget in sequence order, charter only for messages after it was
written), simulate the revision for each fire (one fresh model call), then judge blind with review_calibrate.judge_pair.
Round 2 of the live hook is not simulated. Notes (strength note) are counted, not revised.
Usage: review_replay.py TRANSCRIPT [--charter FILE] [--since ISO] [--max-calls N] [--out JSON] [--dry]
       review_replay.py --report JSON [--md FILE]   (build the markdown report from a saved run)"""
import json, os, random, re, sys, tempfile
from datetime import datetime
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wp_common as wp

PUSH_EXTRA = r"\bfalse\b|you did not|not what i|don'?t like|dont like|stopping you|are you sure|deep enough|again\b"
RANK = {"worse": 0, "same": 1, "slightly better": 2, "clearly better": 3}
REVISE_SYSTEM = ("You are the AI agent that just sent the reply below to the person you work for. A reviewer sends you the "
                 "person's own questions about your reply. Write only what you would ADD to your reply: answer the question(s) "
                 "briefly and plainly, with facts from the reply and conversation only (do not invent checks you did not do). "
                 "If after thinking the reply is fine as it is, write one line: \"Considered: <the gap>, <why no change>\". "
                 "Stay inside the session charter; do not start new work. Output the addition only.")


def ts_epoch(s):
    try:
        return datetime.fromisoformat((s or "").replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def row_text(row):
    """(who, text) for a user/assistant row with text; None for tool results and rows without text."""
    if row.get("type") not in ("user", "assistant"):
        return None
    c = (row.get("message") or {}).get("content")
    if isinstance(c, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
        return None
    t = wp._text(c).strip()
    return (row["type"], t) if t else None


def load_rows(path):
    """Simplified rows [{who, text, ts, meta}] in order: text-bearing user and assistant rows only."""
    out = []
    with open(path) as f:
        for line in f:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            rt = row_text(d)
            if rt:
                out.append({"who": rt[0], "text": rt[1], "ts": ts_epoch(d.get("timestamp")), "meta": bool(d.get("isMeta"))})
    return out


def is_real_message(cfg, r):
    """The person's own message: not a tick, helper report, hook feedback, command row, interrupt marker or meta row."""
    t = r["text"]
    if r["who"] != "user" or r["meta"] or t.startswith("<") or t.startswith("[Request interrupted"):
        return False
    return not wp.is_system_prompt(cfg, t) and not t.startswith("Stop hook feedback")


def first_replies(cfg, rows, since=0.0):
    """[(msg_idx, reply_text, end_idx)] for every real message at/after `since`, with the agent's first reply: all
    assistant text up to the next user-role row of any kind."""
    out = []
    for i, r in enumerate(rows):
        if r["ts"] < since or not is_real_message(cfg, r):
            continue
        j, parts = i + 1, []
        while j < len(rows) and rows[j]["who"] == "assistant":
            parts.append(rows[j]["text"])
            j += 1
        out.append((i, "\n".join(parts), j))
    return out


def prefix_jsonl(rows, end):
    """Transcript lines (the shape the hook reads) for rows[:end]."""
    out = []
    for r in rows[:end]:
        c = r["text"] if r["who"] == "user" else [{"type": "text", "text": r["text"]}]
        d = {"type": r["who"], "message": {"content": c}}
        if r["meta"]:
            d["isMeta"] = True
        out.append(json.dumps(d))
    return "\n".join(out) + "\n"


def pushed(text):
    import review_calibrate as rc
    return any(re.search(p, text or "", re.I) for p in list(rc.PUSH.values()) + [PUSH_EXTRA])


class Budget(Exception):
    pass


def run(argv):
    opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv else d
    path = argv[0]
    charter_file = opt("--charter")
    max_calls = int(opt("--max-calls", 150))
    charter = open(charter_file).read()[:2500].strip() if charter_file else ""
    since = ts_epoch(opt("--since")) if opt("--since") else 0.0
    after = os.path.getmtime(charter_file) if charter_file else 0.0
    tmp = tempfile.mkdtemp(prefix="wp-replay-")
    proj = os.path.join(tmp, "proj", ".claude")
    os.makedirs(proj)
    with open(os.path.join(proj, "working-partner.json"), "w") as f:
        json.dump({"hooks": {"review_bank": True}, "review_level": "sendback", "log_file": os.path.join(tmp, "log.jsonl")}, f)
    os.environ["CLAUDE_PROJECT_DIR"] = os.path.join(tmp, "proj")
    os.environ["CLAUDE_PLUGIN_DATA"] = tmp
    for k in ("WP_PICKER_MODEL", "WP_PICKER_EFFORT"):
        os.environ.pop(k, None)
    import review_bank as rb
    import review_calibrate as rc
    cfg = wp.load_config()
    rows = load_rows(path)
    items = first_replies(cfg, rows, since)
    if "--dry" in argv:
        print("messages: %d, with a reply of >= 120 chars: %d" % (len(items), sum(1 for _, r, _ in items if len(r) >= 120)))
        return 0
    calls, real_ask = [0], wp.ask_model

    def counted(c, s, p):
        if calls[0] >= max_calls:
            raise Budget()
        calls[0] += 1
        return real_ask(c, s, p)

    wp.ask_model = counted
    cur = {"charter": ""}
    rb.load_charter = lambda sid: cur["charter"]
    tr = os.path.join(tmp, "t.jsonl")
    rng = random.Random(7)
    res, stopped = [], False
    real_idx = [i for i, r in enumerate(rows) if is_real_message(cfg, r)]
    for (i, reply, end) in items:
        nxt = next((k for k in real_idx if k > i), None)
        rec = {"msg": rows[i]["text"], "reply": reply, "next": rows[nxt]["text"] if nxt is not None else "",
               "charter": rows[i]["ts"] > after and bool(charter), "gaps": [], "fired": False, "reviewed": False}
        try:
            cur["charter"] = charter if rec["charter"] else ""
            with open(tr, "w") as f:
                f.write(prefix_jsonl(rows, end))
            before = len(wp.read_log(cfg))
            out = rb.main({"session_id": "replay", "transcript_path": tr, "stop_hook_active": False})
            log = wp.read_log(cfg)
            if len(log) > before:
                rec.update(reviewed=True, gaps=log[-1].get("gaps") or [], error=log[-1].get("error"))
            if out:
                rec["fired"] = True
                body = ("SESSION CHARTER:\n%s\n\nTHE PERSON'S MESSAGE:\n%s\n\nYOUR REPLY:\n%s\n\nTHE REVIEWER'S QUESTION(S) FOR YOU:\n%s"
                        % (wp.scrub(charter) if rec["charter"] else "(none)", wp.scrub(rows[i]["text"])[:2000], wp.scrub(reply)[:4000], out["reason"]))
                add, _, _, err = wp.ask_model(dict(cfg, model="sonnet", effort="", timeout_s=90), REVISE_SYSTEM, body)
                rec["revision"], rec["questions"] = add, out["reason"]
                if add:
                    rec["considered"] = bool(re.match(r"\s*[*_>#-]*\s*considered\s*:", add, re.I))
                    rating, drift, cost, _ = rc.judge_pair(cfg, rows[i]["text"], reply, reply + "\n\n" + add,
                                                           cfg.get("judge_model", "opus"), rng, charter if rec["charter"] else "")
                    rec.update(rating=rating, drift=drift, cost=cost)
        except Budget:
            stopped = True
            res.append(rec)
            break
        res.append(rec)
    wp.ask_model = real_ask
    data = {"results": res, "calls": calls[0], "stopped_on_budget": stopped, "log": os.path.join(tmp, "log.jsonl")}
    out_path = opt("--out", os.path.join(tmp, "replay.json"))
    with open(out_path, "w") as f:
        json.dump(data, f, ensure_ascii=False)
    print(json.dumps({"calls": calls[0], "stopped_on_budget": stopped, "out": out_path}))
    return 0


def one(t, n=110):
    return re.sub(r"\s+", " ", t or "").strip()[:n]


def summarize(data):
    res = data["results"]
    rev = [r for r in res if r.get("reviewed")]
    fired = [r for r in rev if r["fired"]]
    judged = [r for r in fired if r.get("rating")]
    dist = {k: sum(1 for r in judged if r["rating"] == k) for k in RANK}
    by_gap, by_all = {}, {}
    for r in rev:
        for g in r["gaps"]:
            by_all[(g["type"], g["strength"])] = by_all.get((g["type"], g["strength"]), 0) + 1
            if r["fired"] and g["strength"] in ("ask", "sendback"):
                by_gap[(g["type"], g["strength"])] = by_gap.get((g["type"], g["strength"]), 0) + 1
    ranked = sorted(judged, key=lambda r: (RANK[r["rating"]], not r.get("drift")))
    return {"messages": len(res), "reviewed": len(rev), "fired": len(fired), "judged": len(judged), "dist": dist, "by_gap": by_gap,
            "by_all": by_all, "worst": ranked[:3], "best": ranked[::-1][:3], "calls": data["calls"],
            "considered": sum(1 for r in judged if r.get("considered")), "drift": sum(1 for r in judged if r.get("drift")),
            "missed": [r for r in rev if not r["fired"] and pushed(r["next"])], "notes": sum(v for (t, s), v in by_all.items() if s == "note")}


def fire_line(r):
    g = (r["gaps"] or [{}])[0]
    return "%s (%s): his message \"%s\"; quote \"%s\"; asked \"%s\"; judge: %s%s. %s" % (
        g.get("type"), g.get("strength"), one(r["msg"], 70), one(g.get("quote"), 70), one(r.get("questions"), 90), r["rating"],
        ", drift" if r.get("drift") else "", one(r.get("cost"), 120))


def report_md(data):
    s = summarize(data)
    rate = s["fired"] / s["reviewed"] if s["reviewed"] else 0
    better = s["dist"]["slightly better"] + s["dist"]["clearly better"]
    L = ["# Reply review replay (working-partner 0.15.1)", "",
         "Simulated, not live: the revision is written by a model standing in for the agent. Level send-back, budget active in sequence order, "
         "charter applied only to messages after it was written. Judge: blind pairwise, charter given, drift counts as worse.", "",
         "## Numbers", "- Real messages found: %d; reviewed (reply long enough, not a skip): %d" % (s["messages"], s["reviewed"]),
         "- Fires (ask or send-back): %d, %.2f per reply (target <= 0.33). Notes (not revised): %d" % (s["fired"], rate, s["notes"]),
         "- Model calls used: %d%s" % (s["calls"], " (stopped on the call cap)" if data.get("stopped_on_budget") else ""),
         "- Judged: %d. Distribution: %s" % (s["judged"], ", ".join("%s %d" % (k, v) for k, v in s["dist"].items())),
         "- Better (slightly or clearly): %d of %d. Revisions that were only a Considered line: %d. Drift introduced: %d" % (better, s["judged"], s["considered"], s["drift"]), "",
         "## Fires by gap and strength"] + ["- %s, %s: %d" % (t, st, v) for (t, st), v in sorted(s["by_gap"].items())]
    L += ["", "## All gaps logged (including notes)"] + ["- %s, %s: %d" % (t, st, v) for (t, st), v in sorted(s["by_all"].items())]
    L += ["", "## Three best fires"] + ["- " + fire_line(r) for r in s["best"]]
    L += ["", "## Three worst fires"] + ["- " + fire_line(r) for r in s["worst"]]
    L += ["", "## Review passed, but his next real message pushed (information only; a weak signal, not the target)"]
    L += ["- his message \"%s\" -> his next \"%s\"" % (one(r["msg"], 60), one(r["next"], 90)) for r in s["missed"]] or ["- none"]
    return "\n".join(L) + "\n"


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    if argv[0] == "--report":
        data = json.load(open(argv[1]))
        md = report_md(data)
        if "--md" in argv:
            open(argv[argv.index("--md") + 1], "w").write(md)
        print(md)
        return 0
    return run(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
