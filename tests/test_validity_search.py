from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from smriti import MemoryStore
from smriti.retrieval import MODES


class SearchValidityTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "test.db"
        self.store = MemoryStore(self.path)
        self.start = "2023-01-01T00:00:00Z"
        self.boundary = "2024-06-01T00:00:00Z"

    def test_validity_applies_before_top_k_and_context_in_every_mode(self):
        past = self.store.ingest("demo", "Alpine :: CEO = Lee", valid_from=self.start,
                                 valid_until=self.boundary, category="semantic")
        current = self.store.ingest("demo", "Alpine :: CEO = Moe", valid_from=self.boundary,
                                    category="semantic")
        self.store.ingest("demo", "Alpine :: CEO = Zoe", valid_from="2099-01-01T00:00:00Z",
                          category="semantic")
        for method in MODES:
            with self.subTest(method=method):
                hits = self.store.search("demo", "CEO", method=method)
                self.assertEqual([r.memory_id for _, r in hits], [current.memory_id])
                items = self.store.context("demo", "CEO", method=method, as_of=self.start)["items"]
                self.assertEqual([x["memory_id"] for x in items], [past.memory_id])
                boundary_hits = self.store.search("demo", "CEO", method=method, as_of=self.boundary)
                self.assertEqual([r.memory_id for _, r in boundary_hits], [current.memory_id])
        self.assertEqual(self.store.get("demo", past.memory_id), past)

    def test_expired_retention_beats_historical_lookup(self):
        self.store.ingest("demo", "Alpine :: CEO = Lee", valid_from=self.start,
                          expires_at="2090-01-01T00:00:00Z", category="working")
        with patch("smriti.store._now", return_value="2091-01-01T00:00:00.000000+00:00"):
            for method in MODES:
                self.assertEqual(self.store.search("demo", "CEO", as_of=self.start, method=method), [])
            self.assertEqual(self.store.purge_expired("demo"), 1)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM postings").fetchone()[0], 0)

    def test_dated_assertions_are_semantic_by_default(self):
        row = self.store.ingest("demo", "Alpine :: CEO = Current", valid_from=self.start)
        self.assertEqual(row.category, "semantic")
        with self.assertRaises(ValueError):
            self.store.search("demo", "CEO", as_of="2022-12-08")

    def test_v4_database_upgrade_and_transactional_index_lifecycle(self):
        original = self.store.create("demo", "A solar power station", idempotency_key="item")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("DROP TABLE postings")
            db.execute("PRAGMA user_version=4")
        reopened = MemoryStore(self.path)
        self.assertEqual(reopened.search("demo", "electricity", method="hybrid")[0][1], original)
        newer = reopened.update("demo", original.memory_id, "The train arrived", expected_version=1)
        self.assertEqual(reopened.search("demo", "solar", method="hybrid"), [])
        self.assertEqual(reopened.search("demo", "rail", method="hybrid")[0][1], newer)
        self.assertEqual(reopened.create("demo", "A solar power station", idempotency_key="item"), original)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT DISTINCT version FROM postings").fetchall(), [(2,)])
        self.assertTrue(reopened.delete("demo", original.memory_id))
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM postings").fetchone()[0], 0)

    def test_agent_category_and_tenant_filtering(self):
        self.store.create("demo", "procedural backup", category="procedural", agent="one")
        self.store.create("demo", "episodic backup", category="episodic", agent="two")
        self.store.create("other", "secret backup", category="procedural", agent="one")
        for method in MODES:
            rows = self.store.search("demo", "backup", category="procedural", agent="one", method=method)
            self.assertEqual([r.content for _,r in rows], ["procedural backup"])

    def test_index_write_failure_rolls_back_new_revision(self):
        row = self.store.create("demo", "Airport timetable")
        with patch("smriti.store.replace_postings", side_effect=sqlite3.OperationalError("interrupted")):
            with self.assertRaises(sqlite3.OperationalError):
                self.store.update("demo", row.memory_id, "New power supply", expected_version=1)
        self.assertEqual(self.store.history("demo", row.memory_id), [row])
        self.assertEqual(self.store.search("demo","airport",method="hybrid")[0][1], row)
        self.assertEqual(self.store.search("demo","power",method="hybrid"), [])
