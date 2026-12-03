import os, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.dont_write_bytecode = True
import review_bank as rb

IDS = {q: (q,) for q in ("q04", "q28", "q30", "q16", "q25", "q24", "q18", "q22", "q13")}


class T(unittest.TestCase):
    def test_first_use_kept(self):
        self.assertEqual(rb.diversify("q28", "claim", [], IDS), "q28")

    def test_swaps_a_repeat_of_the_last_two(self):
        self.assertNotEqual(rb.diversify("q28", "claim", ["q28"], IDS), "q28")

    def test_share_cap_over_a_run(self):
        hist, picks = [], []
        for _ in range(30):
            p = rb.diversify("q28", "claim", hist, IDS)
            hist.append(p); picks.append(p)
        self.assertLessEqual(max(picks.count(q) for q in set(picks)) / len(picks), 0.4)

    def test_no_alternative_keeps_pick(self):
        self.assertEqual(rb.diversify("q22", "promise", ["q22", "q13"], {"q22": 1}), "q22")

    def test_skill_rule_present(self):
        t = open(os.path.join(ROOT, "skills", "answer-a-reflection", "SKILL.md")).read()
        self.assertIn("at most 3 lines", t); self.assertIn("Considered:", t); self.assertIn("closing summary", t)


if __name__ == "__main__":
    unittest.main()
