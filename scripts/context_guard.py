#!/usr/bin/env python3
"""UserPromptSubmit hook: when the context fills past a set share, tell the agent to write its handoff now.

Share = (input + cache_read + cache_creation tokens of the last assistant message) / context_window_tokens.
Notes at threshold_share, then at each further repeat_every_share step. Off unless hooks.context_guard is true.
Any error: exit 0, no output.
"""
import json, os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wp_common as wp

TAIL_BYTES = 4_000_000


def last_usage_tokens(path):
    """Tokens in the context at the last assistant message, or None."""
    path = os.path.expanduser(path or "")
    if not path or not os.path.isfile(path):
        return None
    with open(path, "rb") as f:
        size = f.seek(0, 2)
        f.seek(max(0, size - TAIL_BYTES))
        lines = f.read().decode("utf-8", "replace").splitlines()
    for line in reversed(lines):
        try:
            d = json.loads(line)
            u = (d.get("message") or {}).get("usage")
            if d.get("type") != "assistant" or not isinstance(u, dict):
                continue
            n = sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
        except (ValueError, TypeError, AttributeError):
            continue
        if n > 0:
            return n
    return None


def share_of(cfg, path):
    n = last_usage_tokens(path)
    win = float(cfg.get("context_window_tokens", 1000000)) or 1000000.0
    return None if n is None else n / win


def level_of(cfg, share):
    th, step = float(cfg.get("threshold_share", 0.6)), float(cfg.get("repeat_every_share", 0.1))
    if share < th:
        return 0
    return 1 + (int((share - th) / step) if step > 0 else 0)


def main(inp):
    cfg = wp.load_config()
    if not cfg.get("hooks", {}).get("context_guard"):
        return None
    sid = inp.get("session_id")
    share = share_of(cfg, inp.get("transcript_path"))
    if share is None:
        return None
    level = level_of(cfg, share)
    prev = [r.get("level", 0) for r in wp.read_log(cfg) if r.get("hook") == "context_guard" and r.get("session") == sid]
    last = prev[-1] if prev else 0
    note = level > last
    if note or level != last:  # log notes and level drops (after a compaction)
        wp.log(cfg, {"hook": "context_guard", "session": sid, "prompt_id": inp.get("prompt_id"),
                     "share": round(share, 3), "level": level, "injected": note})
    if not note:
        return None
    text = (f"Context is at {round(share * 100)}%. Before anything else this turn: update your handoff file with live state "
            "(running helpers with ids, open asks, next steps), then continue.")
    return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": text}}


if __name__ == "__main__":
    wp.run_safely(main)
