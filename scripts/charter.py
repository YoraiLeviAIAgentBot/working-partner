#!/usr/bin/env python3
"""UserPromptSubmit hook: write and keep a session charter, so the drift check has something to compare against.

File: ~/.claude/working-partner/sessions/<session_id>.charter.md (the one review_bank reads).
- No charter and a substantive real message: draft one from the last few real messages, marked "draft (auto)".
- Auto charter and a message that changes the goal or scope: rewrite it, keep a dated history line.
- Hand-written charter (no "draft (auto)" mark): never overwritten; a "suggested update:" line is appended.
Silent except one additionalContext line when the file is created or changed. Off unless hooks.charter is true.
Any error or timeout: exit 0, no output, no change.
"""
import json, os, re, sys, time
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wp_common as wp

MARK = "draft (auto)"
SYS_CREATE = ("You write a short working charter for one coding-assistant session, from the person's own messages. "
              "Output exactly these lines and nothing else:\nGoal: <one sentence: what the person wants from this session>\n"
              "Scope: <what is in scope; quote the person's own words in double quotes where possible>\n"
              "Out of scope: <what the person has said not to do, or the obvious neighbours; 'none stated' if unknown>\n"
              "Current step: <what is being worked on now>\nNever invent aims the person did not state. Plain words. If the messages state no goal or task of their own (a vague reference, a complaint about earlier work, a question about the setup), output only SKIP.")
SYS_CHECK = ("You watch one session's charter. Does the NEW message change the session's goal or scope (a new direction, a "
             "narrowing, an exclusion, a switch of subject)? Routine follow-ups, questions, corrections of a detail, "
             "approvals and progress on the same goal are NO. Answer JSON only: "
             '{"change": true|false, "suggestion": "<one short line saying what the charter should now say, or empty>"}')
SYS_REWRITE = ("Rewrite the session charter to reflect the person's NEW message. Same four lines as before "
               "(Goal, Scope, Out of scope, Current step); keep what still holds; quote the person's words in Scope. "
               "Output the four lines only.")


def charter_path(sid):
    p = wp.session_file(sid)
    return p[:-len(".json")] + ".charter.md" if p else None


def real_messages(cfg, path, prompt, n):
    """The person's last n real messages, oldest first, ending with the current prompt."""
    msgs = []
    p = os.path.expanduser(path or "")
    if p and os.path.isfile(p):
        with open(p) as f:
            for line in f:
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if d.get("type") != "user" or d.get("isMeta"):
                    continue
                c = (d.get("message") or {}).get("content")
                if isinstance(c, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
                    continue
                t = wp._text(c).strip()
                if t and not wp.is_system_prompt(cfg, t):
                    msgs.append(wp.scrub(t)[:900])
    cur = wp.scrub(prompt.strip())[:900]
    if not msgs or msgs[-1] != cur:
        msgs.append(cur)
    return msgs[-n:]


def routine(cfg, text):
    return len(text) < int(cfg.get("charter_min_chars", 80)) or wp.matches(cfg.get("skip_patterns"), text)


def split(body):
    """(head lines, history lines) of a charter file."""
    head, hist, in_hist = [], [], False
    for l in body.splitlines():
        if l.startswith("History:"):
            in_hist = True
        elif in_hist and l.strip():
            hist.append(l)
        elif not in_hist and l.strip() and not l.startswith("Status:") and not l.startswith("suggested update:"):
            head.append(l)
    return head, hist


def write(path, head, hist, status):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    out = ["Status: " + status] + head + (["History:"] + hist if hist else [])
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.write("\n".join(out) + "\n")
    os.replace(tmp, path)


def clean(text):
    lines = [l.strip() for l in (text or "").splitlines() if re.match(r"^(Goal|Scope|Out of scope|Current step):", l.strip())]
    return lines if len(lines) >= 3 and lines[0].startswith("Goal:") else None


def main(inp):
    cfg = wp.load_config()
    if not cfg.get("hooks", {}).get("charter"):
        return None
    sid = inp.get("session_id")
    prompt = inp.get("prompt") or ""
    path = charter_path(sid)
    if not path or not prompt.strip() or wp.is_system_prompt(cfg, prompt) or routine(cfg, prompt):
        return None
    wp.apply_session(cfg, sid)
    t0 = time.time()
    budget = float(cfg.get("charter_timeout_s", 25))

    def call(system, text, model=None):
        left = budget - (time.time() - t0)
        if left < 2:
            return None
        c = dict(cfg, model=model or cfg.get("picker_model") or cfg.get("model", "haiku"), timeout_s=left, effort=cfg.get("picker_effort", ""))
        res, _, ms, err = wp.ask_model(c, system, text)
        wp.log(cfg, {"hook": "charter", "session": sid, "ms": ms, "error": err})
        return res

    today = time.strftime("%Y-%m-%d")
    if not os.path.isfile(path):
        msgs = real_messages(cfg, inp.get("transcript_path"), prompt, int(cfg.get("charter_messages", 5)))
        head = clean(call(SYS_CREATE, "THE PERSON'S RECENT MESSAGES (oldest first):\n" + "\n---\n".join(msgs)))
        if not head:
            return None
        write(path, head, [], f"{MARK} {today}")
    else:
        with open(path) as f:
            body = f.read()
        head, hist = split(body)
        auto = MARK in body.splitlines()[0] if body.strip() else False
        verdict = call(SYS_CHECK, "CHARTER:\n" + "\n".join(head) + "\n\nNEW MESSAGE:\n" + wp.scrub(prompt)[:1500],
                       cfg.get("charter_check_model", "haiku"))
        m = re.search(r"\{.*\}", verdict or "", re.S)
        try:
            v = json.loads(m.group(0)) if m else {}
        except ValueError:
            v = {}
        if v.get("change") is not True:
            return None
        if auto:
            new = clean(call(SYS_REWRITE, "OLD CHARTER:\n" + "\n".join(head) + "\n\nNEW MESSAGE:\n" + wp.scrub(prompt)[:1500]))
            if not new:
                return None
            old_goal = head[0][len("Goal:"):].strip() if head and head[0].startswith("Goal:") else "?"
            write(path, new, hist + [f"- {today}: was: {old_goal[:200]}"], f"{MARK} {today} (rewritten)")
        else:
            sug = wp.scrub(str(v.get("suggestion") or "")).strip()[:300]
            if not sug or sug in body:
                return None
            with open(path, "a") as f:
                f.write(("" if body.endswith("\n") else "\n") + f"suggested update: {today}: {sug}\n")
    return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": f"Session charter updated: {path}"}}


if __name__ == "__main__":
    wp.run_safely(main)
