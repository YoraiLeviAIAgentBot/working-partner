#!/usr/bin/env python3
"""Stop hook: his-question reflection on the agent's finished reply (0.18.0).
0. DECISION (0.18.0): the model reads the reply as him: "what will he think, and would he push? If yes, which of his questions
   would he send?" It judges against his standing rules (primer). Output: pass (push false), or 1-3 of his questions.
1. Each question carries a one-line reason (logged, never shown), a confidence 1-5, a strength (note|ask|sendback) and a label
   (drift, claim, promise, rephrase, handback, cause, other) that is only a log label. A quote is optional evidence; code
   drops it if it is not really in the reply. Would push = ask by default.
2. Strength is graded, not binary: NOTE = no block, the question is delivered with the person's next prompt (review_note.py);
   ASK = one block whose reason is only the question; the agent may answer instead with a line "Considered: <gap>, <why no change>";
   SEND-BACK (only drift and claims that matter) = may repeat in a second round only if the quoted span is unchanged.
   Confidence thresholds (review_min_confidence) cap the strength; over the fire budget the strengths step down, never off.
3. Output is the person's questions only: a bank question, or the model's own when it fits the gap better (linted to his form).
Any error: exit 0, reply unchanged."""
import json, os, re, sys, time
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wp_common as wp
import method_input as mi

GAP_TYPES = ("drift", "claim", "promise", "rephrase", "handback", "cause")
STRENGTHS = ("shadow", "note", "ask", "sendback")  # shadow = log only, inject nothing
LABELS = GAP_TYPES + ("other",)  # log labels only (0.18.0); the decision is "would he push"
SENDBACK_TYPES = ("drift", "claim")  # the only types that may send a reply back
ALTS = {"claim": ["q28", "q04", "q30", "q16", "q25", "q24", "q18"], "promise": ["q22", "q13"], "handback": ["q06", "q02"],
        "cause": ["q10", "q23", "q24"], "rephrase": ["q27", "q21"], "drift": ["q01", "q03", "q09"]}  # questions that can stand in for the default of a gap type
MAX_SHARE = 0.4  # no single question for more than this share of the fires in a run
DEFAULT_Q = {"other": "q01", "drift": "q01", "claim": "q28", "promise": "q22", "rephrase": "q27", "handback": "q06", "cause": "q10"}
MIN_CONF = {"shadow": 2, "note": 2, "ask": 4, "sendback": 5}
CONSIDERED_KEYS = {"drift": ("drift", "scope", "charter"), "claim": ("claim", "check", "verif"),
                   "promise": ("promise", "promis"), "rephrase": ("rephras", "verbatim", "his words", "their words"),
                   "handback": ("handback", "hand back", "handed back", "decide", "decision"),
                   "cause": ("cause", "root", "deep")}
ASK = ("Read the agent's FINISHED REPLY below as the person would. Decide: what will he think, and would he push? If yes, give 1 to %d "
       "of his questions (a bank id, or your own in his form), each with a one-line reason, a confidence 1 to 5 and a strength "
       "(note, ask or sendback). Label each with the nearest of: %s (a log label only; use other if none fits). "
       "A quote from the reply is optional evidence.")


def norm(t):
    return re.sub(r"\s+", " ", t or "").strip()


def charter_path(sid):
    p = wp.session_file(sid)
    return p[:-len(".json")] + ".charter.md" if p else None


def load_charter(sid):
    p = charter_path(sid)
    try:
        with open(p) as f:
            return f.read()[:2500].strip() if p else ""
    except OSError:
        return ""


def thresholds(cfg):
    t = dict(MIN_CONF)
    t.update({k: int(v) for k, v in (cfg.get("review_min_confidence") or {}).items() if k in t})
    return t


def level_cap(cfg):
    lv = cfg.get("review_level", "shadow")
    return lv if lv in STRENGTHS else "shadow"


def step_down(strength, steps):
    return STRENGTHS[max(0, STRENGTHS.index(strength) - steps)]


def budget_steps(cfg, replies, fires):
    """0 in budget; 1 up to twice the share; 2 beyond. Strengths step down (sendback > ask > note), never off."""
    share = float(cfg.get("review_max_fire_share", 0.34))
    if replies <= 0 or fires / replies <= share:
        return 0
    return 1 if fires / replies <= 2 * share else 2


