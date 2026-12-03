#!/usr/bin/env python3
"""PreToolUse hook on Agent/Task: adds 1-2 of the person's own questions, in their voice, to every helper brief.
Turns 'I will put his questions in each brief' from a promise into a trigger. Any error: exit 0, brief unchanged."""
import json, os, re, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wp_common as wp
import method_input as mi

MARK = "The manager asks you these now, in his own words"


def main(inp):
    cfg = wp.load_config()
    if not cfg.get("hooks", {}).get("brief"):
        return None
    ti = dict(inp.get("tool_input") or {})
    brief = ti.get("prompt") or ""
    if not brief or MARK in brief or ti.get("subagent_type") == "fork":
        return None
    bank = mi.load_bank(cfg)
    ids = {b[0]: b for b in bank}
    princ = [l[5:].strip() for l in open(wp.expand(cfg.get("question_bank_file", "${CLAUDE_PLUGIN_ROOT}/question_bank.md"))) if l.startswith("# P:")]
    body = ("Principles:\n" + "\n".join(princ) + "\n\nBank:\n" + "\n".join(" | ".join(b) for b in bank)
            + "\n\nThis is a brief the agent is about to give a helper. Pick the 1-2 questions the helper most needs "
              "to act on while doing this work (for example how passing is defined, what could fail, whether it is checked).\n\nBRIEF:\n"
            + wp.scrub(brief)[:4000])
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "bank_primer.md")) as f:
        system = f.read()
    text, cost, ms, err = wp.ask_model(cfg, system, body)
    m = re.search(r"\{.*\}", text or "", re.S)
    try:
        data = json.loads(m.group(0)) if m else {}
    except ValueError:
        data = {}
    picks = [p for p in (data.get("picks") or []) if isinstance(p, str) and p in ids][:2] if isinstance(data, dict) else []
    wp.log(cfg, {"hook": "brief", "session": inp.get("session_id"), "picks": picks, "latency_ms": ms,
                 "cost_usd": cost, "error": err, "injected": bool(picks)})
    if not picks:
        return None
    qs = " and ".join('"%s"' % ids[p][1] for p in picks)
    ti["prompt"] = (brief + "\n\n" + MARK + ": " + qs + ". Act on them while you work: if one exposes something, "
                    "change the work. In your report, one line on what they changed, or nothing if they changed nothing.")
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "updatedInput": ti}}


if __name__ == "__main__":
    wp.run_safely(main)
