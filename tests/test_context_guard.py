import json, os, subprocess, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "context_guard.py")


def run(tr, sid, data, enabled=True):
    proj = os.path.join(data, "proj")
    os.makedirs(os.path.join(proj, ".claude"), exist_ok=True)
    with open(os.path.join(proj, ".claude", "working-partner.json"), "w") as f:
        json.dump({"hooks": {"context_guard": enabled}, "log_file": os.path.join(data, "log.jsonl")}, f)
    env = dict(os.environ, CLAUDE_PROJECT_DIR=proj, CLAUDE_PLUGIN_DATA=data)
    r = subprocess.run([sys.executable, SCRIPT], input=json.dumps({"session_id": sid, "transcript_path": tr}),
                       capture_output=True, text=True, env=env)
    assert r.returncode == 0
    return json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"] if r.stdout else ""


def transcript(d, tokens):
    p = os.path.join(d, "t.jsonl")
    with open(p, "w") as f:
        f.write(json.dumps({"type": "user", "message": {"content": "hi"}}) + "\n")
        f.write(json.dumps({"type": "assistant", "message": {"usage": {"input_tokens": 10, "cache_read_input_tokens": tokens - 10, "cache_creation_input_tokens": 0}}}) + "\n")
    return p


class T(unittest.TestCase):
    def test_flow(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(run(transcript(d, 500000), "s", d), "")  # below threshold
            self.assertIn("Context is at 62%", run(transcript(d, 620000), "s", d))  # crossing: note
            self.assertEqual(run(transcript(d, 650000), "s", d), "")  # same step: once only
            self.assertIn("Context is at 71%", run(transcript(d, 710000), "s", d))  # next step: again
            self.assertEqual(run(transcript(d, 300000), "s", d), "")  # after a compaction
            self.assertIn("Context is at 60%", run(transcript(d, 600000), "s", d))  # re-arms

    def test_off_and_bad(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(run(transcript(d, 900000), "s", d, enabled=False), "")
            bad = os.path.join(d, "bad.jsonl")
            with open(bad, "w") as f:
                f.write("{not json\n\x00\xff\n")
            self.assertEqual(run(bad, "s", d), "")
            self.assertEqual(run(os.path.join(d, "none"), "s", d), "")


if __name__ == "__main__":
    unittest.main()