def grade(cfg, g, steps):
    """The strength actually used, or None when the confidence is below the note threshold."""
    th = thresholds(cfg)
    try:
        conf = int(g.get("confidence", 4))  # no confidence given: the model said he would push, so the ask threshold
    except (TypeError, ValueError):
        conf = 0
    want = g.get("strength") if g.get("strength") in STRENGTHS else "ask"  # would push = ask
    if g["type"] not in SENDBACK_TYPES and want == "sendback":
        want = "ask"
    cap = max((x for x in STRENGTHS if conf >= th[x]), key=STRENGTHS.index, default=None)
    if cap is None:
        return None
    strength = step_down(min(want, cap, level_cap(cfg), key=STRENGTHS.index), steps)
    gm = (cfg.get("review_gap_max") or {}).get(g["type"])  # per-gap ceiling, applied last (after confidence and budget)
    if gm in STRENGTHS:
        strength = min(strength, gm, key=STRENGTHS.index)
    return strength, conf


def diversify(pick, gtype, hist, ids):
    """Swap a bank id that was just used (last 2 fires) or would pass MAX_SHARE of the fires so far for a fitting alternative."""
    hist = hist or []
    def bad(q):
        return q in hist[-2:] or (len(hist) >= 2 and (hist.count(q) + 1) / (len(hist) + 1) > MAX_SHARE)
    if not bad(pick):
        return pick
    alts = [a for a in ALTS.get(gtype, []) if a in ids and not bad(a)]
    return alts[0] if alts else pick


def valid_gaps(cfg, data, reply, bank, allowed, limit, steps, context, msg, hist=None):
    """Keep the questions he would send: a stated reason, a known or own question, a confidence that passes. Label is free."""
    ids = {b[0]: b for b in bank}
    hay = norm(reply)
    out, seen = [], set()
    for g in ([] if data.get("pass") is True else (data.get("questions") or data.get("gaps") or []))[:limit * 2]:
        if not isinstance(g, dict):
            continue
        lab = g.get("label") or g.get("type")
        g = dict(g, type=lab if lab in LABELS else "other")
        if "questions" in data:  # would push = ask: the model's own note/shadow/low confidence does not soften a question it chose to send
            try:
                conf = int(g.get("confidence", 4))
            except (TypeError, ValueError):
                conf = 4
            g.update(strength="sendback" if g.get("strength") == "sendback" else "ask", confidence=max(4, conf))
        q = norm(g.get("quote")) if isinstance(g.get("quote"), str) else ""
        why = str(g.get("why") or "").strip()
        if q and q not in hay:
            q = ""  # a quote is optional evidence; one that is not in the reply is dropped
        gr = grade(cfg, g, steps)
        if not gr:
            continue
        own = g.get("question") if isinstance(g.get("question"), str) else ""
        own = own.strip()
        if own and own.endswith("?") and mi.new_ok(cfg, own, context, bank, msg):
            question, pick = own, None
        else:
            pick = g.get("pick") if g.get("pick") in ids else DEFAULT_Q[g["type"]]
            if pick not in ids:
                continue
            pick = diversify(pick, g["type"], hist, ids)
            question = ids[pick][1]
        if question in seen:
            continue
        seen.add(question)
        out.append({"type": g["type"], "quote": q, "pick": pick, "question": question, "strength": gr[0], "confidence": gr[1],
                    "why": why[:200]})
    return out[:limit]


def considered_closes(reply, gap):
    """A line starting 'Considered:' that names the gap (its type word or a quote word) closes it."""
    for line in (reply or "").splitlines():
        m = re.match(r"^\s*[*_>#-]*\s*considered\s*:(.*)$", line, re.I)
        if m:
            body = m.group(1).lower()
            if any(k in body for k in CONSIDERED_KEYS.get(gap["type"], ())) or len(wp.words(gap["quote"]) & wp.words(body)) >= 2 and gap["quote"]:
                return True
    return False


