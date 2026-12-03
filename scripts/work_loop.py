#!/usr/bin/env python3
"""Stop hook: keep the agent working through its own queue (opt-in: hooks.work_loop).
Order on one Stop event (one process, so no race): 1) review_bank.main (it skips when stop_hook_active);
if it blocks, its question is the output and the loop does nothing this turn. 2) the loop.
Ping-pong guard: state records who blocked last. If the review blocked, the next Stop (the revised reply) is
allowed to end, once. The loop only continues a chain that it started itself.
Allow stop when: STOP file exists, the reply ends with a question to the person, no open queue item,
max_loop_turns reached, or no_progress_turns loop turns in a row changed no file/commit/queue.
Otherwise block with the next "- [ ]" line, verbatim. Any error: exit 0, stop allowed."""
import hashlib, json, os, re, subprocess, sys, time
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wp_common as wp
import review_bank as rb

OPEN = re.compile(r"^\s*[-*]\s*\[ \]\s*\S")


def paths(cfg):
    base = os.path.join(wp.project_dir(), ".claude", "working-partner")
    q = wp.expand(cfg.get("work_queue_file")) if cfg.get("work_queue_file") else os.path.join(base, "QUEUE.md")
    s = wp.expand(cfg.get("stop_file")) if cfg.get("stop_file") else os.path.join(base, "STOP")
    return q, s


def next_item(queue):
    if not os.path.isfile(queue):
        return None
    with open(queue) as f:
        for line in f:
            if OPEN.match(line):
                return line.rstrip("\n")
    return None


def last_assistant_text(path):
    turns = wp.transcript_turns(path, 0, per_turn=4000)
    for who, t in reversed(turns):
        if who == "assistant":
            return t
    return ""


def asks_him(reply):
    lines = [l.strip() for l in (reply or "").strip().splitlines() if l.strip()]
    return bool(lines) and lines[-1].rstrip("*_` )\"'").endswith("?")


def snapshot(queue):
    """Hash of HEAD, working-tree changes (path, size, mtime) and the queue file."""
    cwd = wp.project_dir()
    h = hashlib.sha1()

    def git(*a):
        try:
            return subprocess.run(["git", "-C", cwd] + list(a), capture_output=True, text=True, timeout=15).stdout
        except Exception:
            return ""
    h.update(git("rev-parse", "HEAD").encode())
    for line in git("status", "--porcelain", "-uall").splitlines():
        p = os.path.join(cwd, line[3:].split(" -> ")[-1].strip('"'))
        try:
            s = os.stat(p)
            h.update(f"{line}|{s.st_size}|{s.st_mtime_ns}".encode())
        except OSError:
            h.update(line.encode())
    if os.path.isfile(queue):
        with open(queue, "rb") as f:
            h.update(f.read())
    return h.hexdigest()


def loop(cfg, inp):
    if not cfg.get("hooks", {}).get("work_loop"):
        return None
    queue, stop = paths(cfg)
    if os.path.exists(stop):
        return None
    sid = inp.get("session_id")
    st = wp.load_state(cfg, sid)
    active = bool(inp.get("stop_hook_active"))
    last = st.get("loop_last_block")
    if active and last == "review":  # the reply was revised after the review: let it end, once
        st["loop_last_block"] = None
        wp.save_state(cfg, sid, st)
        return None
    if active and last != "loop":  # a block we did not make: do not continue it
        return None
    if asks_him(last_assistant_text(inp.get("transcript_path"))):
        return None  # he must get the question
    item = next_item(queue)
    if not item:
        return None
    turns = int(st.get("loop_turns", 0))
    if turns >= int(cfg.get("max_loop_turns", 20)):
        return None
    snap = snapshot(queue)
    if active and st.get("loop_snap") == snap:
        st["loop_noprog"] = int(st.get("loop_noprog", 0)) + 1
    else:
        st["loop_noprog"] = 0
    if st["loop_noprog"] >= int(cfg.get("no_progress_turns", 3)):
        wp.log(cfg, {"hook": "work_loop", "session": sid, "stopped": "no_progress"})
        return None
    st.update(loop_turns=turns + 1, loop_snap=snap, loop_last_block="loop")
    wp.save_state(cfg, sid, st)
    wp.log(cfg, {"hook": "work_loop", "session": sid, "turn": turns + 1, "blocked": True})
    return {"decision": "block", "reason": item}


def status_line(cfg, sid):
    """One line for the person (systemMessage, not seen by the agent): what the review just decided."""
    rows = [r for r in wp.read_log(cfg) if r.get("hook") == "review_bank" and r.get("session") == sid]
    if not rows or time.time() - time.mktime(time.strptime(rows[-1].get("ts", "")[:19], "%Y-%m-%dT%H:%M:%S")) > 120:
        return "reflection: not run on this reply"
    r = rows[-1]
    if r.get("skipped"):
        return "reflection: skipped (%s)" % r["skipped"]
    g = (r.get("gaps") or [{}])[0]
    if r.get("fired") or r.get("blocked"):
        return "reflection: asked \"%s\" (%s)" % ((g.get("question") or "")[:90], g.get("type", "gap"))
    if r.get("worth") is False:
        return "reflection: nothing worth another turn"
    if g.get("type"):
        return "reflection: noticed %s, recorded only (%s)" % (g.get("type"), g.get("strength") or "shadow")
    return "reflection: no gap"


def main(inp):
    cfg = wp.load_config()
    sid = inp.get("session_id")
    out = rb.main(inp)
    if out:
        st = wp.load_state(cfg, sid)
        st["loop_last_block"] = "review"
        wp.save_state(cfg, sid, st)
    else:
        out = loop(cfg, inp)
    if cfg.get("show_status", False) and cfg.get("hooks", {}).get("review_bank"):
        out = dict(out or {}, systemMessage=status_line(cfg, sid))
    return out


if __name__ == "__main__":
    wp.run_safely(main)
