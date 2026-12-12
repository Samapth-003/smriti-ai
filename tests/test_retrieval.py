from pathlib import Path
import sqlite3
from contextlib import closing
from tempfile import TemporaryDirectory
import unittest

from smriti import MemoryStore

class RetrievalTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "db"
        self.store = MemoryStore(self.path)

    def test_paraphrase_without_word_overlap(self):
        self.store.create("tenant", "The power cut disrupted electricity supply.")
        record = self.store.create("tenant", "The chief executive took office.")
        self.assertEqual(self.store.search("tenant", "CEO", method="keyword"), [])
        for mode in ("vector", "hybrid", "rrf"):
            with self.subTest(mode=mode):
                self.assertEqual(self.store.search("tenant", "CEO", method=mode)[0][1], record)

    def test_scope_before_ranking_and_vector_deletion(self):
        row = self.store.create("one", "Central bank borrowing costs")
        self.store.create("two", "The central bank raised the benchmark rate.")
        self.assertEqual(self.store.search("one", "benchmark", agent="other", method="hybrid"), [])
        self.assertTrue(self.store.delete("one", row.memory_id))
        self.assertEqual(self.store.search("one", "benchmark", method="vector"), [])
        with closing(sqlite3.connect(self.path)) as db, db:
            self.assertEqual(db.execute("SELECT count(*) FROM embeddings WHERE memory_id=?", (row.memory_id,)).fetchone()[0], 0)

    def test_migrates_populated_v1_with_embedding_backfill(self):
        row = self.store.create("one", "The managing director took office.")
        with closing(sqlite3.connect(self.path)) as db, db:
            for table in ("postings","embeddings","model_state","claims","audit","annotations"):
                db.execute(f"DROP TABLE {table}")
            db.execute("PRAGMA user_version=1")
        reopened = MemoryStore(self.path)
        self.assertEqual(reopened.search("one", "CEO", method="vector")[0][1], row)

    def test_updated_revision_reranks(self):
        row = self.store.create("one", "The chief executive took office.")
        self.store.update("one", row.memory_id, "The grid operator announced a blackout.", expected_version=1)
        self.assertEqual(self.store.search("one", "CEO", method="vector"), [])
        self.assertEqual(self.store.search("one", "power", method="vector")[0][1].version, 2)

    def test_reranking_reviewed_evidence_and_revision_review(self):
        self.store.create("lab","inspect the gauge",source="draft",importance=0)
        reviewed=self.store.create("lab","inspect the gauge",source="log",importance=1,evidence_status="reviewed")
        self.assertEqual(self.store.search("lab","gauge",method="rerank")[0][1],reviewed)
        revised=self.store.update("lab",reviewed.memory_id,"inspect a new gauge",expected_version=1)
        self.assertEqual((revised.importance,revised.evidence_status),(1,"unverified"))
        with self.assertRaises(ValueError):
            self.store.create("lab","out of bounds",importance=3)

    def test_shipped_rank_model_reproducible(self):
        import importlib.util
        from smriti.retrieval import model
        path=Path(__file__).resolve().parents[1]/"scripts/train.py"
        spec=importlib.util.spec_from_file_location("train",path)
        trainer=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(trainer)
        self.assertEqual(trainer.train(),model())
