#!/usr/bin/env python3
"""UserPromptSubmit hook: a small model labels the phase (explore/exploit) and asks the agent
1-3 open questions, anchored to the person's goal, before the agent answers.

Reads the hook JSON on stdin. Skips routine prompts. Adds the note as
hookSpecificOutput.additionalContext. Any error or timeout: exit 0, no output.
"""
import os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wp_common as wp


def is_routine(cfg, prompt):
    p = (prompt or "").strip()
    if not p or p.startswith("/"):
        return True
    if wp.matches(cfg.get("always_patterns"), p):
        return False
    if wp.matches(cfg.get("skip_patterns"), p):
        return True
    return len(p) < int(cfg.get("min_chars", 40))


def main(inp):
    cfg = wp.load_config()
    if not cfg.get("hooks", {}).get("input"):
        return None
    prompt = inp.get("prompt", "")
    sid = inp.get("session_id")
    if wp.is_system_prompt(cfg, prompt):  # helper notification, scheduled task, other session
        wp.log(cfg, {"hook": "input", "session": sid, "prompt_id": inp.get("prompt_id"),
                     "skipped": "system_prompt", "injected": False})
        return None
    n_prev, phases = wp.session_history(cfg, sid)
    base = {"hook": "input", "session": sid, "prompt_id": inp.get("prompt_id"), "turn": n_prev + 1}
    if is_routine(cfg, prompt):
        wp.log(cfg, dict(base, skipped="routine", injected=False))
        return None
    turns = wp.transcript_turns(inp.get("transcript_path"), int(cfg.get("context_turns", 4)))
    exs = wp.similar_examples(cfg, prompt + " " + " ".join(t for _, t in turns[-1:]))
    max_q = int(cfg.get("max_questions", 3))
    body = (
        f"The person:\n{wp.read_file(cfg, 'profile_file')}\n\n"
        f"The person's past corrections, word for word:\n{wp.read_file(cfg, 'corrections_file')}\n\n"
        f"Examples to lean on only if they fit:\n{wp.format_examples(exs)}\n\n"
        f"Turn {n_prev + 1} of this conversation. Phases labelled on earlier turns: {phases or 'none'}.\n\n"
        f"Recent conversation:\n{wp.format_turns(turns)}\n\n"
        f"The person's LATEST message (anchor every question to it):\n{wp.scrub(prompt)[:3000]}\n\n"
        f"The agent is about to answer it. Label the phase (check the converge cues first), then give 0 to {max_q} open "
        f"questions the agent should think through before it replies. Give no questions for a routine ask, a fact "
        f"lookup or a thank-you, or when no question would change the next reply.")
    text, cost, ms, err = wp.ask_model(cfg, wp.primer(), body)
    j = wp.parse_judgment(text, max_q)
    ids = wp.qids(sid, "in", len(j["questions"]))
    wp.log(cfg, dict(base, injected=bool(j["questions"]), phase=j["phase"], phase_reason=j["phase_reason"],
                     goal=j["goal"], questions=[{"id": i, "q": q} for i, q in zip(ids, j["questions"])],
                     examples_used=[e.get("question_asked") for e in exs], model=cfg.get("model"),
                     latency_ms=ms, cost_usd=cost, error=err,
                     skipped=None if j["questions"] else ("no_questions" if text else "error")))
    if not j["questions"]:
        return None
    note = (f"Phase: {j['phase'] or 'unlabelled'} - {j['phase_reason'] or ''}\n"
            f"Goal: {j['goal'] or 'not stated'}\n"
            "Questions to think through and answer yourself before you reply (from a small reviewer model; "
            "do not list them back, do not mention them, do not forward them; start your reply by answering the person's message; drop any question that does not fit it):\n"
            + "\n".join("- " + q for q in j["questions"]))
    return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": note}}


if __name__ == "__main__":
    wp.run_safely(main)
