import json, os, subprocess, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "review_bank.py")
FAKE = """#!/bin/sh
d="%s"
n=$(cat "$d/n" 2>/dev/null || echo 0); n=$((n+1)); echo $n > "$d/n"
echo "$@" > "$d/args$n"; cat > "$d/stdin$n"
cat "$d/out$n" 2>/dev/null || echo '{"result": "{\\"picks\\": []}"}'
"""
REPLY = "The migration is done and everything is live now, nothing left to check at all. " * 3


def res(obj):
    return json.dumps({"result": json.dumps(obj), "total_cost_usd": 0})


class Env:
    def __init__(self, d, outs, cfg=None):
        self.d = d
        self.proj = os.path.join(d, "proj"); os.makedirs(os.path.join(self.proj, ".claude"))
        c = {"hooks": {"review_bank": True}, "log_file": os.path.join(d, "log.jsonl")}
        c.update(cfg or {})
        json.dump(c, open(os.path.join(self.proj, ".claude", "working-partner.json"), "w"))
        b = os.path.join(d, "bin"); os.makedirs(b)
        self.rec = os.path.join(d, "rec"); os.makedirs(self.rec)
        p = os.path.join(b, "claude")
        open(p, "w").write(FAKE % self.rec); os.chmod(p, 0o755)
        for i, o in enumerate(outs, 1):
            open(os.path.join(self.rec, "out%d" % i), "w").write(res(o))
        self.env = dict(os.environ, PATH=b + os.pathsep + os.environ["PATH"], CLAUDE_PROJECT_DIR=self.proj,
                        CLAUDE_PLUGIN_DATA=d, HOME=d)
        for k in ("WP_METHOD_INNER", "WP_PICKER_MODEL", "WP_PICKER_EFFORT"):
            self.env.pop(k, None)
        self.tr = os.path.join(d, "t.jsonl")
        self.lines = []
        self.say("user", "Is the migration finished? Please check and tell me where we stand on it.")
        self.say("assistant", REPLY)

    def say(self, who, text):
        self.lines.append({"type": who, "message": {"content": text if who == "user" else [{"type": "text", "text": text}]}})
        open(self.tr, "w").write("\n".join(json.dumps(l) for l in self.lines) + "\n")

    def stop(self, active=False, sid="s1", env=None):
        r = subprocess.run([sys.executable, SCRIPT], capture_output=True, text=True, env=dict(self.env, **(env or {})),
                           input=json.dumps({"session_id": sid, "transcript_path": self.tr, "stop_hook_active": active}))
        assert r.returncode == 0
        return json.loads(r.stdout) if r.stdout else None

    def stdin(self, n):
        return open(os.path.join(self.rec, "stdin%d" % n)).read()

    def args(self, n):
        return open(os.path.join(self.rec, "args%d" % n)).read()

    def calls(self):
        p = os.path.join(self.rec, "n")
        return int(open(p).read()) if os.path.exists(p) else 0

    def feedback_and_revise(self, reason, revised):
        self.say("user", "Stop hook feedback:\n" + reason)
        self.say("assistant", revised)


