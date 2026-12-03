#!/usr/bin/env python3
"""UserPromptSubmit hook: a small model labels the phase (explore/exploit) and asks the agent
1-3 open questions, anchored to the person's goal, before the agent answers.

Reads the hook JSON on stdin. Skips routine prompts. Adds the note as
hookSpecificOutput.additionalContext. Any error or timeout: exit 0, no output.
"""
import json, os, re, sys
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
    if is_routine(cfg, prompt) and not (cfg.get("input_mode") == "bank" and (prompt or "").strip()
                                        and not (prompt or "").strip().startswith("/")):
        wp.log(cfg, dict(base, skipped="routine", injected=False))
        return None
    turns = wp.transcript_turns(inp.get("transcript_path"), int(cfg.get("context_turns", 4)))
    if cfg.get("input_mode") == "bank":
        return bank_note(cfg, base, prompt, turns)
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


def load_bank(cfg):
    """Bank file lines 'id | question | when'. Returns list of (id, question, when)."""
    path = wp.expand(cfg.get("question_bank_file", "${CLAUDE_PLUGIN_ROOT}/question_bank.md"))
    out = []
    with open(path) as f:
        for line in f:
            parts = [x.strip() for x in line.split("|")]
            if len(parts) >= 3 and not line.startswith("#") and parts[0]:
                out.append(tuple(parts[:4]))
    return out


def new_ok(cfg, q, context, bank):
    """A new question must look like the bank: short, no digits/paths, no topic word from the conversation."""
    w = q.split()
    if not q or len(w) > int(cfg.get("max_new_words", 14)) or re.search(r"[0-9/_`]", q):
        return False
    bank_words = set(re.findall(r"[a-z]{4,}", " ".join(b[1].lower() for b in bank)))
    topic = set(re.findall(r"[a-z]{4,}", context.lower())) - bank_words - COMMON
    return not (set(re.findall(r"[a-z]{4,}", q.lower())) & topic)


COMMON = set("that this what with your have would about there their think thinking should could does know your want need first then them they from were been into more than when which while where".split())


def bank_note(cfg, base, prompt, turns):
    bank = load_bank(cfg)
    ids = {b[0]: b for b in bank}
    recent = wp.recent_picks(cfg, base.get("session"), int(cfg.get("recent_turns", 4)))
    princ = [l[5:].strip() for l in open(wp.expand(cfg.get("question_bank_file", "${CLAUDE_PLUGIN_ROOT}/question_bank.md"))) if l.startswith("# P:")]
    body = ("Principles:\n" + "\n".join(princ) + "\n\nBank:\n" + "\n".join(" | ".join(b) for b in bank) + "\n\nRecent conversation:\n"
            + wp.format_turns(turns) + "\n\nThe person's LATEST message:\n" + wp.scrub(prompt)[:3000]
            + "\n\nPicked on recent turns (do not pick again unless nothing else fits): " + (", ".join(recent) or "none"))
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "bank_primer.md")) as f:
        system = f.read()
    text, cost, ms, err = wp.ask_model(cfg, system, body)
    picks, new, principle = [], "", ""
    m = re.search(r"\{.*\}", text or "", re.S)
    try:
        data = json.loads(m.group(0)) if m else {}
    except ValueError:
        data = {}
    if isinstance(data, dict):
        picks = [p for p in (data.get("picks") or []) if isinstance(p, str) and p in ids][:int(cfg.get("max_picks", 2))]
        new = str(data.get("new") or "").strip()
        principle = str(data.get("principle") or "")[:20]
    said = re.sub(r"\W+", " ", prompt.lower())
    picks = [p for p in picks if re.sub(r"\W+", " ", ids[p][1].lower()).strip() not in said]  # they already asked it
    context = prompt + " " + " ".join(t for _, t in turns)
    rejected = new if new and not new_ok(cfg, new, context, bank) else None
    if rejected:
        new = ""
    qs = [ids[p][1] for p in picks] + ([new] if new else [])
    wp.log(cfg, dict(base, mode="bank", injected=bool(qs), principle=principle, picks=picks, new=new or None, new_rejected=rejected,
                     model=cfg.get("model"), latency_ms=ms, cost_usd=cost, error=err,
                     skipped=None if qs else ("no_picks" if text else "error")))
    if not qs:
        return None
    note = ("He is asking you this now, in his own words, as if he had just typed it:\n"
            + "\n".join('- "' + q + '"' for q in qs)
            + "\nAct on it the way you would if he had sent it: go back over your work and your planned reply, "
              "find what it exposes, change the work, then answer. If it exposes nothing, say nothing about it.")
    return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": note}}


if __name__ == "__main__":
    wp.run_safely(main)
