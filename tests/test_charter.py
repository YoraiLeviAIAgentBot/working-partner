import json, os, stat, subprocess, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "charter.py")
FAKE = """#!/usr/bin/env python3
import os, sys, time, json
open(os.environ["FAKE_LOG"], "a").write(" ".join(sys.argv[1:])[:400].replace("\\n", " ") + "\\n")
if os.environ.get("FAKE_SLEEP"):
    time.sleep(float(os.environ["FAKE_SLEEP"]))
a = " ".join(sys.argv)
if "Does the NEW message" in a:
    r = os.environ["FAKE_CHECK"]
elif "Rewrite the session charter" in a:
    r = "Goal: new goal\\nScope: \\"new scope\\"\\nOut of scope: old stuff\\nCurrent step: new step"
else:
    r = "Goal: work on the plugin hooks\\nScope: \\"solely working on the plugin skills and hooks\\"\\nOut of scope: tracker items\\nCurrent step: reflection hook"
print(json.dumps({"is_error": False, "result": r}))
"""
LONG = "We here in this session are solely working on the plugin skills and hooks that aid self observation, nothing else."


def setup(d):
    bindir = os.path.join(d, "bin"); os.makedirs(bindir)
    fake = os.path.join(bindir, "claude")
    with open(fake, "w") as f:
        f.write(FAKE)
    os.chmod(fake, 0o755)
    proj = os.path.join(d, "proj"); os.makedirs(os.path.join(proj, ".claude"))
    return bindir, proj


def run(d, prompt, sid="s1", check=None, enabled=True, sleep="", timeout_s=25):
    bindir, proj = setup(d) if not os.path.isdir(os.path.join(d, "bin")) else (os.path.join(d, "bin"), os.path.join(d, "proj"))
    with open(os.path.join(proj, ".claude", "working-partner.json"), "w") as f:
        json.dump({"hooks": {"charter": enabled}, "log_file": os.path.join(d, "log.jsonl"), "charter_timeout_s": timeout_s}, f)
    env = dict(os.environ, HOME=d, WP_SESSIONS_DIR=os.path.join(d, "sessions"), CLAUDE_PROJECT_DIR=proj, CLAUDE_PLUGIN_DATA=d, PATH=bindir + os.pathsep + os.environ["PATH"],
               FAKE_LOG=os.path.join(d, "calls.log"), FAKE_SLEEP=sleep, FAKE_CHECK=json.dumps(check or {"change": False}))
    r = subprocess.run([sys.executable, SCRIPT], input=json.dumps({"session_id": sid, "prompt": prompt, "transcript_path": ""}),
                       capture_output=True, text=True, env=env)
    assert r.returncode == 0
    return json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"] if r.stdout else ""


def calls(d):
    p = os.path.join(d, "calls.log")
    return len(open(p).read().splitlines()) if os.path.isfile(p) else 0


def cpath(d, sid="s1"):
    return os.path.join(d, "sessions", sid + ".charter.md")


class T(unittest.TestCase):
    def test_create_then_no_call_on_routine_and_system(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(run(d, "ok"), "")
            self.assertEqual(run(d, "<system-reminder>" + LONG + "</system-reminder>"), "")
            self.assertEqual(run(d, "thanks"), "")
            self.assertEqual(calls(d), 0)
            out = run(d, LONG)
            self.assertIn("Session charter updated:", out)
            body = open(cpath(d)).read()
            self.assertIn("draft (auto)", body.splitlines()[0])
            self.assertIn("Goal:", body)
            self.assertEqual(calls(d), 1)

    def test_off(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(run(d, LONG, enabled=False), "")
            self.assertEqual(calls(d), 0)

    def test_hand_charter_untouched(self):
        with tempfile.TemporaryDirectory() as d:
            run(d, LONG)  # sets up dirs
            os.remove(cpath(d))
            hand = "Goal: mine\nScope: mine\nOut of scope: x\n"
            open(cpath(d), "w").write(hand)
            out = run(d, "Now switch to writing the release notes and the changelog for the other project please.", check={"change": True, "suggestion": "scope now includes release notes"})
            self.assertIn("charter updated", out)
            body = open(cpath(d)).read()
            self.assertTrue(body.startswith(hand))
            self.assertIn("suggested update:", body)

    def test_no_change_leaves_file(self):
        with tempfile.TemporaryDirectory() as d:
            run(d, LONG)
            before = open(cpath(d)).read()
            self.assertEqual(run(d, "Please also show me the exact text of the third question in the bank, with its id.", check={"change": False}), "")
            self.assertEqual(open(cpath(d)).read(), before)

    def test_direction_change_rewrites_with_history(self):
        with tempfile.TemporaryDirectory() as d:
            run(d, LONG)
            out = run(d, "Stop. New direction: now we only work on the chapter Docs for the teaching exams, drop the hooks.", check={"change": True, "suggestion": "x"})
            self.assertIn("charter updated", out)
            body = open(cpath(d)).read()
            self.assertIn("Goal: new goal", body)
            self.assertIn("History:", body)
            self.assertIn("was: work on the plugin hooks", body)
            self.assertIn("rewritten", body.splitlines()[0])

    def test_skip_answer_makes_no_file(self):
        with tempfile.TemporaryDirectory() as d:
            run(d, "x" * 60)
            os.remove(cpath(d))
            fake = os.path.join(d, "bin", "claude")
            open(fake, "w").write(FAKE.replace('r = "Goal: work on the plugin hooks', 'r = "SKIP"; _ = "Goal: work').replace("print(json", "print(json"))
            self.assertEqual(run(d, "y" * 60, sid="s2"), "")
            self.assertFalse(os.path.exists(cpath(d, "s2")))

    def test_timeout_skips(self):
        with tempfile.TemporaryDirectory() as d:
            out = run(d, LONG, sleep="5", timeout_s=2.5)
            self.assertEqual(out, "")
            self.assertFalse(os.path.exists(cpath(d)))


if __name__ == "__main__":
    unittest.main()
