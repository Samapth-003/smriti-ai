# Keyword retrieval fixture benchmark

Install this package, then run `python benchmarks/evaluate.py`. A temporary
database is populated with five synthetic memories. Each of the three queries
has one labeled relevant memory. The fixture is an initial regression baseline.

| Metric | Result |
|---|---:|
| Recall@1 | 1.000 |
| Recall@5 | 1.000 |
| Mean reciprocal rank | 1.000 |
| Median lookup time, 150 runs | 0.152 ms |

These measurements are from Linux x86_64 with Python 3.12.16. The dataset
tests basic keyword matching. Representative recall, vector and hybrid search
comparisons, temporal accuracy and large-corpus measurements are pending.
