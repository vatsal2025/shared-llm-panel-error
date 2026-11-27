import json
import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from collect import DATA, Ledger, collect, encode, parsed_verdict, reserve_cost, usage_cost, verify_prepared


class AccountingTests(unittest.TestCase):
    def body(self, cap=8000):
        return {"model": "gpt-5-4", "messages": [{"role": "user", "content": "question"}], "max_completion_tokens": cap, "temperature": 1.0}

    def test_unknown_usage_retains_maximum_reservation(self):
        body = self.body()
        reserve, input_cap = reserve_cost(body, "gpt-5-4")
        self.assertEqual(usage_cost({}, body, "gpt-5-4", reserve, input_cap), (reserve, False, False))

    def test_complete_usage_releases_only_unused_reservation(self):
        body = self.body()
        reserve, input_cap = reserve_cost(body, "gpt-5-4")
        response = {"usage": {"prompt_tokens": 150, "completion_tokens": 800, "total_tokens": 950}}
        charge, complete, violation = usage_cost(response, body, "gpt-5-4", reserve, input_cap)
        self.assertAlmostEqual(charge, (150 * 2.5 + 800 * 15) / 1e6)
        self.assertTrue(complete)
        self.assertFalse(violation)
        self.assertLess(charge, reserve)

    def test_inconsistent_usage_stops_admission(self):
        body = self.body()
        reserve, input_cap = reserve_cost(body, "gpt-5-4")
        response = {"usage": {"prompt_tokens": 150, "completion_tokens": 800, "total_tokens": 960}}
        self.assertEqual(usage_cost(response, body, "gpt-5-4", reserve, input_cap), (reserve, False, True))

    def test_usage_above_cap_is_charged_and_flags_violation(self):
        body = self.body()
        reserve, input_cap = reserve_cost(body, "gpt-5-4")
        response = {"usage": {"prompt_tokens": 150, "completion_tokens": 12000, "total_tokens": 12150}}
        charge, complete, violation = usage_cost(response, body, "gpt-5-4", reserve, input_cap)
        self.assertTrue(complete and violation)
        self.assertGreater(charge, reserve)

    def test_admission_persists_full_reservation_before_response(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ledger.sqlite3"
            ledger = Ledger(path)
            job = {"key": "pilot|q|p|B|gpt-5-4", "model": "gpt-5-4", "route": "primary", "prompt_sha256": "x"}
            body = self.body()
            reserve, cap = reserve_cost(body, job["model"])
            ledger.admit(job, body, reserve)
            ledger.db.close()
            reopened = Ledger(path)
            try:
                self.assertTrue(reopened.exists(job["key"]))
                self.assertEqual(reopened.committed(), reserve)
                self.assertIsNone(reopened.db.execute("SELECT response_json FROM requests").fetchone()[0])
            finally:
                reopened.db.close()

    def test_terminal_incorrect_verdict_is_not_correct_substring(self):
        self.assertEqual(parsed_verdict("Verdict: CORRECT\nVerdict: INCORRECT"), "INCORRECT")
        self.assertIsNone(parsed_verdict("No final answer"))

    def test_frozen_inventory_and_pairing(self):
        manifest = verify_prepared()
        self.assertEqual(manifest["counts"], {"pilot": 120, "main": 5940, "audit": 636})
        main = json.loads((DATA / "main_requests.json").read_text(encoding="utf-8"))
        pairs = {}
        for job in main:
            key = (job["qid"], job["proposal"], job["model"])
            pairs.setdefault(key, {})[job["condition"]] = job
        self.assertEqual(len(pairs), 2970)
        for pair in pairs.values():
            self.assertEqual(set(pair), {"B", "E"})
            self.assertEqual(pair["B"]["route"], pair["E"]["route"])
            self.assertEqual(pair["B"]["source_sha256"], pair["E"]["source_sha256"])
            self.assertTrue(pair["E"]["prompt"].endswith(pair["B"]["prompt"]))

    def test_audit_payload_does_not_include_private_labels(self):
        jobs = json.loads((DATA / "audit_requests.json").read_text(encoding="utf-8"))
        self.assertEqual(len(jobs), 636)
        for job in jobs:
            packet = json.loads(job["prompt"].split("\n\nPACKET:\n", 1)[1])
            self.assertEqual(set(packet), {"packet_id", "question", "options", "title", "passage"})
            self.assertEqual(set(packet["options"]), set("ABCD"))
            self.assertNotIn("qid", job)

    def mocked_run(self, budget, response, status=200):
        calls = []

        class Reply:
            async def __aenter__(self):
                await asyncio.sleep(0.001)
                self.status = status
                return self

            async def __aexit__(self, *args):
                return False

            async def read(self):
                return encode(response).encode("utf-8")

        class Session:
            def __init__(self, connector):
                self.connector = connector

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                await self.connector.close()

            def post(self, endpoint, data, headers, timeout, allow_redirects):
                calls.append(json.loads(data))
                return Reply()

        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            jobs = [{"key": f"audit|mock{i}|gpt-5-4", "model": "gpt-5-4", "route": "primary", "system": "system", "prompt": str(i), "prompt_sha256": str(i), "max_completion_tokens": 8000} for i in range(40)]
            (folder / "audit_requests.json").write_text(encode(jobs), encoding="utf-8")
            (folder / "prepared_manifest.json").write_text("{}", encoding="utf-8")
            ledger = Ledger(folder / "mock.sqlite3")
            try:
                with patch("collect.DATA", folder), patch("collect.BUDGET", budget), patch("collect.verify_prepared", lambda: {}), patch("collect.aiohttp.ClientSession", Session):
                    asyncio.run(collect("audit", ledger, {"AZURE_AI_ENDPOINT": "https://invalid.example", "AZURE_AI_KEY": "fake"}))
                return calls, ledger.committed(), ledger.get("stop_all"), ledger.db.execute("SELECT COUNT(*) FROM requests").fetchone()[0]
            finally:
                ledger.db.close()

    def test_concurrent_unknown_usage_cannot_exceed_budget(self):
        response = {"choices": [{"message": {"content": "saved"}}]}
        calls, committed, stop, admitted = self.mocked_run(0.26, response)
        self.assertEqual(len(calls), 2)
        self.assertEqual(admitted, 2)
        self.assertLessEqual(committed, 0.26 + 1e-9)
        self.assertIsNotNone(stop)

    def test_waiting_workers_reuse_only_released_budget(self):
        response = {"choices": [{"message": {"content": "saved"}}], "usage": {"prompt_tokens": 100, "completion_tokens": 10, "total_tokens": 110}}
        calls, committed, stop, admitted = self.mocked_run(0.14, response)
        self.assertEqual(len(calls), 26)
        self.assertEqual(admitted, 26)
        self.assertLessEqual(committed, 0.14)
        self.assertEqual(len({call["messages"][1]["content"] for call in calls}), 26)

    def test_provider_failures_are_not_retried(self):
        calls, committed, stop, admitted = self.mocked_run(100, {"error": "rate_limited"}, 429)
        self.assertLessEqual(admitted, 23)
        self.assertEqual(len({call["messages"][1]["content"] for call in calls}), admitted)
        self.assertEqual(len(calls), admitted)


if __name__ == "__main__":
    unittest.main()
