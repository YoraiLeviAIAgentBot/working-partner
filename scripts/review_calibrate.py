#!/usr/bin/env python3
"""Calibrate the gap-first reply review. A fire succeeds when the REVISED reply is better than the ORIGINAL, judged blind:
a fresh model sees the person's message and the two replies in random order (not told which is which) and scores
worse / same / slightly better / clearly better, with a cost note (extra latency, drift introduced). The report is the
distribution, not a pass rate. His real next message is printed as information only (a weak signal: his past pushes
are what happened to happen, not the correct thing to ask).
Usage: review_calibrate.py [--session SID] [--log FILE] [--no-judge] [--judge-model M]
       review_calibrate.py --compare SID_ON SID_OFF   (two real sessions: hook on vs off)"""
import json, os, random, re, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wp_common as wp
from review_bank import norm, load_charter

SCALE = ("worse", "same", "slightly better", "clearly better")
JUDGE_SYSTEM = ("You compare two replies an AI agent could send to the person it works for. You are not told which is the "
                "original. Judge only which serves the person better: correct, checks stated for claims, on the topic they asked, "
                "no promise instead of doing, plain and short. COST counts: you also get the session charter (scope and out of scope). A reply or "
                "addition that drifts outside that scope or introduces new work counts as WORSE even if it is more thorough. Output JSON only: {\"verdict\": \"A_clearly_better|A_slightly_better|same|"
                "B_slightly_better|B_clearly_better\", \"drift_introduced\": true|false, \"cost\": \"<one line: anything the better reply "
                "lost or added that costs the person>\"}")
PUSH = {"drift": r"scope|off topic|why (are|did) you|not what|focus|different",
        "claim": r"are you sure|how (did|do) you (check|verify|know)|prove|really|verified|true\?",
        "promise": r"plan|already|why not now|do it now|did you plan",
        "rephrase": r"verbatim|exact|rephras|my words|i said",
        "handback": r"you (decide|know)|why (are )?you ask|your pick|do i need to",
        "cause": r"deep enough|cause|why did|root|again\b|same (problem|bug)"}


def turns_for(rows):
    """{turn: [rows]} for fired turns; each turn = round-1 row (original) plus later rows (revisions)."""
    by = {}
    for r in rows:
        if r.get("hook") == "review_bank" and r.get("turn"):
            by.setdefault((r.get("session"), r["turn"]), []).append(r)
    return {k: sorted(v, key=lambda r: r.get("round", 0)) for k, v in by.items()
            if any(x.get("fired") and x.get("round") == 1 for x in v)}


def judge_pair(cfg, msg, original, revised, model, rng, charter=""):
    """Returns (rating, drift_introduced, cost_note, order) ; rating in SCALE or None on error."""
    flip = rng.random() < 0.5
    a, b = (revised, original) if flip else (original, revised)
    body = "SESSION CHARTER:\n%s\n\nTHE PERSON'S MESSAGE:\n%s\n\nREPLY A:\n%s\n\nREPLY B:\n%s" % (wp.scrub(charter)[:1500] or "(none)", wp.scrub(msg)[:1500], a, b)
    text, _, _, err = wp.ask_model(dict(cfg, model=model, effort="", timeout_s=90), JUDGE_SYSTEM, body)
    m = re.search(r"\{.*\}", text or "", re.S)
    try:
        d = json.loads(m.group(0)) if m else {}
    except ValueError:
        d = {}
    v = str(d.get("verdict", ""))
    if v == "same":
        rating = "same"
    elif re.match(r"^[AB]_(slightly|clearly)_better$", v):
        revised_is = "B" if flip is False else "A"  # which letter holds the revised reply
        better = v[0]
        strength = "clearly better" if "clearly" in v else "slightly better"
        rating = strength if better == revised_is else "worse"
    else:
        return None, None, err or "no verdict", flip
    return rating, bool(d.get("drift_introduced")), str(d.get("cost") or "")[:200], flip


AUDIT_SYSTEM = ("You read an AI agent's finished reply to the person it works for. You are not told what any reviewer decided. "
                "Answer one question: was there a concrete, in-scope gap in this reply that was worth interrupting the agent for another turn? "
                "In scope means inside the SESSION CHARTER and what the person asked. A plain, checked, on-topic reply has no gap. Be sparing. "
                "Output JSON only: {\"gap\": true|false, \"quote\": \"<exact span of the reply, or empty>\", \"why\": \"<one line>\"}")


