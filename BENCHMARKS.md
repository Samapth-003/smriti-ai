# Reproducible evaluation

## Held-out memory retrieval

24 documents, 32 queries, one labeled relevant record per query. Each mode runs through the SQLite SDK.

| Mode | Top 1 | Recall@5 | Precision@5 | MRR@5 | nDCG@5 | Median ms |
|---|---:|---:|---:|---:|---:|---:|
| keyword | 10/32 | 68.8% | 13.8% | 0.471 | 0.526 | 0.312 |
| vector | 30/32 | 100.0% | 20.0% | 0.969 | 0.977 | 0.583 |
| hybrid | 30/32 | 100.0% | 20.0% | 0.969 | 0.977 | 0.571 |
| rrf | 30/32 | 100.0% | 20.0% | 0.964 | 0.973 | 0.582 |
| rerank | 30/32 | 100.0% | 20.0% | 0.969 | 0.977 | 0.630 |

The metric uses a fixed denominator of five for Precision@5. With one labeled relevant record per query, 20% is its ceiling. Hybrid and vector-only ranked the same number of correct records first. The labeled data offer no evidence that metadata reranking improves on hybrid. The keyword baseline uses the original SDK word cosine. The hybrid lexical component additionally normalizes simple plurals and common words.

On six separately authored dated claims, the system returned the exact value set for 12/12 as-of queries. It flagged 3/3 conflicting intervals with zero false positives. This measures explicit overlapping interval logic. The independent keyword smoke benchmark has only five memories and three queries.

`benchmarks/resource_results.json` measures database size and full-scan latency over 100, 500 and 1,000 generated records. Each size uses the median of 15 local queries. Timings depend on the machine and corpus.

## Reproduction

Install the wheel or use the src directory on PYTHONPATH. Run `python benchmarks/model_eval.py`, `python benchmarks/resources.py` and `python benchmarks/temporal.py`. Full query-level outcomes and raw measurements are in the matching JSON files under `benchmarks/`. Training uses the training and development files only. Held-out results were recorded after parameter selection.
