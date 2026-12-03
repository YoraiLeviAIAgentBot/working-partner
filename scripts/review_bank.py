#!/usr/bin/env python3
"""Stop hook: before a reply reaches the person, predict which of THEIR OWN questions they would push with on it.
If one fits, send the reply back once: "He would push: '<question>'. Fix the reply so he would not need to."
The bank and picker are the same as the input hook (question_bank.md, bank_primer.md). Once per reply
(stop_hook_active skips), at most review_bank_max per session. Any error: exit 0, reply unchanged."""
import json, os, re, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wp_common as wp
import method_input as mi

ASK = ("This is the agent's FINISHED REPLY to the person, not their message. Predict which bank question (0-1) the person "
       "would send next as a push because the reply falls short (unverified claim, waiting or promising instead of doing, "
       "options handed back, too long or jargon, shallow). Pick nothing if the reply already does what they asked. Do not write a new question.")


def reply_and_ask(path):
    """(his last real message, the agent's reply text after it) from the transcript."""
    turns = wp.transcript_turns(path, 0, per_turn=3000)
    last_user = max((i for i, (w, _) in enumerate(turns) if w == "user"), default=-1)
    if last_user < 0:
        return "", ""
    reply = "\n".join(t for w, t in turns[last_user + 1:] if w == "assistant")
    return turns[last_user][1], reply


def main(inp):
    cfg = wp.load_config()
    if not cfg.get("hooks", {}).get("review_bank") or inp.get("stop_hook_active"):
        return None
    sid = inp.get("session_id")
    st = wp.load_state(cfg, sid)
    if st.get("review_bank_blocks", 0) >= int(cfg.get("review_bank_max", 20)):
        return None
    msg, reply = reply_and_ask(inp.get("transcript_path"))
    if not reply or wp.is_system_prompt(cfg, msg) or len(reply) < int(cfg.get("review_bank_min_chars", 120)):
        return None
    bank = mi.load_bank(cfg)
    ids = {b[0]: b for b in bank}
    body = ("Bank:\n" + "\n".join(" | ".join(b) for b in bank) + "\n\n" + ASK + "\n\nHIS MESSAGE:\n" + wp.scrub(msg)[:2000]
            + "\n\nTHE AGENT'S REPLY:\n" + wp.scrub(reply)[:4000])
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "review_primer.md")) as f:
        system = f.read()
    text, cost, ms, err = wp.ask_model(dict(cfg, model=cfg.get("review_bank_model", cfg.get("model"))), system, body)
    m = re.search(r"\{.*\}", text or "", re.S)
    try:
        data = json.loads(m.group(0)) if m else {}
    except ValueError:
        data = {}
    picks = [p for p in (data.get("picks") or []) if isinstance(p, str) and p in ids][:1] if isinstance(data, dict) else []
    wp.log(cfg, {"hook": "review_bank", "session": sid, "picks": picks, "latency_ms": ms, "cost_usd": cost, "error": err,
                 "blocked": bool(picks)})
    if not picks:
        return None
    st["review_bank_blocks"] = st.get("review_bank_blocks", 0) + 1
    wp.save_state(cfg, sid, st)
    q = ids[picks[0]][1]
    return {"decision": "block", "reason": (
        'Reading your reply, he would push: "%s". Fix the reply now so he would not need to send that: do the missing '
        "step, check the claim, cut what he does not need, or decide what is yours. Then send the corrected reply. "
        "Say in one line what this question changed." % q)}


if __name__ == "__main__":
    wp.run_safely(main)
