import json, os, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.dont_write_bytecode = True
import wp_common as wp
import review_replay as rr

CFG = wp.load_config()


def u(t, meta=False, ts=0.0):
    return {"who": "user", "text": t, "ts": ts, "meta": meta}


def a(t, ts=0.0):
    return {"who": "assistant", "text": t, "ts": ts, "meta": False}


class T(unittest.TestCase):
    def test_real_message_filter(self):
        for t in ("Autonomy tick (D611, every 5 min)", "<task-notification> x </task-notification>", "<command-name>/reload-plugins</command-name>",
                  "Another Claude session sent a message: hi", "Stop hook feedback: Are you sure?", "[Request interrupted by user]"):
            self.assertFalse(rr.is_real_message(CFG, u(t)), t)
        self.assertFalse(rr.is_real_message(CFG, u("Are you sure?", meta=True)))
        self.assertFalse(rr.is_real_message(CFG, a("Are you sure?")))
        self.assertTrue(rr.is_real_message(CFG, u("What do you think I am thinking?")))

    def test_first_reply_stops_at_feedback_and_joins_text(self):
        rows = [u("real one"), a("first part"), a("second part"), u("Stop hook feedback: why?", meta=True), a("revised"),
                u("Autonomy tick", meta=True), a("tick reply"), u("real two"), a("answer two")]
        got = rr.first_replies(CFG, rows)
        self.assertEqual([(g[0], g[1], g[2]) for g in got], [(0, "first part\nsecond part", 3), (7, "answer two", 9)])

    def test_since_filters_by_time(self):
        rows = [u("old msg", ts=10), a("r1", ts=11), u("new msg", ts=100), a("r2", ts=101)]
        self.assertEqual([g[0] for g in rr.first_replies(CFG, rows, since=50)], [2])

    def test_prefix_ends_at_first_reply_and_round_trips(self):
        rows = [u("real one"), a("reply one"), u("Stop hook feedback: q", meta=True), a("revised"), u("real two"), a("reply two")]
        end = rr.first_replies(CFG, rows)[0][2]
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "t.jsonl")
            open(p, "w").write(rr.prefix_jsonl(rows, end))
            turns = wp.transcript_turns(p, 0)
        self.assertEqual(turns, [("user", "real one"), ("assistant", "reply one")])

    def test_load_rows_skips_tool_results_and_empty(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "t.jsonl")
            lines = [{"type": "user", "timestamp": "2026-12-03T19:00:00Z", "message": {"content": "hello there"}},
                     {"type": "user", "message": {"content": [{"type": "tool_result", "content": "x"}]}},
                     {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash"}]}},
                     {"type": "assistant", "message": {"content": [{"type": "text", "text": "ok done"}]}},
                     {"type": "system", "message": {"content": "no"}}]
            open(p, "w").write("\n".join(json.dumps(x) for x in lines))
            rows = rr.load_rows(p)
        self.assertEqual([(r["who"], r["text"]) for r in rows], [("user", "hello there"), ("assistant", "ok done")])
        self.assertGreater(rows[0]["ts"], 1e9)

    def test_summarize_and_pushed(self):
        g = {"type": "claim", "strength": "ask", "quote": "q", "question": "?"}
        data = {"calls": 3, "results": [
            {"msg": "m1", "reply": "r", "next": "Are you sure?", "reviewed": True, "fired": False, "gaps": []},
            {"msg": "m2", "reply": "r", "next": "ok", "reviewed": True, "fired": True, "gaps": [g], "rating": "clearly better", "questions": "?"},
            {"msg": "m3", "reply": "r", "next": "", "reviewed": False, "fired": False, "gaps": []}]}
        s = rr.summarize(data)
        self.assertEqual((s["messages"], s["reviewed"], s["fired"], s["dist"]["clearly better"], len(s["missed"])), (3, 2, 1, 1, 1))
        self.assertIn("0.50 per reply", rr.report_md(data))

    def test_revise_system_carries_live_rule(self):
        self.assertIn("do the deeper work", rr.revise_system())
        self.assertIn("Considered:", rr.revise_system())

    def test_report_has_pass_audit_section_and_merge_sums(self):
        miss = {"msg": "m", "reply": "r", "why": "unchecked claim"}
        d = rr.merge([{"results": [], "calls": 1, "pass_audit": {"sampled": 4, "misses": [miss], "unjudged": 0}},
                      {"results": [], "calls": 1, "pass_audit": {"sampled": 3, "misses": [], "unjudged": 1}}])
        self.assertEqual((d["pass_audit"]["sampled"], len(d["pass_audit"]["misses"]), d["pass_audit"]["unjudged"]), (7, 1, 1))
        md = rr.report_md(d)
        self.assertIn("sampled 7, misses 1, unjudged 1", md)
        self.assertIn("unchecked claim", md)
        self.assertIn("not run", rr.report_md({"results": [], "calls": 0}))

    def test_bar_and_merge(self):
        g = {"type": "claim", "strength": "ask", "quote": "q", "question": "?"}
        fire = {"msg": "m", "reply": "r", "next": "", "reviewed": True, "fired": True, "gaps": [g], "rating": "worse", "questions": "same?"}
        d = rr.merge([{"results": [dict(fire, msg="a"), dict(fire, msg="b")], "calls": 2}, {"results": [dict(fire, msg="c"), dict(fire, msg="a")], "calls": 3}])  # the repeat of "a" counts once
        self.assertEqual((len(d["results"]), d["calls"]), (3, 5))
        t = "\n".join(rr.bar(rr.summarize(d), d["results"]))
        self.assertIn("one question <= 40% of fires | 3 of 3 | FAIL", t)


if __name__ == "__main__":
    unittest.main()
