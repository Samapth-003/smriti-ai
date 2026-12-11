# Development build 0.2.0

Trained concept embeddings, hybrid retrieval, category classification, validity intervals, conflict-aware facts, graph edges and scoped HTTP API.

Training and inference: `scripts/train.py`, `src/smriti/retrieval.py`, `ingestion.py`, `models/`. Storage: `schema.py`, `store.py`, `claims.py`. Service and CLI: `api.py`, `__main__.py`. Evidence: `datasets/`, `tests/`, `benchmarks/`.

CPython 3.12.16 with API dependencies: 26 passed. CPython 3.13.5 with stdlib only: 25 passed, 1 optional API case skipped.

Tests exercise interleaved retries, delete cascades, scope filters, agent-bound HTTP access, migration from v1, model replacement, revision review status, context budgets and historical boundary dates.

Next action: Independent corpus, larger load, Windows ARM64 and hosted CI. See [benchmarks](BENCHMARKS.md) and [open gates](KNOWN_ISSUES.md).
