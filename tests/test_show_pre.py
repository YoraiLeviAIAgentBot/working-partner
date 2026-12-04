"""show_pre: with show_status on, a before-reply hook's additionalContext is also shown to the person as systemMessage."""
import os, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import wp_common as wp


class T(unittest.TestCase):
    def out(self):
        return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": "What are you reacting to?"}}

    def with_cfg(self, cfg, fn):
        orig = wp.load_config
        wp.load_config = lambda: dict(cfg)
        try:
            return fn()
        finally:
            wp.load_config = orig

    def test_shown_when_on(self):
        r = self.with_cfg({"show_status": True, "hooks": {}}, lambda: wp.show_pre(self.out(), {"session_id": "x"}))
        self.assertEqual(r["systemMessage"], "before reply: What are you reacting to?")

    def test_not_shown_when_off_or_other_event(self):
        r = self.with_cfg({"show_status": False, "hooks": {}}, lambda: wp.show_pre(self.out(), {"session_id": "x"}))
        self.assertNotIn("systemMessage", r)
        stop = {"decision": "block", "reason": "q?"}
        self.assertEqual(wp.show_pre(stop, {}), stop)


if __name__ == "__main__":
    unittest.main()
