"""Measure four retrieval modes on unseen records and queries using the real SQLite SDK."""
import json
from math import log2
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from smriti import MemoryStore
from smriti.retrieval import MODES

DATA = Path(__file__).resolve().parents[1]/"datasets"


def run():
    fixture = json.loads((DATA/"rank_test.json").read_text(encoding="utf-8"))
    with TemporaryDirectory() as tmp:
        db = Path(tmp)/"benchmark.db"
        store = MemoryStore(db)
        ids = {store.create("bench",d["content"]).memory_id:d["id"] for d in fixture["documents"]}
        results = {}
        for method in MODES:
            timings, ranks, misses = [], [], []
            for q in fixture["queries"]:
                start = perf_counter()
                hits = store.search("bench",q["text"],method=method,limit=5)
                timings.append((perf_counter()-start)*1000)
                rank = next((i for i,(_,d) in enumerate(hits,1) if ids[d.memory_id] in q["relevant"]),0)
                ranks.append(rank)
                if rank != 1:
                    misses.append({"query":q["text"],"rank":rank})
            n = len(ranks)
            count = sum(bool(r) for r in ranks)
            results[method] = {"queries":n,"hits_at_1":ranks.count(1),"hits_at_5":count,"recall_at_5":count/n,
                               "precision_at_5":count/(5*n),"mrr_at_5":sum(1/r for r in ranks if r)/n,
                               "ndcg_at_5":sum(1/log2(r+1) for r in ranks if r)/n,
                               "median_ms":round(median(timings),3),"non_top1":misses}
        return {"records":len(ids),"db_bytes":db.stat().st_size,"results":results}


if __name__ == "__main__":
    print(json.dumps(run(),indent=2))
