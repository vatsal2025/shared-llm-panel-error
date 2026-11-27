import asyncio
import contextlib
import hashlib
import importlib.util
import io
import json
import sqlite3
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE.parent
ROOT = EVIDENCE.parents[2]
ORIGINAL_COLLECTOR = EVIDENCE / "data/execution_history/collect_pilot_main.py"
LIVE_COLLECTOR_HASH = hashlib.sha256((EVIDENCE / "collect.py").read_bytes()).hexdigest()
tempfile.tempdir = str(HERE)
sys.path.insert(0, str(EVIDENCE))

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

collector = load("collect", HERE / "collect_proposed.py")
collector.DATA = EVIDENCE / "data"
collector.HERE = EVIDENCE
collector.ROOT = ROOT
migration = load("migration_proposal", HERE / "migrate_after_main.py")
manifest = json.loads((HERE / "proposal_manifest.json").read_text(encoding="utf-8"))
captured = io.StringIO()

def digest(blob):
    return hashlib.sha256(blob).hexdigest()

def write(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")

class ProposedChecks(unittest.TestCase):
    def test_inconsistent_excess_component_usage_debits_conservatively(self):
        body = {"model": "gpt-5-4", "messages": [], "max_completion_tokens": 8000}
        reserve, cap = collector.reserve_cost(body, "gpt-5-4")
        charge, complete, violation = collector.usage_cost({"usage": {"prompt_tokens": 150, "completion_tokens": 12000, "total_tokens": 12160}}, body, "gpt-5-4", reserve, cap)
        self.assertGreaterEqual(charge, 0.180375)
        self.assertFalse(complete)
        self.assertTrue(violation)

    def test_partial_excess_usage_is_not_hidden_by_missing_total(self):
        body = {"model": "gpt-5-4", "messages": [], "max_completion_tokens": 8000}
        reserve, cap = collector.reserve_cost(body, "gpt-5-4")
        charge, complete, violation = collector.usage_cost({"usage": {"prompt_tokens": 150, "completion_tokens": 12000}}, body, "gpt-5-4", reserve, cap)
        self.assertGreaterEqual(charge, 0.180375)
        self.assertFalse(complete)
        self.assertTrue(violation)

    def test_inconsistent_reasoning_retains_reserve_and_stops(self):
        body = {"model": "gpt-5-4", "messages": [], "max_completion_tokens": 8000}
        reserve, cap = collector.reserve_cost(body, "gpt-5-4")
        usage = {"prompt_tokens": 150, "completion_tokens": 100, "total_tokens": 250, "completion_tokens_details": {"reasoning_tokens": 1000}}
        self.assertEqual(collector.usage_cost({"usage": usage}, body, "gpt-5-4", reserve, cap), (reserve, False, True))
        usage["completion_tokens_details"]["reasoning_tokens"] = 12000
        charge, complete, violation = collector.usage_cost({"usage": usage}, body, "gpt-5-4", reserve, cap)
        self.assertGreaterEqual(charge, 0.180375)
        self.assertFalse(complete)
        self.assertTrue(violation)

    def test_consistent_reasoning_is_not_double_counted(self):
        body = {"model": "gpt-5-4", "messages": [], "max_completion_tokens": 8000}
        reserve, cap = collector.reserve_cost(body, "gpt-5-4")
        usage = {"prompt_tokens": 150, "completion_tokens": 1000, "total_tokens": 1150, "completion_tokens_details": {"reasoning_tokens": 900}}
        self.assertEqual(collector.usage_cost({"usage": usage}, body, "gpt-5-4", reserve, cap), (0.015375, True, False))

    def test_ambiguity_reasons_and_invalid_asserted_quotes_exclude_subset(self):
        import analyze
        with tempfile.TemporaryDirectory(dir=HERE) as directory:
            folder = Path(directory)
            packet = {"packet_id": "p", "passage": "Exact supplied quotation."}
            write(folder / "audit_packets.json", [packet])
            write(folder / "audit_bindings.json", {"p": {"qid": "q", "original_option_indices": [0, 1, 2, 3], "reference_key": "A", "cohort": "harvest"}})
            value = {"packet_id": "p", "ambiguous": False, "ambiguity_reasons": [], "options": {letter: {"label": "entailed" if letter == "A" else "contradicted", "quotes": [packet["passage"]], "rationale": "synthetic"} for letter in "ABCD"}}
            def assess():
                responses = {"audit|p|" + model: {"choices": [{"message": {"content": json.dumps(value)}}]} for model in ("gpt-5-4", "mai-thinking-1")}
                with patch.object(analyze, "DATA", folder):
                    return analyze.source_audit(responses, {}, [{"qid": "q", "camo": "B"}])
            self.assertEqual(assess()["contradicted_camo_harvest_ids"], ["q"])
            value["ambiguity_reasons"] = ["Missing date qualifier."]
            self.assertEqual(assess()["uniquely_supported_harvest_ids"], [])
            value["ambiguity_reasons"] = []
            value["options"]["D"]["quotes"] = ["Invented quotation."]
            self.assertEqual(assess()["uniquely_supported_harvest_ids"], [])

    def fixture(self, root):
        evidence = root / "eval/v2/r9_evidence"
        data = evidence / "data"
        data.mkdir(parents=True)
        (evidence / "collect.py").write_bytes(ORIGINAL_COLLECTOR.read_bytes())
        (evidence / "protocol.md").write_text("synthetic protocol", encoding="utf-8")
        (evidence / "prepare.py").write_text("synthetic preparation", encoding="utf-8")
        (evidence / "source_audit_rules.md").write_bytes((EVIDENCE / "source_audit_rules.md").read_bytes())
        jobs = [{"key": "audit|synthetic|gpt-5-4", "model": "gpt-5-4", "route": "primary", "system": "system", "prompt": "synthetic", "prompt_sha256": digest(b"synthetic"), "max_completion_tokens": 8000}]
        write(data / "audit_requests.json", jobs)
        write(data / "caps.json", {"decisions": {model: {"cap": 8000} for model in collector.PRICE}})
        write(data / "prepared_manifest.json", {"original_inputs": {}, "prepared_files": {"audit_requests.json": digest((data / "audit_requests.json").read_bytes())}, "protocol_sha256": digest((evidence / "protocol.md").read_bytes()), "preparation_code_sha256": digest((evidence / "prepare.py").read_bytes()), "counts": {"pilot": 1, "main": 1, "audit": 1}})
        config = {"collector_sha256": manifest["original_collector_sha256"], "prepared_manifest_sha256": digest((data / "prepared_manifest.json").read_bytes()), "budget_assumed_usd": 100.0, "prices": collector.PRICE, "seconds": collector.SECONDS, "physical_attempts_per_request": 1, "per_model_concurrency": collector.CONCURRENCY}
        ledger = collector.Ledger(data / "collection.sqlite3")
        ledger.set("execution_config", config)
        ledger.set("caps_sha256", digest((data / "caps.json").read_bytes()))
        ledger.set("any_http_response", True)
        for stage in ("pilot", "main"):
            start = time.time() - 10
            ledger.set("start:" + stage, start)
            job = {"key": stage + "|synthetic|gpt-5-4", "model": "gpt-5-4", "route": "primary", "prompt_sha256": digest(b"synthetic")}
            body = {"model": "gpt-5-4", "messages": [], "max_completion_tokens": 8000}
            reserve, cap = collector.reserve_cost(body, "gpt-5-4")
            ledger.admit(job, body, reserve)
            ledger.finish(job, {"synthetic": True}, 200, None, reserve, False)
            write(data / (stage + "_completion.json"), {"stage": stage, "started_at": start, "deadline": start + collector.SECONDS[stage], "finished_at": time.time(), "attempted": 1, "inventory": 1, "not_admitted": 0})
        metadata = {key: json.loads(value) for key, value in ledger.db.execute("SELECT key,value FROM metadata")}
        ledger.db.close()
        return evidence, data, metadata

    def test_migration_preserves_old_state_and_collects_mock_audit(self):
        class Reply:
            status = 200
            async def __aenter__(self):
                return self
            async def __aexit__(self, *args):
                return False
            async def read(self):
                return b'{"choices":[{"message":{"content":"synthetic"}}]}'
        class Session:
            def __init__(self, connector):
                self.connector = connector
            async def __aenter__(self):
                return self
            async def __aexit__(self, *args):
                await self.connector.close()
            def post(self, *args, **kwargs):
                return Reply()
        with tempfile.TemporaryDirectory(dir=HERE) as directory:
            root = Path(directory)
            evidence, data, metadata = self.fixture(root)
            before = (data / "collection.sqlite3").read_bytes()
            self.assertFalse(migration.migrate(root)["applied"])
            result = migration.migrate(root, apply=True)
            self.assertTrue(result["applied"])
            self.assertEqual((data / "execution_history/collection_after_main.sqlite3").read_bytes(), before)
            self.assertEqual((data / "execution_history/collect_pilot_main.py").read_bytes(), ORIGINAL_COLLECTOR.read_bytes())
            ledger = collector.Ledger(data / "collection.sqlite3")
            try:
                with patch.object(collector, "HERE", evidence), patch.object(collector, "ROOT", root), patch.object(collector, "DATA", data), patch.object(collector.aiohttp, "ClientSession", Session), contextlib.redirect_stdout(io.StringIO()):
                    current = {key: json.loads(value) for key, value in ledger.db.execute("SELECT key,value FROM metadata")}
                    collector.verify_stage_code_bindings(current, "audit")
                    with self.assertRaises(ValueError):
                        collector.verify_stage_code_bindings(current, "main")
                    asyncio.run(collector.collect("audit", ledger, {"AZURE_AI_ENDPOINT": "https://invalid.example", "AZURE_AI_KEY": "fake"}))
                self.assertEqual(ledger.db.execute("SELECT COUNT(*) FROM requests WHERE stage='audit'").fetchone()[0], 1)
                for key, value in metadata.items():
                    self.assertEqual(ledger.get(key), value)
                self.assertAlmostEqual(ledger.committed(), 0.39)
            finally:
                ledger.db.close()
            with self.assertRaises(ValueError):
                migration.migrate(root)

    def test_migration_refuses_overlap_and_existing_audit(self):
        with tempfile.TemporaryDirectory(dir=HERE) as directory:
            root = Path(directory)
            evidence, data, _ = self.fixture(root)
            (data / "collection.lock").write_text("synthetic lock", encoding="utf-8")
            with self.assertRaises(ValueError):
                migration.migrate(root)
            with self.assertRaises(FileExistsError):
                migration.migrate(root, apply=True)
            self.assertEqual((data / "collection.lock").read_text(encoding="utf-8"), "synthetic lock")
            (data / "collection.lock").unlink()
            ledger = collector.Ledger(data / "collection.sqlite3")
            ledger.set("start:audit", time.time())
            ledger.db.close()
            with self.assertRaises(ValueError):
                migration.migrate(root)

    def test_circuit_stays_latched_after_inflight_success(self):
        calls = []
        class Reply:
            def __init__(self, index):
                self.index = index
                self.status = 500 if index <= 8 or 17 <= index <= 23 else 200
            async def __aenter__(self):
                await asyncio.sleep(0.001 if self.index <= 8 else 0.025 if 17 <= self.index <= 23 else 0.06)
                return self
            async def __aexit__(self, *args):
                return False
            async def read(self):
                return b'{"choices":[{"message":{"content":"synthetic"}}]}'
        class Session:
            def __init__(self, connector):
                self.connector = connector
            async def __aenter__(self):
                return self
            async def __aexit__(self, *args):
                await self.connector.close()
            def post(self, *args, **kwargs):
                calls.append(time.time())
                return Reply(len(calls))
        with tempfile.TemporaryDirectory(dir=HERE) as directory:
            folder = Path(directory)
            write(folder / "prepared_manifest.json", {})
            write(folder / "audit_requests.json", [{"key": f"audit|mock{i}|gpt-5-4", "model": "gpt-5-4", "route": "primary", "system": "system", "prompt": str(i), "prompt_sha256": str(i), "max_completion_tokens": 8000} for i in range(50)])
            ledger = collector.Ledger(folder / "mock.sqlite3")
            try:
                with patch.object(collector, "DATA", folder), patch.object(collector, "verify_prepared", lambda: {}), patch.object(collector.aiohttp, "ClientSession", Session), contextlib.redirect_stdout(io.StringIO()):
                    asyncio.run(collector.collect("audit", ledger, {"AZURE_AI_ENDPOINT": "https://invalid.example", "AZURE_AI_KEY": "fake"}))
                self.assertEqual(len(calls), 23)
                stop = ledger.get("stop_model:gpt-5-4")
                self.assertIsNotNone(stop)
                trigger_finished = ledger.db.execute("SELECT finished FROM requests WHERE id=?", (stop["trigger_request_id"],)).fetchone()[0]
                self.assertEqual(ledger.db.execute("SELECT COUNT(*) FROM requests WHERE admitted>?", (trigger_finished,)).fetchone()[0], 0)
                self.assertGreater(ledger.db.execute("SELECT COUNT(*) FROM requests WHERE http_status=200 AND finished>?", (trigger_finished,)).fetchone()[0], 0)
            finally:
                ledger.db.close()

with contextlib.redirect_stdout(captured):
    suite = unittest.TestSuite([unittest.defaultTestLoader.loadTestsFromName("test_collect"), unittest.defaultTestLoader.loadTestsFromName("test_analyze"), unittest.defaultTestLoader.loadTestsFromTestCase(ProposedChecks)])
    result = unittest.TextTestRunner(stream=captured, verbosity=2).run(suite)
receipt = {"tests_run": result.testsRun, "failures": len(result.failures), "errors": len(result.errors), "proposed_collector_sha256": digest((HERE / "collect_proposed.py").read_bytes()), "migration_sha256": digest((HERE / "migrate_after_main.py").read_bytes()), "live_collector_unchanged_by_tests": digest((EVIDENCE / "collect.py").read_bytes()) == LIVE_COLLECTOR_HASH, "synthetic_only_no_model_calls": True}
print(json.dumps(receipt, indent=2))
if not result.wasSuccessful():
    print(captured.getvalue())
    raise SystemExit(1)
