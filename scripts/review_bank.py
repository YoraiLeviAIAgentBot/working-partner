#!/usr/bin/env python3
"""Stop hook: before a reply reaches the person, predict which of THEIR OWN questions they would push with on it.
Multi-step (0.14.0): the reply may go back for up to review_rounds rounds per turn. Each round the picker reads the
REVISED reply, the last context_turns turns, and the questions already asked this turn, and gives 0..review_max_picks
questions (bank ones and/or its own in his form). Zero questions ends the review: most turns need none.
The output is the questions only. Model and effort: picker_model / picker_effort, overridable per session.
Any error: exit 0, reply unchanged."""
import json, os, re, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wp_common as wp
import method_input as mi

ASK = ("This is the agent's FINISHED REPLY to the person, not their message. Predict which questions (0 to %d) the person "
       "would send next as a push because the reply falls short (unverified claim, waiting or promising instead of doing, "
       "options handed back, too long or jargon, shallow). Pick nothing if the reply already does what they asked: most routine "
       "turns need nothing. Questions already asked this turn were answered by the revised reply if the reply now fixes them; "
       "do not repeat them. You may combine bank questions, and you may write new ones in the person's form.")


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
        return None  # a block that was not ours (work loop): do not review it
    if not active:
        rt = {"round": 0, "asked": [], "pending": False}
    rt["pending"] = False  # set again only if this round blocks
    rounds = int(cfg.get("review_rounds", 3))
    if rt["round"] >= rounds or st.get("review_bank_blocks", 0) >= int(cfg.get("review_bank_max", 20)):
        st["review_turn"] = rt
        wp.save_state(cfg, sid, st)
        return None
    if not active:
        raw = wp.last_user_raw(inp.get("transcript_path"))
        if not raw or raw.lstrip().startswith("<") or wp.is_system_prompt(cfg, raw):
            return None  # the turn answered a tick, a helper report or a hook message, not him
    msg, reply, ctx = split_turns(cfg, inp.get("transcript_path"))
    if not reply or not msg or len(reply) < int(cfg.get("review_bank_min_chars", 120)):
        st["review_turn"] = rt
        wp.save_state(cfg, sid, st)
        return None
    bank, princ = wp.load_bank(cfg)
    ids = {b[0]: b for b in bank}
    n = max(0, int(cfg.get("review_max_picks", 3)))
    ctx = ctx[-int(cfg.get("context_turns", 6)):]
    body = ("Principles:\n" + "\n".join(princ) + "\n\nBank:\n" + "\n".join(" | ".join(b) for b in bank)
            + "\n\n" + ASK % n + "\n\nRECENT CONVERSATION:\n" + wp.format_turns(ctx)
            + "\n\nHIS MESSAGE:\n" + wp.scrub(msg)[:2000]
            + "\n\nQUESTIONS ALREADY ASKED THIS TURN (round %d of %d):\n" % (rt["round"] + 1, rounds)
            + ("\n".join(rt["asked"]) or "none") + "\n\nTHE AGENT'S REPLY (the revised one if questions were asked):\n"
            + wp.scrub(reply)[:4000])
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "review_primer.md")) as f:
        system = f.read()
    pcfg = dict(cfg, model=cfg.get("picker_model", "sonnet"), effort=cfg.get("picker_effort") or "",
                timeout_s=cfg.get("picker_timeout_s", 40))
    text, cost, ms, err = wp.ask_model(pcfg, system, body)
    data = mi.pick_json(text)
    qs, picks = [], [p for p in (data.get("picks") or []) if isinstance(p, str) and p in ids]
    for p in picks:
        qs.append(ids[p][1])
    new = data.get("new") or []
    new = [new] if isinstance(new, str) else new
    context = msg + " " + reply + " " + " ".join(t for _, t in ctx)  # reply words are topic words too
    for q in new:
        if isinstance(q, str) and q.strip() and mi.new_ok(pcfg, q.strip(), context, bank, msg):
            qs.append(q.strip())
    seen, out = set(rt["asked"]), []
    for q in qs:
        if q not in seen:
            seen.add(q)
            out.append(q)
    out = out[:n]
    rt["round"] += 1
    wp.log(cfg, {"hook": "review_bank", "session": sid, "round": rt["round"], "picks": picks, "questions": out,
                 "model": pcfg["model"], "effort": pcfg["effort"] or None, "context_turns": len(ctx),
                 "latency_ms": ms, "cost_usd": cost, "error": err, "blocked": bool(out)})
    if out:
        rt["asked"] += out
        rt["pending"] = True
        st["review_bank_blocks"] = st.get("review_bank_blocks", 0) + 1
    st["review_turn"] = rt
    wp.save_state(cfg, sid, st)
    if not out:
        return None
    return {"decision": "block", "reason": "\n".join(out)}  # his questions only, no instructions (his 12-03 20:5x ask)


if __name__ == "__main__":
    wp.run_safely(main)
