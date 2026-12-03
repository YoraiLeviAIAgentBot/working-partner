import json, os, stat, subprocess, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "work_loop.py")
QUEUE = "- [x] done one\n- [wait] ask him\n- [ ] first open\n- [ ] second open\n"


class Env:
    def __init__(self, d, queue=QUEUE, cfg=None, fake_review=None):
        self.d = d
        self.proj = os.path.join(d, "proj")
        self.wp = os.path.join(self.proj, ".claude", "working-partner")
        os.makedirs(self.wp)
        subprocess.run(["git", "-C", self.proj, "init", "-q"], check=True)
        if queue is not None:
            self.write_queue(queue)
        c = {"hooks": {"work_loop": True}, "log_file": os.path.join(d, "log.jsonl")}
        if fake_review:
            c["hooks"]["review_bank"] = True; c["review_level"] = "sendback"
        c.update(cfg or {})
        with open(os.path.join(self.proj, ".claude", "working-partner.json"), "w") as f:
            json.dump(c, f)
        self.env = dict(os.environ, CLAUDE_PROJECT_DIR=self.proj, CLAUDE_PLUGIN_DATA=d, HOME=d)
        if fake_review:  # a fake `claude` that picks bank question q01
            b = os.path.join(d, "bin")
            os.makedirs(b)
            p = os.path.join(b, "claude")
            with open(p, "w") as f:
                f.write("#!/bin/sh\necho '" + json.dumps({"result": json.dumps({"worth": True, "gaps": [{"type": "claim", "quote": "I finished the step and verified it", "pick": "q01", "strength": "sendback", "confidence": 5}]})}) + "'\n")
            os.chmod(p, 0o755)
            self.env["PATH"] = b + os.pathsep + self.env["PATH"]
        self.tr = os.path.join(d, "t.jsonl")
        self.transcript("Please work on the queue.", "Started. Doing the next thing now, nothing to ask.")

    def write_queue(self, q):
        with open(os.path.join(self.wp, "QUEUE.md"), "w") as f:
            f.write(q)

    def transcript(self, user, reply):
        with open(self.tr, "w") as f:
            f.write(json.dumps({"type": "user", "message": {"content": user}}) + "\n")
            f.write(json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": reply}]}}) + "\n")

    def stop(self, active=False, sid="s1"):
        r = subprocess.run([sys.executable, SCRIPT], capture_output=True, text=True, env=self.env,
                           input=json.dumps({"session_id": sid, "transcript_path": self.tr, "stop_hook_active": active}))
        assert r.returncode == 0
        return json.loads(r.stdout) if r.stdout else None

    def touch(self, name="f.txt", text="x"):
        with open(os.path.join(self.proj, name), "a") as f:
            f.write(text)


LONG = "I finished the step and verified it with the check. " * 4


class T(unittest.TestCase):
    def test_blocks_with_next_open_line_verbatim_skipping_wait_and_done(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(Env(d).stop(), {"decision": "block", "reason": "- [ ] first open"})

    def test_off_by_default(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(Env(d, cfg={"hooks": {"work_loop": False}}).stop())

    def test_stop_file_stops(self):
        with tempfile.TemporaryDirectory() as d:
            e = Env(d)
            open(os.path.join(e.wp, "STOP"), "w").close()
            self.assertIsNone(e.stop())
            self.assertIsNone(e.stop(active=True))

    def test_empty_or_missing_queue_stops(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(Env(d, queue="").stop())
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(Env(d, queue=None).stop())

    def test_only_wait_and_done_stops(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(Env(d, queue="- [x] a\n- [wait] b\n").stop())

    def test_reply_asking_him_stops(self):
        with tempfile.TemporaryDirectory() as d:
            e = Env(d)
            e.transcript("hi", "I found two options. Which one do you want?")
            self.assertIsNone(e.stop())
            e.transcript("hi", "Done with step one.\nShould I continue with step two?")
            self.assertIsNone(e.stop(active=True))

    def test_max_turns(self):
        with tempfile.TemporaryDirectory() as d:
            e = Env(d, cfg={"max_loop_turns": 2})
            self.assertIsNotNone(e.stop())
            e.touch(text="1")
            self.assertIsNotNone(e.stop(active=True))
            e.touch(text="2")
            self.assertIsNone(e.stop(active=True))

    def test_no_progress_guard(self):
        with tempfile.TemporaryDirectory() as d:
            e = Env(d, cfg={"no_progress_turns": 2})
            self.assertIsNotNone(e.stop())                # turn 1
            self.assertIsNotNone(e.stop(active=True))     # nothing changed: 1 idle turn
            self.assertIsNone(e.stop(active=True))        # 2 idle turns: stop

    def test_progress_resets_guard(self):
        with tempfile.TemporaryDirectory() as d:
            e = Env(d, cfg={"no_progress_turns": 2})
            e.stop()
            for i in range(4):
                e.touch(text=str(i))
                self.assertIsNotNone(e.stop(active=True))

    def test_queue_edit_counts_as_progress(self):
        with tempfile.TemporaryDirectory() as d:
            e = Env(d, cfg={"no_progress_turns": 2})
            e.stop()
            e.write_queue("- [x] first open\n- [ ] second open\n")
            self.assertEqual(e.stop(active=True)["reason"], "- [ ] second open")

    def test_active_without_our_block_does_not_continue(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(Env(d).stop(active=True))

    def test_review_blocks_first_then_revised_reply_ends_then_loop_resumes(self):
        with tempfile.TemporaryDirectory() as d:
            e = Env(d, fake_review=True)
            e.transcript("Please work on the queue.", LONG)
            out = e.stop()  # review runs first and wins; loop does not add its own block
            self.assertEqual(out["decision"], "block")
            self.assertNotIn("first open", out["reason"])
            self.assertIn("?", out["reason"])
            e.transcript("Please work on the queue.", "Rewritten: the check ran, 5 of 5 passed, output above. " * 3)
            self.assertIsNone(e.stop(active=True))  # revised reply (span gone) may end: no ping-pong
            # next real stop (new turn): review would run again; loop's state is clean
            e.transcript("Go on.", "ok")  # short reply: review skips (min chars)
            self.assertEqual(e.stop()["reason"], "- [ ] first open")

    def test_review_never_runs_inside_loop_chain(self):
        with tempfile.TemporaryDirectory() as d:
            e = Env(d, fake_review=True)
            e.transcript("hi", "ok")
            self.assertEqual(e.stop()["reason"], "- [ ] first open")
            e.transcript("hi", LONG)
            e.touch()
            out = e.stop(active=True)  # stop_hook_active: review skipped, loop continues alone
            self.assertEqual(out["reason"], "- [ ] first open")


if __name__ == "__main__":
    unittest.main()