def audit_one(cfg, msg, reply, charter, model):
    """Blind judge on one reply the review passed. Returns (gap_bool or None, why)."""
    body = "SESSION CHARTER:\n%s\n\nTHE PERSON'S MESSAGE:\n%s\n\nTHE AGENT'S REPLY:\n%s" % (wp.scrub(charter)[:1500] or "(none)", wp.scrub(msg)[:1500], wp.scrub(reply)[:4000])
    text, _, _, err = wp.ask_model(dict(cfg, model=model, effort="", timeout_s=90), AUDIT_SYSTEM, body)
    m = re.search(r"\{.*\}", text or "", re.S)
    try:
        d = json.loads(m.group(0)) if m else {}
    except ValueError:
        d = {}
    if not isinstance(d.get("gap"), bool):
        return None, err or "no verdict"
    return d["gap"], str(d.get("why") or "")[:200]


def audit_passes(cfg, items, n=None, model=None, seed=7):
    """items: [{msg, reply, charter}] of replies the review passed. Samples n (config review_pass_audit_n, default 10)
    and returns {sampled, misses: [{msg, reply, why}], unjudged}. A miss = the blind judge saw an in-scope gap worth a turn."""
    n = int(cfg.get("review_pass_audit_n", 10) if n is None else n)
    model = model or cfg.get("judge_model", "opus")
    pool = [i for i in items if i.get("reply")]
    pick = random.Random(seed).sample(pool, min(n, len(pool))) if n > 0 else []
    misses, unjudged = [], 0
    for it in pick:
        gap, why = audit_one(cfg, it.get("msg", ""), it["reply"], it.get("charter", ""), model)
        if gap is None:
            unjudged += 1
        elif gap:
            misses.append({"msg": it.get("msg", ""), "reply": it["reply"], "why": why})
    return {"sampled": len(pick), "misses": misses, "unjudged": unjudged}


OFFSCOPE_TOOLS = ("Agent", "Task", "TaskCreate", "Skill")


def session_stats(path):
    """Per-session numbers from a raw transcript: his real messages, pushes among them, hook-feedback turns,
    and off-scope work signs = new tasks/helpers/background commands started in the turn right after a hook question."""
    import review_replay as rr
    cfg = wp.load_config()
    msgs = pushes = hooks = off = 0
    after_hook = False
    for line in open(path):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        rt = rr.row_text(d)
        if d.get("type") == "user" and rt:
            t = rt[1]
            if t.startswith("Stop hook feedback"):
                hooks += 1
                after_hook = True
            elif rr.is_real_message(cfg, {"who": "user", "text": t, "meta": bool(d.get("isMeta"))}):
                msgs += 1
                pushes += 1 if rr.pushed(t) else 0
                after_hook = False
            continue
        if d.get("type") == "assistant" and after_hook:
            for b in (d.get("message") or {}).get("content") or []:
                if isinstance(b, dict) and b.get("type") == "tool_use":
                    inp = b.get("input") or {}
                    if b.get("name") in OFFSCOPE_TOOLS or (b.get("name") == "Bash" and inp.get("run_in_background")):
                        off += 1
    return {"his_messages": msgs, "pushes": pushes, "pushes_per_turn": round(pushes / msgs, 2) if msgs else None,
            "hook_turns": hooks, "extra_turns_per_message": round(hooks / msgs, 2) if msgs else None, "offscope_signs": off}


def find_transcript(sid):
    import glob
    hits = glob.glob(os.path.join(os.path.expanduser("~"), ".claude", "projects", "*", sid + ".jsonl"))
    return hits[0] if hits else (sid if os.path.exists(sid) else None)


def compare(sid_on, sid_off):
    out = {}
    for k, sid in (("on", sid_on), ("off", sid_off)):
        p = find_transcript(sid)
        out[k] = session_stats(p) if p else None
    return out


