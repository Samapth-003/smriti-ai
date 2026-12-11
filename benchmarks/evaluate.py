"""Evaluate keyword retrieval on a tiny authored corpus."""

import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from smriti import MemoryStore


DATASET = Path(__file__).resolve().parents[1] / "datasets" / "retrieval.json"


def main():
    fixture = json.loads(DATASET.read_text(encoding="utf-8"))
    with TemporaryDirectory() as temporary:
        store = MemoryStore(Path(temporary) / "benchmark.sqlite3")
        identifiers = {
            view["id"]: store.create("evaluation", view["content"], category=view["category"]).memory_id
            for view in fixture["memories"]
        }

        def lookup(query):
            return [row.memory_id for _, row in store.search("evaluation", query, limit=5)]

        ranks = []
        for query in fixture["queries"]:
            results = lookup(query["text"])
            truth = identifiers[query["expected"]]
            ranks.append(results.index(truth) + 1 if truth in results else 0)

        timings = []
        for _ in range(50):
            for query in fixture["queries"]:
                start = perf_counter()
                lookup(query["text"])
                timings.append((perf_counter() - start) * 1000)

    count = len(ranks)
    return {
        "documents": len(fixture["memories"]),
        "queries": count,
        "recall_at_1": ranks.count(1) / count,
        "recall_at_5": sum(1 for rank in ranks if rank) / count,
        "mrr": sum(1 / rank for rank in ranks if rank) / count,
        "median_ms": round(median(timings), 3),
        "timed_runs": len(timings),
    }


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
