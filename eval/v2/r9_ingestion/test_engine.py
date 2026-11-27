import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import Queue, panel


def item(qid, question, answer="one", decon=True, votes=None, wrong=False):
    return {"qid": qid, "question": question, "answer": answer, "submitted": "A", "decon": decon, "votes": ["CORRECT"] * 5 if votes is None else votes, "key_disagrees": wrong}


class QueueTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)
        self.queues = []

    def tearDown(self):
        for queue in self.queues:
            queue.close()
        self.tmp.cleanup()

    def queue(self, catalog, edges):
        queue = Queue(self.path / f"queue{len(self.queues)}.sqlite3", catalog, edges)
        self.queues.append(queue)
        return queue

    def test_four_vote_tie_and_missing_are_distinct(self):
        self.assertIs(panel(["CORRECT", "CORRECT", "INCORRECT", "INCORRECT", None]), False)
        self.assertIsNone(panel(["CORRECT"] * 3 + [None, None]))
        self.assertIs(panel(["CORRECT"] * 3 + ["INCORRECT", None]), True)

    def test_invalid_verdict_is_not_silently_a_rejection(self):
        with self.assertRaises(ValueError):
            panel(["CORRECT"] * 4 + ["UNKNOWN"])

    def test_later_rejected_item_occupies_near_index(self):
        catalog = {"a": item("a", "alpha beta gamma", decon=False), "b": item("b", "alpha beta gamma delta", answer="two")}
        queue = self.queue(catalog, {"a": ["b"], "b": ["a"]})
        queue.submit("r", ["a", "b"])
        queue.process("r")
        self.assertEqual([r["reason"] for r in queue.decisions("r")], ["benchmark_overlap", "near_duplicate"])
        self.assertEqual(queue.decisions("r")[1]["blocker"], "a")

    def test_arrival_order_changes_retention(self):
        catalog = {"a": item("a", "alpha beta gamma", decon=False), "b": item("b", "alpha beta gamma delta", answer="two")}
        queue = self.queue(catalog, {"a": ["b"], "b": ["a"]})
        queue.submit("ab", ["a", "b"])
        queue.submit("ba", ["b", "a"])
        queue.process("ab")
        queue.process("ba")
        self.assertEqual(sum(r["status"] == "accepted" for r in queue.decisions("ab")), 0)
        self.assertEqual(sum(r["status"] == "accepted" for r in queue.decisions("ba")), 1)

    def test_near_rejected_item_still_occupies_exact_index(self):
        catalog = {"a": item("a", "first text"), "b": item("b", "second text", answer="two"), "c": item("c", "second text", answer="two")}
        queue = self.queue(catalog, {"a": ["b"], "b": ["a", "c"], "c": ["b"]})
        queue.submit("r", ["a", "b", "c"])
        queue.process("r")
        self.assertEqual([r["reason"] for r in queue.decisions("r")], ["panel_accept", "near_duplicate", "exact_duplicate"])

    def test_missing_votes_and_benchmark_remain_unresolved(self):
        catalog = {"a": item("a", "first text", votes=[None] * 5), "b": item("b", "second text", decon=None)}
        queue = self.queue(catalog, {})
        queue.submit("r", ["a", "b"])
        queue.process("r")
        self.assertEqual([r["status"] for r in queue.decisions("r")], ["unresolved", "unresolved"])
        exported = queue.export("r", self.path / "empty.jsonl")
        self.assertEqual(exported["accepted"], 0)
        self.assertEqual((self.path / "empty.jsonl").read_bytes(), b"")

    def test_resume_is_idempotent_and_export_matches(self):
        catalog = {str(i): item(str(i), f"question {i}") for i in range(5)}
        queue = self.queue(catalog, {})
        queue.submit("r", list(catalog))
        self.assertEqual(queue.process("r", limit=2), 2)
        with self.assertRaises(ValueError):
            queue.export("r", self.path / "premature.jsonl")
        self.assertEqual(queue.process("r"), 3)
        before = queue.decisions("r")
        first = queue.export("r", self.path / "full.jsonl", full=True)
        self.assertFalse(queue.submit("r", list(catalog)))
        self.assertEqual(queue.process("r"), 0)
        self.assertEqual(before, queue.decisions("r"))
        self.assertEqual(first, queue.export("r", self.path / "full.jsonl", full=True))
        rows = [json.loads(line) for line in (self.path / "full.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual([row["submission"] for row in rows], list(catalog.values()))

    def test_resubmission_cannot_change_arrivals(self):
        queue = self.queue({"a": item("a", "one"), "b": item("b", "two")}, {})
        queue.submit("r", ["a", "b"])
        with self.assertRaises(ValueError):
            queue.submit("r", ["b", "a"])
        with self.assertRaises(ValueError):
            queue.submit("duplicate", ["a", "a"])

    def test_reference_key_flag_does_not_affect_admission(self):
        decisions = []
        for wrong in (False, True):
            queue = self.queue({"a": item("a", "identical", wrong=wrong)}, {})
            queue.submit("r", ["a"])
            queue.process("r")
            decisions.append(queue.decisions("r"))
        self.assertEqual(*decisions)

    def test_initialization_failures_close_sqlite_connection(self):
        for failure, expected in (("binding", ValueError), ("schema", sqlite3.OperationalError)):
            with self.subTest(failure=failure):
                path = self.path / f"{failure}.sqlite3"
                if failure == "binding":
                    queue = Queue(path, {"a": item("a", "first text")}, {})
                    queue.close()
                else:
                    connection = sqlite3.connect(path)
                    connection.execute("CREATE TABLE metadata (incompatible TEXT)")
                    connection.close()
                connection = sqlite3.connect(path)
                try:
                    with patch("engine.sqlite3.connect", return_value=connection):
                        with self.assertRaises(expected):
                            Queue(path, {"b": item("b", "different text")}, {})
                    with self.assertRaises(sqlite3.ProgrammingError):
                        connection.execute("SELECT 1")
                    renamed = self.path / f"{failure}.renamed.sqlite3"
                    path.rename(renamed)
                    renamed.rename(path)
                finally:
                    connection.close()


if __name__ == "__main__":
    unittest.main()
