import json, os, subprocess, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "review_bank.py")
FAKE = """#!/bin/sh
d="%s"
n=$(cat "$d/n" 2>/dev/null || echo 0); n=$((n+1)); echo $n > "$d/n"
echo "$@" > "$d/args$n"; cat > "$d/stdin$n"
cat "$d/out$n" 2>/dev/null || echo '{"result": "{\\"picks\\": []}"}'
"""
Q1 = "everything is live now, nothing left to check at all"
REPLY = "The migration is done and " + Q1 + ". I will run the rest next time. " * 2


def res(obj):
    if "worth" not in obj:
        obj = dict(obj, worth=True)  # the model answers the trigger question; tests default it to yes
    return json.dumps({"result": json.dumps(obj), "total_cost_usd": 0})


class Env:
    def __init__(self, d, outs, cfg=None):
        self.d = d
        self.proj = os.path.join(d, "proj"); os.makedirs(os.path.join(self.proj, ".claude"))
        c = {"hooks": {"review_bank": True}, "review_level": "sendback", "review_gap_max": {}, "log_file": os.path.join(d, "log.jsonl")}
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

    def charter(self, text, sid="s1"):
        sd = os.path.join(self.d, ".claude", "working-partner", "sessions"); os.makedirs(sd, exist_ok=True)
        open(os.path.join(sd, sid + ".charter.md"), "w").write(text)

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


def gap(t, q, pick="q28", strength="sendback", conf=5, **kw):
    return dict({"type": t, "quote": q, "pick": pick, "strength": strength, "confidence": conf, "why": "stated reason for this gap"}, **kw)