def split_turns(cfg, path):
    """(his last real message, the agent's reply after the last user-role turn, earlier turns for context).
    A hook-feedback turn counts as a boundary, so the reply is the REVISED one."""
    turns = wp.transcript_turns(path, 0, per_turn=3000)
    last_user = max((i for i, (w, _) in enumerate(turns) if w == "user"), default=-1)
    if last_user < 0:
        return "", "", []
    reply = "\n".join(t for w, t in turns[last_user + 1:] if w == "assistant")
    real = [i for i, (w, t) in enumerate(turns[:last_user + 1]) if w == "user" and not wp.is_system_prompt(cfg, t)]
    if not real:
        return "", reply, []
    ctx = [(w, t) for w, t in turns[:real[-1] + 1] if not (w == "user" and wp.is_system_prompt(cfg, t))]
    ctx = ctx + [(w, t) for w, t in turns[real[-1] + 1:last_user + 1] if w == "assistant"]
    return turns[real[-1]][1], reply, ctx


def reply_and_ask(path):  # kept for callers: (his last real message, reply after it)
    msg, reply, _ = split_turns({}, path)
    return msg, reply


def skip(cfg, sid, why, msg="", reply=""):
    """A reply that gets no review still leaves a row, so a silent hook can be told from a hook that never ran (0.18.0)."""
    wp.log(cfg, {"hook": "review_bank", "session": sid, "round": 0, "fired": False, "skipped": why, "worth": None,
                 "msg": wp.scrub(msg)[:200], "reply": wp.scrub(reply)[:300]})


def main(inp):
    cfg = wp.load_config()
    if not cfg.get("hooks", {}).get("review_bank"):
        return None
    sid = inp.get("session_id")
    wp.apply_session(cfg, sid)
    st = wp.load_state(cfg, sid)
    rt = st.get("review_turn") or {}
    active = bool(inp.get("stop_hook_active"))
    if active and not rt.get("pending"):
        return None  # a block that was not ours (work loop): do not review it (not a reply of his to review: no row)
    if not active:
        rt = {"round": 0, "asked": [], "pending": False, "turn": str(int(time.time() * 1000)), "original": ""}
    rt["pending"] = False  # set again only if this round blocks
    rounds = int(cfg.get("review_rounds", 3))
    # the cap counts turns that fired a question, not every round of one turn (0.18.0: the old count of blocks hit 20 and
    # silenced the review for the rest of the session with no log row)
    if rt["round"] >= rounds or int(st.get("review_fires", 0)) >= int(cfg.get("review_bank_max", 20)):
        st["review_turn"] = rt
        wp.save_state(cfg, sid, st)
        if rt["round"] < rounds:
            skip(cfg, sid, "session_cap")
        return None
    if not active:
        raw = re.sub(r"(?s)^\s*(<(local-command-caveat|command-name|command-message|command-args|local-command-stdout)>.*?</\2>\s*)+", "", wp.last_user_raw(inp.get("transcript_path")))  # his text typed right after a slash command arrives behind its tags
        if not raw or re.match(r"\s*(Autonomy tick|Stop hook feedback)", raw):
            skip(cfg, sid, "not_his_message", raw)
            return None  # self-wake ticks and hook turns only: a reply to a helper report is still read by him, so it is reviewed
    msg, reply, ctx = split_turns(cfg, inp.get("transcript_path"))
    if not reply or not msg or len(reply) < int(cfg.get("review_bank_min_chars", 120)):
        st["review_turn"] = rt
        wp.save_state(cfg, sid, st)
        skip(cfg, sid, "too_short" if msg and reply else "no_pair", msg, reply)
        return None
    bank, princ = wp.load_bank(cfg)
    n = max(0, int(cfg.get("review_max_picks", 3)))
    gaps_now = rt.get("gaps") or []
    if active and gaps_now:  # round 2+: no model call; only a SEND-BACK gap stays, and only if its span is unchanged
        hay = norm(reply)
        left = [g for g in gaps_now if g["strength"] == "sendback" and g["quote"] and g["quote"] in hay and not considered_closes(reply, g)]
        return finish(cfg, sid, st, rt, left, [], cfg, 0, 0, None, msg, reply)
    replies = int(st.get("review_replies", 0))
    fires = int(st.get("review_fires", 0))
    st["review_replies"] = replies + 1
    steps = budget_steps(cfg, replies, fires)
    allowed = LABELS
    charter = load_charter(sid)
    ctx = ctx[-int(cfg.get("context_turns", 6)):]
    body = ("Principles:\n" + "\n".join(princ) + "\n\nBank (how the person has pushed before: style examples and one weak signal, "
            "not the target; the gaps and principles lead):\n" + "\n".join(" | ".join(b) for b in bank)
            + "\n\nSESSION CHARTER (his standing rule: nothing outside it):\n" + (wp.scrub(charter) or "(none)")
            + "\n\nQUESTIONS ALREADY FIRED IN THIS SESSION (do not reuse one unless nothing else fits the claim): "
            + (" | ".join(st.get("review_qhist_text") or []) or "(none)")
            + "\n\n" + ASK % (min(n, 3), ", ".join(allowed)) + "\n\nRECENT CONVERSATION:\n" + wp.format_turns(ctx)
            + "\n\nHIS MESSAGE:\n" + wp.scrub(msg)[:2000] + "\n\nTHE AGENT'S REPLY:\n" + wp.scrub(reply)[:4000])
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "review_primer.md")) as f:
        system = f.read()
    pcfg = dict(cfg, model=cfg.get("picker_model", "sonnet"), effort=cfg.get("picker_effort") or "",
                timeout_s=cfg.get("picker_timeout_s", 40))
    text, cost, ms, err = wp.ask_model(pcfg, system, body)
    context = msg + " " + reply + " " + " ".join(t for _, t in ctx)
    hist = st.get("review_qhist") or []
    parsed = mi.pick_json(text)
    parsed = parsed if isinstance(parsed, dict) else {}
    rt["worth"] = parsed.get("push", parsed.get("worth"))  # "worth" kept for logs and older rows
    rt["thinks"] = wp.scrub(str(parsed.get("thinks") or ""))[:300]
    if rt["worth"] is not True:
        parsed = {"pass": True, "questions": []}  # he would not push: pass
    gaps = valid_gaps(pcfg, parsed, reply, bank, allowed, min(n, 3), steps, context, msg, hist)
    rt["original"] = wp.scrub(reply)[:4000]
    notes = [g["question"] for g in gaps if g["strength"] == "note"]  # shadow gaps are only logged below
    if notes:
        st["review_notes"] = (st.get("review_notes") or []) + [q for q in notes if q not in (st.get("review_notes") or [])]
    rt["gaps"] = [g for g in gaps if g["strength"] in ("ask", "sendback")]
    return finish(cfg, sid, st, rt, rt["gaps"], allowed, pcfg, ms, cost, err, msg, reply, steps, bool(charter), gaps)


