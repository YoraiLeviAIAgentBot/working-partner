import json, os, stat, subprocess, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import wp_common as wp
import method_input as mi

DEFAULT = os.path.join(ROOT, "question_bank.md")


def w(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


class Layers(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.old = dict(os.environ)
        os.environ["HOME"] = os.path.join(self.d, "home")
        os.environ["CLAUDE_PROJECT_DIR"] = os.path.join(self.d, "proj")
        self.user = os.path.join(self.d, "home", ".claude", "working-partner", "question_bank.md")
        self.proj = os.path.join(self.d, "proj", ".claude", "working-partner", "question_bank.md")

    def tearDown(self):
        os.environ.clear(); os.environ.update(self.old)

    def rows(self, cfg=None):
        b, p = wp.load_bank(cfg or {"question_bank_file": DEFAULT})
        return {r[0]: r for r in b}, p

    def test_default_only(self):
        r, p = self.rows()
        self.assertIn("q04", r); self.assertTrue(any(x.startswith("proof |") for x in p))

    def test_add_override_remove_order(self):
        w(self.user, "q40 | User added? | when | think\nq04 | User override? | when | proof\n-q01\n")
        w(self.proj, "q04 | Project override? | when | proof\n-q40\nq41 | Proj added? | w | auto\n")
        extra = os.path.join(self.d, "extra.md"); w(extra, "q41 | Extra wins? | w | auto\n")
        r, _ = self.rows({"question_bank_file": DEFAULT, "question_bank_files": [extra]})
        self.assertEqual(r["q04"][1], "Project override?")
        self.assertNotIn("q01", r); self.assertNotIn("q40", r)
        self.assertEqual(r["q41"][1], "Extra wins?")

    def test_principle(self):
        w(self.user, "# P:think | New think text\n# P:mine | My principle\n")
        _, p = self.rows()
        self.assertIn("think | New think text", p); self.assertIn("mine | My principle", p)
        self.assertEqual(len([x for x in p if x.startswith("think |")]), 1)

    def test_all_hooks_use_wp_load_bank(self):
        for n in ("method_input", "method_brief", "review_bank"):
            src = open(os.path.join(ROOT, "scripts", n + ".py")).read()
            self.assertNotIn("question_bank_file", src); 
        self.assertIn("wp.load_bank", open(os.path.join(ROOT, "scripts", "method_brief.py")).read())


FAKE = """#!/bin/sh
cat > /dev/null
echo '{"result": %s, "total_cost_usd": 0}'
"""


class Hook(unittest.TestCase):
    def run_hook(self, picker_result, prompt="Should we build the picker now? I think the review is shallow."):
        d = tempfile.mkdtemp()
        bind = os.path.join(d, "bin"); os.makedirs(bind)
        fake = os.path.join(bind, "claude")
        w(fake, FAKE % json.dumps(json.dumps(picker_result) if not isinstance(picker_result, str) else picker_result))
        os.chmod(fake, 0o755)
        proj = os.path.join(d, "proj"); os.makedirs(os.path.join(proj, ".claude"))
        json.dump({"hooks": {"input": True}, "log_file": os.path.join(d, "log.jsonl")}, open(os.path.join(proj, ".claude", "working-partner.json"), "w"))
        env = dict(os.environ, PATH=bind + os.pathsep + os.environ["PATH"], CLAUDE_PROJECT_DIR=proj, CLAUDE_PLUGIN_DATA=d, HOME=d)
        env.pop("WP_METHOD_INNER", None)
        r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "method_input.py")], capture_output=True, text=True, env=env,
                           input=json.dumps({"prompt": prompt, "session_id": "s"}))
        return r.stdout.strip() and json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]

    def test_one_pick_max_question_only(self):
        out = self.run_hook({"picks": ["q10", "q11"], "new": ""})
        self.assertEqual(out, '"Is that deep enough?"')

    def test_new_wins_and_is_only_one(self):
        out = self.run_hook({"picks": ["q10"], "new": "What does the review miss?"})
        self.assertEqual(out, '"What does the review miss?"')

    def test_lint_rejects_digits_long_and_topic(self):
        self.assertEqual(self.run_hook({"picks": [], "new": "Did step 3 of the migration work?"}), "")
        self.assertEqual(self.run_hook({"picks": [], "new": " ".join(["word"] * 20) + "?"}), "")

    def test_message_words_allowed(self):
        cfg = {"max_new_words": 14}
        bank, _ = wp.load_bank({"question_bank_file": DEFAULT})
        ctx = "the migration of the picker"
        self.assertFalse(mi.new_ok(cfg, "Does the migration fit?", ctx, bank))
        self.assertTrue(mi.new_ok(cfg, "Does the migration fit?", ctx, bank, said="the migration"))

    def test_garbage_output_is_silent(self):
        self.assertEqual(self.run_hook("Here you go: be careful!"), "")


if __name__ == "__main__":
    unittest.main()
