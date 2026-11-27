from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import unicodedata
from pathlib import Path


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha(value):
    return hashlib.sha256(value).hexdigest()


def norm(text):
    text = unicodedata.normalize("NFKC", text or "")
    for old, new in (("\u2018", "'"), ("\u2019", "'"), ("\u201c", '"'), ("\u201d", '"'), ("\u2013", "-"), ("\u2014", "-"), ("\u2212", "-")):
        text = text.replace(old, new)
    return re.sub(r"\s+", " ", text).strip()


def tokens(text):
    return re.findall(r"[a-z0-9]+", norm(text).lower())


def panel(votes):
    if len(votes) != 5 or any(v not in (None, "CORRECT", "INCORRECT") for v in votes):
        raise ValueError("Expected five binary or missing verdicts")
    valid = [v for v in votes if v is not None]
    if len(valid) < 4:
        return None
    return sum(v == "CORRECT" for v in valid) > len(valid) / 2


class Queue:
    def __init__(self, path, catalog, edges, missing_policy="recorded"):
        if missing_policy not in ("recorded", "reject", "accept"):
            raise ValueError("Unknown missing-outcome scenario")
        self.missing_policy = missing_policy
        self.catalog = catalog
        self.edges = {qid: set(neighbors) for qid, neighbors in edges.items()}
        self.binding = sha(canonical({"catalog": catalog, "edges": edges, "missing_policy": missing_policy}).encode("utf-8"))
        self.db = sqlite3.connect(path)
        try:
            self.db.execute("PRAGMA foreign_keys=ON")
            self.db.executescript("""
                CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, stream_hash TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS queue (
                    run TEXT NOT NULL REFERENCES runs(id), rank INTEGER NOT NULL,
                    sid TEXT NOT NULL, decision TEXT, PRIMARY KEY(run, rank), UNIQUE(run, sid)
                );
            """)
            row = self.db.execute("SELECT value FROM metadata WHERE key='input_binding'").fetchone()
            if row and row[0] != self.binding:
                raise ValueError("Persistent queue belongs to different inputs")
            with self.db:
                self.db.execute("INSERT OR IGNORE INTO metadata VALUES ('input_binding', ?)", (self.binding,))
        except BaseException:
            self.db.close()
            raise

    def close(self):
        self.db.close()

    def submit(self, run, stream):
        if len(stream) != len(set(stream)) or any(sid not in self.catalog for sid in stream):
            raise ValueError("Submission IDs must be unique and present in the catalog")
        digest = sha(canonical(stream).encode("utf-8"))
        row = self.db.execute("SELECT stream_hash FROM runs WHERE id=?", (run,)).fetchone()
        if row:
            if row[0] != digest:
                raise ValueError("A run cannot be resubmitted with different arrivals")
            return False
        with self.db:
            self.db.execute("INSERT INTO runs VALUES (?, ?)", (run, digest))
            self.db.executemany("INSERT INTO queue VALUES (?, ?, ?, NULL)", [(run, rank, sid) for rank, sid in enumerate(stream)])
        return True

    def process(self, run, limit=None):
        if limit is not None and limit < 1:
            raise ValueError("Processing limit must be positive")
        rows = self.db.execute("SELECT rank, sid, decision FROM queue WHERE run=? ORDER BY rank", (run,)).fetchall()
        if not rows:
            raise ValueError("Unknown or empty run")
        exact_index = {}
        near_index = {}
        updates = []
        pending_seen = False
        for rank, sid, saved in rows:
            item = self.catalog[sid]
            exact = (norm(item["question"]).lower(), norm(item["answer"]).lower())
            decision = {"status": None, "reason": None, "exact": False, "near": False, "decon": False, "blocker": None}
            if exact in exact_index:
                decision.update(status="rejected", reason="exact_duplicate", blocker=exact_index[exact])
            else:
                exact_index[exact] = sid
                decision["exact"] = True
                blockers = [near_index[qid] for qid in self.edges.get(item["qid"], set()) | {item["qid"]} if qid in near_index]
                if blockers:
                    decision.update(status="rejected", reason="near_duplicate", blocker=min(blockers, key=lambda value: value[0])[1])
                else:
                    near_index[item["qid"]] = (rank, sid)
                    decision["near"] = True
                    if item["decon"] is None:
                        decision.update(status="unresolved", reason="benchmark_result_missing")
                    elif not item["decon"]:
                        decision.update(status="rejected", reason="benchmark_overlap")
                    else:
                        decision["decon"] = True
                        accepted = panel(item["votes"])
                        decision["recorded_panel_outcome"] = accepted
                        decision["completion_applied"] = accepted is None and self.missing_policy != "recorded"
                        decision["missing_policy"] = self.missing_policy
                        if decision["completion_applied"]:
                            accepted = self.missing_policy == "accept"
                        decision.update(status="unresolved" if accepted is None else "accepted" if accepted else "rejected", reason="panel_missing" if accepted is None else "panel_completion_accept" if decision["completion_applied"] and accepted else "panel_completion_reject" if decision["completion_applied"] else "panel_accept" if accepted else "panel_reject")
            encoded = canonical(decision)
            if saved is not None:
                if pending_seen or saved != encoded:
                    raise ValueError("Saved decisions are not a valid deterministic prefix")
            else:
                pending_seen = True
                updates.append((encoded, run, rank))
                if limit is not None and len(updates) >= limit:
                    break
        with self.db:
            self.db.executemany("UPDATE queue SET decision=? WHERE run=? AND rank=? AND decision IS NULL", updates)
        return len(updates)

    def decisions(self, run):
        rows = self.db.execute("SELECT rank, sid, decision FROM queue WHERE run=? ORDER BY rank", (run,)).fetchall()
        if not rows or any(row[2] is None for row in rows):
            raise ValueError("Run has pending submissions or does not exist")
        return [{"arrival_rank": rank, "submission_id": sid, **json.loads(decision)} for rank, sid, decision in rows]

    def export(self, run, path, full=False):
        records = []
        for row in self.decisions(run):
            if row["status"] != "accepted":
                continue
            item = self.catalog[row["submission_id"]]
            record = {"submission_id": row["submission_id"], "arrival_rank": row["arrival_rank"], "qid": item["qid"], "submitted": item["submitted"], "record_sha256": sha(canonical(item).encode("utf-8"))}
            if full:
                record["submission"] = item
            records.append(canonical(record))
        content = ("\n".join(records) + ("\n" if records else "")).encode("utf-8")
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and target.read_bytes() != content:
            raise ValueError("Export contents changed for the same run")
        target.write_bytes(content)
        return {"sha256": sha(content), "bytes": len(content), "accepted": len(records)}
