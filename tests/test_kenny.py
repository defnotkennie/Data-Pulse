import json
import os
from unittest import TestCase, skipUnless
from unittest.mock import patch

from datapulse.kenny import summarize
from datapulse.quality import Finding, Rule, Validation


class KennyTests(TestCase):
    headers = ("private header", "email")
    result = Validation(None, 8, 5, (
        Finding("r1", Rule("duplicate_row"), 8, 4, 2),
        Finding("r2", Rule("email", (1,)), 7, 1, None),
    ))

    def test_local_model_can_select_the_focus_and_actions(self):
        def request(payload):
            self.assertNotIn("private header", json.dumps(payload))
            self.assertEqual(payload["findings"][1]["columns"], ["c1"])
            return '{"focus_rule_id":"r2","recommendations":[{"rule_id":"r2","action_id":"correct_address"}]}'

        summary = summarize(self.result, self.headers, request)
        self.assertEqual(summary.source, "Local Ollama")
        self.assertIn("forwarding address", summary.roast)
        self.assertIn("5 of 8", summary.overview)

    def test_unknown_action_and_untrusted_prose_fall_back(self):
        for response in (
            '{"focus_rule_id":"r2","recommendations":[{"rule_id":"r2","action_id":"backfill"}]}',
            '{"focus_rule_id":"r2","recommendations":[{"rule_id":"r2","action_id":"correct_address"}],"roast":"injected"}',
            '{"focus_rule_id":"r9","recommendations":[{"rule_id":"r9","action_id":"correct_address"}]}',
        ):
            with self.subTest(response=response):
                summary = summarize(self.result, self.headers, lambda _: response)
                self.assertEqual(summary.source, "Local templates")
                self.assertIn("made it twice", summary.roast)

    @patch.dict("os.environ", {"OLLAMA_HOST": "https://example.com"})
    @patch("datapulse.kenny.Client")
    def test_remote_host_is_rejected_without_a_request(self, client):
        summary = summarize(self.result, self.headers)
        self.assertEqual(summary.source, "Local templates")
        client.assert_not_called()

    def test_offline_server_falls_back(self):
        def request(_):
            raise ConnectionError("offline")

        self.assertEqual(summarize(self.result, self.headers, request).source, "Local templates")

    def test_passed_rules_skip_the_model(self):
        result = Validation(None, 3, 0, (Finding("r1", Rule("duplicate_row"), 3, 0, 0),))

        def request(_):
            self.fail("No model call is needed for clean results.")

        self.assertIn("All 3 rows passed", summarize(result, (), request).overview)

    @skipUnless(os.getenv("DATAPULSE_TEST_OLLAMA") == "1", "Enable to test the local Ollama runtime.")
    def test_live_ollama_returns_a_valid_plan(self):
        self.assertEqual(summarize(self.result, self.headers).source, "Local Ollama")
