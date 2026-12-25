from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from smriti.schema import MIGRATIONS
import sqlite3
from contextlib import closing
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from smriti import ConflictError, MemoryNotFound, MemoryStore


class MemoryStoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.path = Path(self.temporary.name) / "memory.sqlite3"
        self.store = MemoryStore(self.path)

    def test_record_persists_after_reopen(self):
        memory = self.store.create("alpha", "Original evidence.", source="notice.html", category="episodic")
        reopened = MemoryStore(self.path)
        self.assertEqual(reopened.get("alpha", memory.memory_id), memory)
        self.assertEqual(memory.evidence_status, "unverified")

    def test_initializes_versioned_schema(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], max(MIGRATIONS))

    def test_namespace_is_required_across_read_and_write_paths(self):
        memory = self.store.create("alpha", "River gauge schedule.")
        self.assertEqual(self.store.search("beta", "gauge"), [])
        self.assertEqual(self.store.list("beta"), [])
        for operation in (self.store.get, self.store.history):
            with self.assertRaises(MemoryNotFound):
                operation("beta", memory.memory_id)
        with self.assertRaises(MemoryNotFound):
            self.store.update("beta", memory.memory_id, "Intrusion", expected_version=1)
        self.assertFalse(self.store.delete("beta", memory.memory_id))
        self.assertEqual(self.store.get("alpha", memory.memory_id), memory)

    def test_create_deduplicates_identical_active_content(self):
        initial = self.store.create("alpha", "River gauge schedule.")
        same = self.store.create("alpha", " River gauge schedule. ")
        different_source = self.store.create("alpha", "River gauge schedule.", source="another notice")
        self.assertEqual(initial, same)
        self.assertNotEqual(initial.memory_id, different_source.memory_id)

    def test_idempotent_retry_returns_original_version_after_update(self):
        memory = self.store.create("alpha", "Original", idempotency_key="request-1")
        updated = self.store.update("alpha", memory.memory_id, "Revision", expected_version=1)
        again = self.store.create("alpha", "Original", idempotency_key="request-1")
        self.assertEqual(memory, again)
        self.assertEqual(updated.version, 2)
        with self.assertRaises(ConflictError):
            self.store.create("alpha", "Other", idempotency_key="request-1")
        beta = self.store.create("beta", "Other", idempotency_key="request-1")
        self.assertEqual(beta.namespace, "beta")

    def test_concurrent_retries_store_one_row(self):
        def ingest(_):
            return self.store.create("alpha", "Concurrent request", idempotency_key="request-2").memory_id

        with ThreadPoolExecutor(max_workers=4) as workers:
            ids = list(workers.map(ingest, range(10)))
        self.assertEqual(len(set(ids)), 1)
        self.assertEqual(len(self.store.list("alpha")), 1)

    def test_update_keeps_history_and_rejects_stale_writers(self):
        initial = self.store.create("alpha", "First", source="source-a")
        updated = self.store.update(
            "alpha", initial.memory_id, "Second", expected_version=1,
            source="source-b", observed_at="2026-06-12T09:30:00+05:30",
        )
        self.assertEqual(updated.observed_at, "2026-06-12T04:00:00.000000+00:00")
        self.assertEqual(self.store.history("alpha", initial.memory_id), [initial, updated])
        with self.assertRaises(ConflictError):
            self.store.update("alpha", initial.memory_id, "Stale", expected_version=1)
        self.assertEqual(self.store.search("alpha", "First"), [])

    def test_deletion_removes_revisions_and_ingestion_keys(self):
        record = self.store.create("alpha", "Delete this.", idempotency_key="delete-demo")
        self.store.update("alpha", record.memory_id, "Updated", expected_version=1)
        self.assertTrue(self.store.delete("alpha", record.memory_id))
        with closing(sqlite3.connect(self.path)) as connection, connection:
            for table in ("memories", "revisions", "ingestion_keys"):
                self.assertEqual(connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0], 0)
        self.assertEqual(self.store.search("alpha", "updated"), [])
        self.assertFalse(self.store.delete("alpha", record.memory_id))

    def test_expiry_hides_and_purge_removes_working_records(self):
        expires = datetime.now(timezone.utc) + timedelta(hours=1)
        record = self.store.create(
            "alpha", "Transient work", category="working", expires_at=expires, idempotency_key="working"
        )
        self.assertEqual(self.store.get("alpha", record.memory_id), record)
        future = (expires + timedelta(seconds=1)).isoformat(timespec="microseconds")
        with patch("smriti.store._now", return_value=future):
            self.assertEqual(self.store.list("alpha"), [])
            self.assertEqual(self.store.search("alpha", "Transient"), [])
            with self.assertRaises(MemoryNotFound):
                self.store.history("alpha", record.memory_id)
            self.assertEqual(self.store.purge_expired("beta"), 0)
            self.assertEqual(self.store.purge_expired("alpha"), 1)
        self.assertFalse(self.store.delete("alpha", record.memory_id))

    def test_ranks_relevant_matches_and_filters_by_category(self):
        self.store.create("alpha", "river and hill", category="procedural")
        top = self.store.create("alpha", "River gauge", category="semantic")
        self.store.create("alpha", "unrelated")
        hits = self.store.search("alpha", "river gauge")
        self.assertEqual(hits[0][1], top)
        self.assertGreater(hits[0][0], hits[1][0])
        self.assertEqual(len(hits), 2)
        self.assertEqual(self.store.search("alpha", "river", category="procedural")[0][1].category, "procedural")

    def test_accepts_unicode_words(self):
        record = self.store.create("alpha", "Wasserstand am großen Fluss.")
        self.assertEqual(self.store.search("alpha", "großen")[0][1], record)

    def test_rejects_working_memory_without_retention(self):
        with self.assertRaisesRegex(ValueError, "expiration"):
            self.store.create("alpha", "working context", category="working")

    def test_cli_writes_and_reads_in_separate_processes(self):
        command = [sys.executable, "-m", "smriti", "--db", str(self.path), "--namespace", "cli"]
        added = subprocess.run(
            [*command, "add", "A test memory"], capture_output=True, text=True, check=True,
        )
        memory = json.loads(added.stdout)
        get = subprocess.run(
            [*command, "get", memory["memory_id"]], capture_output=True, text=True, check=True,
        )
        self.assertEqual(json.loads(get.stdout), memory)

    def test_datetimes_outside_the_utc_range_are_rejected(self):
        with TemporaryDirectory() as tmp:
            store = MemoryStore(Path(tmp) / "range.sqlite3")
            for value in ("0001-01-01T00:00:00+05:30", "9999-12-31T23:59:59-05:30"):
                with self.assertRaisesRegex(ValueError, "supported range"):
                    store.create("demo", "A note", observed_at=value)
                with self.assertRaisesRegex(ValueError, "supported range"):
                    store.search("demo", "note", as_of=value)


if __name__ == "__main__":
    unittest.main()