def finish(cfg, sid, st, rt, gaps, allowed, pcfg, ms, cost, err, msg, reply, steps=0, charter=False, all_gaps=None):
    out = [g["question"] for g in gaps]
    rt["round"] += 1
    rt["gaps"] = gaps
    wp.log(cfg, {"hook": "review_bank", "session": sid, "turn": rt.get("turn"), "round": rt["round"], "fired": bool(out),
                 "gaps": [{k: g[k] for k in ("type", "quote", "pick", "question", "strength", "confidence", "why")}
                          for g in (all_gaps if all_gaps is not None else gaps)],
                 "questions": out, "budget_steps": steps, "charter": charter, "model": (pcfg or {}).get("model"),
                 "effort": (pcfg or {}).get("effort") or None, "latency_ms": ms, "cost_usd": cost, "error": err,
                 "blocked": bool(out), "worth": rt.get("worth"), "thinks": rt.get("thinks"), "msg": wp.scrub(msg)[:600], "reply": wp.scrub(reply)[:4000],
                 "original": rt.get("original")})
    if out:
        rt["asked"] += out
        rt["pending"] = True
        st["review_bank_blocks"] = st.get("review_bank_blocks", 0) + 1
        if rt["round"] == 1:
            st["review_fires"] = int(st.get("review_fires", 0)) + 1
            st["review_qhist"] = ((st.get("review_qhist") or []) + [g["pick"] or g["question"] for g in gaps])[-50:]
            st["review_qhist_text"] = ((st.get("review_qhist_text") or []) + out)[-6:]
    st["review_turn"] = rt
    wp.save_state(cfg, sid, st)
    if not out:
        return None
    return {"decision": "block", "reason": "\n".join(out)}  # his questions only, no instructions (his 12-03 20:5x ask)


if __name__ == "__main__":
    wp.run_safely(main)
