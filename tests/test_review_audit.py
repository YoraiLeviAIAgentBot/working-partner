import json, os, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.dont_write_bytecode = True
import wp_common as wp
import review_calibrate as rc

CFG = wp.load_config()


class Audit(unittest.TestCase):
    def setUp(self):
        self.real = wp.ask_model
        self.seen = []

        def fake(c, s, p):
            self.seen.append((s, p))
            gap = "MISS" in p
            return json.dumps({"gap": gap, "quote": "", "why": "x"}), 0, 0, None
        wp.ask_model = fake

    def tearDown(self):
        wp.ask_model = self.real

    def test_samples_n_and_reports_misses_blind(self):
        items = [{"msg": "m%d" % i, "reply": ("MISS " if i % 4 == 0 else "ok ") + "reply %d" % i, "charter": ""} for i in range(20)]
        r = rc.audit_passes(CFG, items, n=8)
        self.assertEqual(r["sampled"], 8)
        self.assertEqual(len(self.seen), 8)
        self.assertEqual(len(r["misses"]), sum(1 for _, p in self.seen if "MISS" in p))
        for s, p in self.seen:  # blind: no reviewer verdict or gap list is shown
            self.assertNotIn("pass", p.lower().replace("passed", ""))
            self.assertIn("was there a concrete, in-scope gap", s)

    def test_default_n_from_config_and_zero(self):
        items = [{"msg": "m", "reply": "reply %d" % i, "charter": ""} for i in range(30)]
        self.assertEqual(rc.audit_passes(CFG, items)["sampled"], 10)
        self.assertEqual(rc.audit_passes(CFG, items, n=0)["sampled"], 0)
        self.assertEqual(rc.audit_passes(CFG, items[:3])["sampled"], 3)

    def test_unjudged_when_no_verdict(self):
        wp.ask_model = lambda c, s, p: ("nonsense", 0, 0, None)
        r = rc.audit_passes(CFG, [{"msg": "m", "reply": "r"}], n=1)
        self.assertEqual((r["sampled"], r["unjudged"], r["misses"]), (1, 1, []))


class Compare(unittest.TestCase):
    def _sess(self, d, name, rows):
        p = os.path.join(d, name + ".jsonl")
        open(p, "w").write("\n".join(json.dumps(r) for r in rows))
        return p

    def test_stats(self):
        u = lambda t: {"type": "user", "message": {"content": t}}
        a = lambda blocks: {"type": "assistant", "message": {"content": blocks}}
        txt = {"type": "text", "text": "done"}
        on = [u("do the thing please"), a([txt]), u("Stop hook feedback: Is it true?"),
              a([txt, {"type": "tool_use", "name": "Agent", "input": {}}, {"type": "tool_use", "name": "Bash", "input": {"run_in_background": True}},
                 {"type": "tool_use", "name": "Read", "input": {}}]),
              u("Are you sure?"), a([{"type": "tool_use", "name": "Agent", "input": {}}])]
        off = [u("do the thing please"), a([txt]), u("next thing now"), a([txt])]
        with tempfile.TemporaryDirectory() as d:
            s_on = rc.session_stats(self._sess(d, "on", on))
            s_off = rc.session_stats(self._sess(d, "off", off))
        self.assertEqual((s_on["his_messages"], s_on["pushes"], s_on["hook_turns"], s_on["offscope_signs"]), (2, 1, 1, 2))
        self.assertEqual((s_on["pushes_per_turn"], s_on["extra_turns_per_message"]), (0.5, 0.5))
        self.assertEqual((s_off["pushes"], s_off["hook_turns"], s_off["offscope_signs"]), (0, 0, 0))

    def test_compare_cli_prints_both(self):
        import io, contextlib
        with tempfile.TemporaryDirectory() as d:
            p1 = self._sess(d, "a", [{"type": "user", "message": {"content": "hello there friend"}}])
            p2 = self._sess(d, "b", [{"type": "user", "message": {"content": "hello there friend"}}])
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc.main(["--compare", p1, p2])
        self.assertIn("on ", buf.getvalue())
        self.assertIn("off", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