class T(unittest.TestCase):
    def test_round2_judges_revised_reply_and_zero_picks_ends(self):
        with tempfile.TemporaryDirectory() as d:
            e = Env(d, [{"picks": ["q10"]}, {"picks": []}])
            out = e.stop()
            self.assertEqual(out["decision"], "block")
            e.feedback_and_revise(out["reason"], "REVISED: I ran the check and it passed, output pasted here in full. " * 3)
            self.assertIsNone(e.stop(active=True))
            self.assertEqual(e.calls(), 2)
            self.assertIn("REVISED:", e.stdin(2).split("THE AGENT'S REPLY")[1])
            self.assertNotIn("everything is live now", e.stdin(2).split("THE AGENT'S REPLY")[1])
            self.assertIn(out["reason"], e.stdin(2).split("ALREADY ASKED THIS TURN")[1])

    def test_rounds_stop_at_limit(self):
        with tempfile.TemporaryDirectory() as d:
            qs = ["q10", "q11", "q12", "q13"]
            e = Env(d, [{"picks": [q]} for q in qs], {"review_rounds": 2})
            out = e.stop(); self.assertIsNotNone(out)
            e.feedback_and_revise(out["reason"], "second version of the reply with more detail added. " * 4)
            out = e.stop(active=True); self.assertIsNotNone(out)
            e.feedback_and_revise(out["reason"], "third version of the reply with even more detail. " * 4)
            self.assertIsNone(e.stop(active=True))
            self.assertEqual(e.calls(), 2)  # no third model call
            self.assertIsNone(e.stop(active=True, sid="s1"))
            self.assertEqual(e.calls(), 2)

    def test_several_picks_and_cap(self):
        with tempfile.TemporaryDirectory() as d:
            out = Env(d, [{"picks": ["q10", "q11", "q12", "q13"]}]).stop()
            self.assertEqual(len(out["reason"].splitlines()), 3)
        with tempfile.TemporaryDirectory() as d:
            out = Env(d, [{"picks": ["q10", "q11"]}], {"review_max_picks": 1}).stop()
            self.assertEqual(len(out["reason"].splitlines()), 1)

    def test_pick_plus_own_question(self):
        with tempfile.TemporaryDirectory() as d:
            out = Env(d, [{"picks": ["q10"], "new": ["What does that check miss?"]}]).stop()
            self.assertEqual(out["reason"].splitlines()[1], "What does that check miss?")

    def test_own_question_with_reply_topic_word_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            e = Env(d, [{"picks": [], "new": ["Why tidy the crontab later?"]}])
            e.lines.pop()
            e.say("assistant", REPLY + " I will tidy the crontab later.")
            self.assertIsNone(e.stop())

    def test_context_turns_passed(self):
        with tempfile.TemporaryDirectory() as d:
            e = Env(d, [{"picks": []}], {"context_turns": 3})
            e.lines = []
            for i in range(5):
                e.say("user", "earlier question number %d about the migration please." % i)
                e.say("assistant", "earlier answer number %d about the migration, done." % i)
            e.say("user", "Is the migration finished? Please check and tell me where we stand on it.")
            e.say("assistant", REPLY)
            e.stop()
            ctx = e.stdin(1).split("RECENT CONVERSATION:")[1].split("HIS MESSAGE:")[0]
            self.assertEqual(ctx.count("[user]") + ctx.count("[assistant]"), 3)
            self.assertIn("answer number 4", ctx)
            self.assertNotIn("number 0", ctx)

    def test_no_review_when_block_not_ours(self):
        with tempfile.TemporaryDirectory() as d:
            e = Env(d, [{"picks": ["q10"]}])
            self.assertIsNone(e.stop(active=True))  # a loop block, no pending review
            self.assertEqual(e.calls(), 0)

    def test_output_is_questions_only(self):
        with tempfile.TemporaryDirectory() as d:
            out = Env(d, [{"picks": ["q10"], "why": "reply claims done"}]).stop()
            self.assertEqual(set(out), {"decision", "reason"})
            self.assertTrue(all(l.endswith("?") for l in out["reason"].splitlines()))


class Session(unittest.TestCase):
    def test_override_wins_and_does_not_leak(self):
        with tempfile.TemporaryDirectory() as d:
            e = Env(d, [{"picks": []}] * 3, {"picker_model": "sonnet"})
            sd = os.path.join(d, ".claude", "working-partner", "sessions"); os.makedirs(sd)
            json.dump({"picker_model": "opus", "picker_effort": "high"}, open(os.path.join(sd, "sA.json"), "w"))
            e.stop(sid="sA"); e.stop(sid="sB")
            a, b = e.args(1), e.args(2)
            self.assertIn("--model opus", a); self.assertIn("--effort high", a)
            self.assertIn("--model sonnet", b); self.assertNotIn("--effort", b)
            e.stop(sid="sB", env={"WP_PICKER_MODEL": "haiku", "WP_PICKER_EFFORT": "low"})
            self.assertIn("--model haiku", e.args(3)); self.assertIn("--effort low", e.args(3))


if __name__ == "__main__":
    unittest.main()
