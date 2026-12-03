#!/usr/bin/env python3
"""Stop hook: a small model reads the agent's final reply in the person's voice.

rehearse_rounds = 0 (default): PASS, or ONE open question; on a question the hook blocks the
  stop once per turn (stop_hook_active skips), at most max_blocks_per_session per session.
rehearse_rounds = N > 0: up to N internal rounds per turn. Each round voices the person's most
  likely push-back on the current draft; the agent addresses it; the person sees only the result.
Any error or timeout: exit 0, no output.
"""
import hashlib, os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wp_common as wp

REVIEW_TASK = ("Speak as the person. If the reply is already deep enough for the phase, stays on the person's goal, "
               "is honest about what is unchecked, and brings at most one decision, give no questions (PASS). "
               "Do not push for style alone, and never question something the person already decided. "
               "Otherwise give ONE open question, in the person's own voice, that the agent should answer itself.")
REHEARSE_TASK = ("Rehearsal: predict the person's most likely push-back on this draft, the way the person would "
                 "type it, phrased as their question. Earlier push-backs this turn: {prev}. Never invent a new topic, "
                 "scenario or case that is not in the conversation. If the person would most likely accept the draft as it is, give no questions (PASS).")


def _last_input(cfg, sid):
    rows = [r for r in wp.read_log(cfg) if r.get("session") == sid and r.get("hook") == "input"]
    return rows[-1] if rows else {}


def last_input_system(cfg, sid):
    return _last_input(cfg, sid).get("skipped") == "system_prompt"


def last_input_injected(cfg, sid):
    return bool(_last_input(cfg, sid).get("injected"))


def main(inp):
    cfg = wp.load_config()
    if not cfg.get("hooks", {}).get("review"):
        return None
    sid = inp.get("session_id")
    rounds = max(0, int(cfg.get("rehearse_rounds", 0) or 0))
    base = {"hook": "review", "session": sid, "prompt_id": inp.get("prompt_id"),
            "mode": "rehearse" if rounds else "review"}
    if not rounds and inp.get("stop_hook_active"):
        wp.log(cfg, dict(base, skipped="stop_hook_active", blocked=False))
        return None
    turns = wp.transcript_turns(inp.get("transcript_path"), 0, per_turn=3000)
    reply = (inp.get("last_assistant_message") or "").strip()
    if not reply and turns and turns[-1][0] == "assistant":
        reply = turns[-1][1]
    users = [t for who, t in turns if who == "user"]
    ask = users[-1] if users else ""
    if wp.is_system_prompt(cfg, wp.last_user_raw(inp.get("transcript_path"))) or last_input_system(cfg, sid):
        wp.log(cfg, dict(base, skipped="system_prompt", blocked=False))
        return None
    key = inp.get("prompt_id") or hashlib.sha256(ask.encode()).hexdigest()[:16]
    st = wp.load_state(cfg, sid)
    if st.get("turn") != key:
        st.update(turn=key, blocks=0, pushbacks=[])
    cap = rounds or 1
    if st["blocks"] >= cap:
        wp.log(cfg, dict(base, skipped="turn_cap", blocked=False))
        return None
    if not rounds and st.get("session_blocks", 0) >= int(cfg.get("max_blocks_per_session", 3)):
        wp.log(cfg, dict(base, skipped="session_cap", blocked=False))
        return None
    if st["blocks"] == 0 and len(reply) < int(cfg.get("min_reply_chars", 300)) \
            and not wp.matches(cfg.get("always_patterns"), ask):
        wp.log(cfg, dict(base, skipped="routine", blocked=False))
        return None
    if cfg.get("skip_review_after_note") and st["blocks"] == 0 and last_input_injected(cfg, sid) \
            and len(reply) <= int(cfg.get("skip_review_max_chars", 1500)):
        wp.log(cfg, dict(base, skipped="note_already_injected", blocked=False))
        return None
    n_prev, phases = wp.session_history(cfg, sid)
    exs = wp.similar_examples(cfg, ask + " " + reply[:1500])
    task = REHEARSE_TASK.format(prev=st["pushbacks"] or "none") if rounds else REVIEW_TASK
    body = (
        f"The person:\n{wp.read_file(cfg, 'profile_file')}\n\n"
        f"The person's past corrections, word for word (this is their voice):\n{wp.read_file(cfg, 'corrections_file')}\n\n"
        f"Examples to lean on only if they fit:\n{wp.format_examples(exs)}\n\n"
        f"Turn {n_prev} of this conversation. Phases labelled so far: {phases or 'none'}.\n\n"
        f"Recent conversation:\n{wp.format_turns(turns[-5:-1])}\n\n"
        f"The person's last message:\n{wp.scrub(ask)[:2000]}\n\n"
        f"The agent's reply, about to be sent:\n{wp.scrub(reply)[:5000]}\n\n{task}")
    text, cost, ms, err = wp.ask_model(cfg, wp.primer(), body)
    j = wp.parse_judgment(text, 1)
    q = j["questions"][0] if j["questions"] else None
    qid = wp.qids(sid, "rv", 1)[0] if q else None
    blocked = bool(q)
    wp.log(cfg, dict(base, blocked=blocked, objection=q, qid=qid, round=st["blocks"] + 1 if blocked else None,
                     phase=j["phase"], phase_reason=j["phase_reason"], goal=j["goal"],
                     verdict="QUESTION" if q else ("PASS" if text else "error"), model=cfg.get("model"),
                     examples_used=[e.get("question_asked") for e in exs], latency_ms=ms, cost_usd=cost, error=err))
    if not blocked:
        return None
    st["blocks"] += 1
    st["session_blocks"] = st.get("session_blocks", 0) + 1
    st["pushbacks"].append(q)
    wp.save_state(cfg, sid, st)
    if rounds:
        head = f"Rehearsal round {st['blocks']}/{rounds}: the person would likely push back: \"{q}\""
    else:
        head = f"Reviewer (small model, in the person's voice) asks: \"{q}\""
    return {"decision": "block", "reason": (
        head + " If it applies, revise your reply to cover it; if it does not, finish with your reply unchanged. "
        "Do not mention the review. Start the reply by answering the person's message. "
        "Your new final message must carry the whole answer; the person sees only that.")}


if __name__ == "__main__":
    wp.run_safely(main)