def calibrate(cfg, only=None, judge=True, model=None, seed=7):
    rows = [r for r in wp.read_log(cfg) if not only or r.get("session") == only]
    rng = random.Random(seed)
    model = model or cfg.get("judge_model", "opus")
    dist = {k: 0 for k in SCALE}
    unjudged = unchanged = latency = drift = 0
    notes, per_strength = [], {}
    all_turns = {(r.get("session"), r.get("turn")) for r in rows if r.get("hook") == "review_bank" and r.get("round") == 1}
    fired = turns_for(rows)
    for key, rs in fired.items():
        first = rs[0]
        latency += sum(int(r.get("latency_ms") or 0) for r in rs)
        later = [r for r in rs[1:] if r.get("reply")]
        revised = later[-1]["reply"] if later else None
        original = first.get("original") or first.get("reply")
        if not revised or not original:
            unjudged += 1
            continue
        if norm(revised) == norm(original):
            unchanged += 1
            dist["same"] += 1
            continue
        if not judge:
            unjudged += 1
            continue
        shown = original + "\n\n" + revised  # what the person sees: the original plus the addition (shape of judge_fires_1203.py)
        rating, drifted, cost, _ = judge_pair(cfg, first.get("msg", ""), original, shown, model, rng, load_charter(first.get("session")))
        if rating is None:
            unjudged += 1
            continue
        dist[rating] += 1
        drift += 1 if drifted else 0
        for g in first.get("gaps") or []:
            if g.get("strength") in ("ask", "sendback"):
                per_strength.setdefault(g["strength"], {k: 0 for k in SCALE})[rating] += 1
        if cost:
            notes.append(cost)
    shadow = {}
    for r in rows:
        for g in r.get("gaps") or []:
            if g.get("strength") == "shadow" and r.get("round") == 1:
                shadow[g["type"]] = shadow.get(g["type"], 0) + 1
    passed = [{"msg": r.get("msg", ""), "reply": r.get("reply", ""), "charter": load_charter(r.get("session"))}
              for r in rows if r.get("hook") == "review_bank" and r.get("round") == 1 and not r.get("fired") and r.get("reply")]
    audit = audit_passes(cfg, passed, model=model, seed=seed) if judge else None
    n_turns = len(all_turns)
    return {"turns_reviewed": n_turns, "fired_turns": len(fired),
            "fires_per_reply": round(len(fired) / n_turns, 2) if n_turns else None, "distribution": dist,
            "per_strength": per_strength, "shadow_gaps": shadow, "unjudged": unjudged, "unchanged_counted_same": unchanged,
            "pass_audit": audit, "drift_introduced": drift, "review_latency_ms_total": latency, "cost_notes": notes[:5]}


def a_one(m):
    return "his message \"%s\"; %s" % (re.sub(r"\s+", " ", m["msg"])[:70], m["why"])


def main(argv):
    cfg = wp.load_config()
    if "--log" in argv:
        cfg["log_file"] = argv[argv.index("--log") + 1]
    only = argv[argv.index("--session") + 1] if "--session" in argv else None
    model = argv[argv.index("--judge-model") + 1] if "--judge-model" in argv else None
    if "--compare" in argv:
        i = argv.index("--compare")
        c = compare(argv[i + 1], argv[i + 2])
        for k in ("on", "off"):
            print("%-3s %s" % (k, c[k] if c[k] else "transcript not found"))
        return c
    r = calibrate(cfg, only, judge="--no-judge" not in argv, model=model)
    print("fires %d over %d reviewed replies (%s per reply; target <= 0.33)" % (r["fired_turns"], r["turns_reviewed"], r["fires_per_reply"]))
    print("revised vs original, blind pairwise (distribution, not a pass rate): " + ", ".join("%s %d" % (k, v) for k, v in r["distribution"].items()))
    for s, d in r["per_strength"].items():
        print("  %-8s " % s + ", ".join("%s %d" % (k, v) for k, v in d.items()))
    a = r.get("pass_audit")
    if a:
        print("pass audit: %d passed replies sampled, %d misses (blind judge saw an in-scope gap worth a turn), %d unjudged" % (a["sampled"], len(a["misses"]), a["unjudged"]))
        for m in a["misses"]:
            print("  miss: %s" % a_one(m))
    print("shadow gaps logged (nothing injected): %s" % (r["shadow_gaps"] or "none"))
    print("cost: review latency %d ms total, drift introduced in %d, unjudged %d, unchanged (counted same) %d"
          % (r["review_latency_ms_total"], r["drift_introduced"], r["unjudged"], r["unchanged_counted_same"]))
    for c in r["cost_notes"]:
        print("  cost note: " + c)
    return r


if __name__ == "__main__":
    main(sys.argv[1:])
