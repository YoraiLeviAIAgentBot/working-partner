#!/usr/bin/env python3
"""UserPromptSubmit hook: deliver NOTE-strength questions left by the Stop review (no block, the agent may ignore them).
Output: questions only, as additionalContext. Any error: exit 0, no output."""
import os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wp_common as wp


def main(inp):
    cfg = wp.load_config()
    if not cfg.get("hooks", {}).get("review_bank"):
        return None
    sid = inp.get("session_id")
    st = wp.load_state(cfg, sid)
    notes = st.pop("review_notes", None)
    if not notes:
        return None
    wp.save_state(cfg, sid, st)
    return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": "\n".join(notes[:3])}}


if __name__ == "__main__":
    wp.run_safely(main)