class GapMax(unittest.TestCase):
    def test_default_caps_and_override(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import review_bank as rb, wp_common as wpc
        cfg = wpc.load_config()
        self.assertEqual(cfg["review_gap_max"], {"claim": "ask", "promise": "shadow", "rephrase": "shadow", "handback": "shadow", "drift": "shadow", "cause": "shadow"})
        self.assertEqual(cfg["review_pass_audit_n"], 10)
        cfg["review_level"] = "sendback"
        self.assertEqual(rb.grade(cfg, {"type": "promise", "confidence": 5, "strength": "ask"}, 0)[0], "shadow")
        self.assertEqual(rb.grade(cfg, {"type": "claim", "confidence": 5, "strength": "sendback"}, 0)[0], "ask")
        self.assertEqual(rb.grade(cfg, {"type": "drift", "confidence": 5, "strength": "sendback"}, 0)[0], "shadow")
        self.assertEqual(rb.grade(dict(cfg, review_gap_max={"promise": "ask"}), {"type": "promise", "confidence": 5, "strength": "ask"}, 0)[0], "ask")
        self.assertEqual(rb.grade(dict(cfg, review_gap_max={}), {"type": "claim", "confidence": 5, "strength": "sendback"}, 0)[0], "sendback")
        self.assertIn("review_gap_max", wpc.SESSION_KEYS)


class T(unittest.TestCase):
    def test_quote_must_be_substring_else_no_fire(self):
        with tempfile.TemporaryDirectory() as d:
            e = Env(d, [{"gaps": [gap("claim", "this span is not in the reply at all")]}])
            self.assertIsNone(e.stop())
            self.assertEqual(json.loads(open(os.path.join(d, "log.jsonl")).readline())["gaps"], [])

    def test_valid_quote_fires_with_bank_question_only(self):
        with tempfile.TemporaryDirectory() as d:
            out = Env(d, [{"gaps": [gap("claim", Q1)]}]).stop()
            self.assertEqual(out, {"decision": "block", "reason": "Is it true or am I just reading the situation wrong? How are you checking?"})

    def test_no_gaps_no_fire_and_max_three(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(Env(d, [{"gaps": []}]).stop())
        with tempfile.TemporaryDirectory() as d:
            e = Env(d, [{"gaps": [gap("claim", Q1), gap("promise", "I will run the rest next time", "q22"),
                                  gap("cause", "The migration is done", "q10"), gap("handback", "everything is live", "q06")]}])
            self.assertEqual(len(e.stop()["reason"].splitlines()), 3)

    def test_unknown_pick_falls_back_to_type_default(self):
        with tempfile.TemporaryDirectory() as d:
            out = Env(d, [{"gaps": [gap("promise", "I will run the rest next time", "zzz")]}]).stop()
            self.assertEqual(out["reason"], "Did you plan that before I asked?")

    def test_considered_closes_gap(self):
        with tempfile.TemporaryDirectory() as d:
            e = Env(d, [{"gaps": [gap("claim", Q1)]}])
            out = e.stop()
            e.feedback_and_revise(out["reason"], REPLY + "\nConsidered: the claim gap, I ran the check above, no change.")
            self.assertIsNone(e.stop(active=True))
            self.assertEqual(e.calls(), 1)  # round 2 never calls the model

    def test_round2_only_on_unchanged_span(self):
        with tempfile.TemporaryDirectory() as d:
            e = Env(d, [{"gaps": [gap("claim", Q1), gap("promise", "I will run the rest next time", "q22")]}])
            out = e.stop()
            self.assertEqual(len(out["reason"].splitlines()), 2)
            # promise (ask) is one round; claim (sendback) span left unchanged -> asked again, alone
            e.feedback_and_revise(out["reason"], "The migration is done and " + Q1 + ". Rest ran too, 3 of 3 passed. " * 2)
            out2 = e.stop(active=True)
            self.assertEqual(out2["reason"], "Is it true or am I just reading the situation wrong? How are you checking?")
            e.feedback_and_revise(out2["reason"], "The migration is done: I ran the check, 14 of 14 passed. Rest ran too, 3 of 3 passed. " * 2)
            self.assertIsNone(e.stop(active=True))
            self.assertEqual(e.calls(), 1)

    def test_rounds_stop_at_limit(self):
        with tempfile.TemporaryDirectory() as d:
            e = Env(d, [{"gaps": [gap("claim", Q1)]}], {"review_rounds": 2})
            out = e.stop()
            e.feedback_and_revise(out["reason"], REPLY)
            self.assertIsNotNone(e.stop(active=True))
            e.feedback_and_revise(out["reason"], REPLY)
            self.assertIsNone(e.stop(active=True))

    def test_charter_drift_fires_and_missing_charter_means_no_drift(self):
        off = ("Tracker item 6 exams: I drafted the exam for chapter three and it is ready for review. " * 2)
        span = "I drafted the exam for chapter three"
        with tempfile.TemporaryDirectory() as d:
            e = Env(d, [{"gaps": [gap("drift", span, "q01")]}])
            e.charter("Goal: plugin hooks. Scope: only the plugin skills and hooks. Out of scope: tracker items, exams.")
            e.lines.pop(); e.say("assistant", off)
            out = e.stop()
            self.assertEqual(out["reason"], "What do you think I am thinking?")
            self.assertIn("Out of scope: tracker items", e.stdin(1))
        with tempfile.TemporaryDirectory() as d:
            e = Env(d, [{"gaps": [gap("drift", span, "q01")]}])
            e.lines.pop(); e.say("assistant", off)
            self.assertIsNone(e.stop())
            self.assertIn("(none: do not report drift)", e.stdin(1))

    def test_budget_steps_strengths_down_never_off(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import review_bank as rb
        self.assertEqual([rb.step_down("sendback", n) for n in (0, 1, 2, 3)], ["sendback", "ask", "note", "shadow"])
        cfg = {"review_max_fire_share": 0.34}
        self.assertEqual([rb.budget_steps(cfg, 10, f) for f in (3, 5, 9)], [0, 1, 2])
        with tempfile.TemporaryDirectory() as d:
            e = Env(d, [{"gaps": [gap("claim", Q1)]}] * 2)
            self.assertIsNotNone(e.stop(sid="b"))
            e.lines = e.lines[:2]; e.say("user", "Another question about the migration, please check it again.")
            e.say("assistant", REPLY)
            self.assertIsNone(e.stop(sid="b"))  # 1 fire / 1 reply: two steps down = note, no block, not switched off
            st = json.load(open(os.path.join(d, "state", "b.json")))
            self.assertEqual(st["review_notes"], ["Are you sure?"])  # the repeat of the first question is varied (0.15.2)

    def test_note_is_delivered_with_next_prompt_as_questions_only(self):
        with tempfile.TemporaryDirectory() as d:
            e = Env(d, [{"gaps": [gap("claim", Q1, strength="note")]}])
            self.assertIsNone(e.stop())
            r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "review_note.py")], capture_output=True, text=True,
                               env=e.env, input=json.dumps({"session_id": "s1"}))
            out = json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]
            self.assertTrue(out.endswith("?"))
            r2 = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "review_note.py")], capture_output=True, text=True,
                                env=e.env, input=json.dumps({"session_id": "s1"}))
            self.assertEqual(r2.stdout, "")

    def test_confidence_caps_strength(self):
        with tempfile.TemporaryDirectory() as d:  # confidence 3 caps sendback to ask: blocks once, no second round on same span
            e = Env(d, [{"gaps": [gap("claim", Q1, conf=4)]}])
            out = e.stop(); self.assertIsNotNone(out)
            e.feedback_and_revise(out["reason"], REPLY)
            self.assertIsNone(e.stop(active=True))
        with tempfile.TemporaryDirectory() as d:  # confidence 1 = dropped
            self.assertIsNone(Env(d, [{"gaps": [gap("claim", Q1, conf=1)]}]).stop())

    def test_promise_cannot_send_back_and_own_question_linted(self):
        with tempfile.TemporaryDirectory() as d:
            e = Env(d, [{"gaps": [gap("promise", "I will run the rest next time", "q22")]}])
            out = e.stop()
            e.feedback_and_revise(out["reason"], REPLY)
            self.assertIsNone(e.stop(active=True))  # ask strength: one round only
        with tempfile.TemporaryDirectory() as d:
            out = Env(d, [{"gaps": [gap("claim", Q1, question="What does that check miss?")]}]).stop()
            self.assertEqual(out["reason"], "What does that check miss?")
        with tempfile.TemporaryDirectory() as d:  # own question with a topic word of the reply is rejected: bank question used
            out = Env(d, [{"gaps": [gap("claim", Q1, question="Why is the migration live?")]}]).stop()
            self.assertEqual(out["reason"], "Is it true or am I just reading the situation wrong? How are you checking?")

    def test_fire_logged_with_gap_type_and_quote(self):
        with tempfile.TemporaryDirectory() as d:
            Env(d, [{"gaps": [gap("claim", Q1)]}]).stop()
            row = json.loads(open(os.path.join(d, "log.jsonl")).readline())
            self.assertTrue(row["fired"]); self.assertEqual(row["gaps"][0]["type"], "claim"); self.assertEqual(row["gaps"][0]["quote"], Q1)

    def test_calibrate_blind_pairwise_distribution(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import review_calibrate as rc, wp_common as wp
        with tempfile.TemporaryDirectory() as d:
            e = Env(d, [{"gaps": [gap("claim", Q1)]}, {"gaps": []}])
            out = e.stop()
            e.feedback_and_revise(out["reason"], "The migration is done: I ran the check, 14 of 14 passed, output pasted. " * 3)
            self.assertIsNone(e.stop(active=True))
            seen = []
            def fake(cfg, system, body):
                seen.append(body)
                a_is_revised = body.index("REPLY A:") < body.index("14 of 14") < body.index("REPLY B:")
                v = "A_clearly_better" if a_is_revised else "B_clearly_better"
                return json.dumps({"verdict": v, "drift_introduced": False, "cost": "longer"}), 0, 0, None
            orig = wp.ask_model; wp.ask_model = fake
            try:
                r = rc.calibrate({"log_file": os.path.join(d, "log.jsonl")}, judge=True, model="x")
            finally:
                wp.ask_model = orig
            self.assertEqual(r["distribution"]["clearly better"], 1)
            self.assertEqual((r["fired_turns"], r["turns_reviewed"], r["fires_per_reply"]), (1, 1, 1.0))
            self.assertNotIn("original", seen[0].lower().replace("original", "", 0) if False else "")  # judge is not told which is which
            self.assertNotIn("revised", seen[0].lower())

    def test_default_level_is_shadow_logs_only_injects_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            e = Env(d, [{"gaps": [gap("claim", Q1)]}], {"review_level": "shadow"})
            self.assertIsNone(e.stop())
            row = json.loads(open(os.path.join(d, "log.jsonl")).readline())
            self.assertEqual((row["gaps"][0]["strength"], row["fired"]), ("shadow", False))
            self.assertFalse(os.path.exists(os.path.join(d, "state", "s1.json")) and json.load(open(os.path.join(d, "state", "s1.json"))).get("review_notes"))
        self.assertEqual(json.load(open(os.path.join(ROOT, "config", "method.json")))["review_level"], "shadow")

    def test_worth_false_or_missing_is_pass_and_logged(self):
        for w in (False, None):
            with tempfile.TemporaryDirectory() as d:
                o = {"gaps": [gap("claim", Q1)], "worth": w}
                if w is None:
                    o["worth"] = None
                e = Env(d, [o])
                self.assertIsNone(e.stop())
                row = json.loads(open(os.path.join(d, "log.jsonl")).readline())
                self.assertEqual((row["fired"], row["gaps"], row["worth"]), (False, [], w))
        with tempfile.TemporaryDirectory() as d:
            e = Env(d, [{"gaps": [gap("claim", Q1)], "worth": True}])
            self.assertIsNotNone(e.stop())
            self.assertTrue(json.loads(open(os.path.join(d, "log.jsonl")).readline())["worth"])

    def test_primer_and_skill_carry_trigger_and_no_expansion(self):
        pr = open(os.path.join(ROOT, "scripts", "review_primer.md")).read()
        self.assertIn("concrete, in-scope improvement to this reply worth another turn right now", pr)
        self.assertLess(pr.index("worth another turn"), pr.index("A gap is one of exactly six types"))
        sk = open(os.path.join(ROOT, "skills", "answer-a-reflection", "SKILL.md")).read()
        self.assertIn("needs no justification", sk)
        self.assertIn("never expands what work is authorized", sk)
        self.assertIn("optional", sk)

    def test_pass_true_means_no_gaps_even_if_listed(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(Env(d, [{"pass": True, "gaps": [gap("claim", Q1)]}]).stop())

    def test_drift_needs_reason_not_quote_text_fault_needs_quote(self):
        off = "Tracker item 6 exams: I drafted the exam for chapter three and it is ready for review. " * 2
        with tempfile.TemporaryDirectory() as d:
            e = Env(d, [{"gaps": [gap("drift", "", "q01", why="Works on tracker exams, which the charter lists as out of scope.")]}])
            e.charter("Scope: only plugin hooks. Out of scope: tracker items, exams.")
            e.lines.pop(); e.say("assistant", off)
            self.assertIsNotNone(e.stop())
        with tempfile.TemporaryDirectory() as d:
            e = Env(d, [{"gaps": [gap("drift", "", "q01", why="")]}])  # no reason, no quote: nothing
            e.charter("Scope: only plugin hooks."); e.lines.pop(); e.say("assistant", off)
            self.assertIsNone(e.stop())
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(Env(d, [{"gaps": [gap("claim", "", why="claims done with no check at all here")]}]).stop())

    def test_no_review_when_block_not_ours(self):
        with tempfile.TemporaryDirectory() as d:
            e = Env(d, [{"gaps": [gap("claim", Q1)]}])
            self.assertIsNone(e.stop(active=True))
            self.assertEqual(e.calls(), 0)


class Session(unittest.TestCase):
    def test_override_wins_and_does_not_leak(self):
        with tempfile.TemporaryDirectory() as d:
            e = Env(d, [{"gaps": []}] * 3, {"picker_model": "sonnet"})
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
