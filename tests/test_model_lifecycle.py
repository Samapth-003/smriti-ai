import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from smriti import MemoryStore

class ModelLifecycleTests(unittest.TestCase):
    def test_model_change_repairs_stored_projection(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"db"
            original=MemoryStore(path).create("n","Chief executive leads the company.")
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("UPDATE embeddings SET vector='{}'")
                db.execute("UPDATE model_state SET digest='different'")
            s=MemoryStore(path)
            self.assertEqual(s.search("n","CEO",method="vector")[0][1],original)

    def test_context_budget_and_explicit_missing_fact(self):
        with TemporaryDirectory() as tmp:
            s=MemoryStore(Path(tmp)/"db")
            s.create("n","River water rose rapidly.")
            item=s.context("n","river",max_chars=5)["items"][0]
            self.assertEqual(item["text"],"River")
            self.assertEqual(s.facts("n","Earth","satellite")["status"],"missing")
