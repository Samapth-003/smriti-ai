# Progress

| Area | Verified work | Source |
|---|---|---|
| Persistence | Transactional migration, restart-safe SQLite storage and complete CRUD | `src/smriti/schema.py`, `src/smriti/store.py` |
| Scoped retrieval | Namespace and expiry filtering, categories and lexical cosine scores | `src/smriti/store.py`, `tests/test_memory.py` |
| History and lifecycle | Revision conflicts, retry keys, cascade deletion and purge | `src/smriti/store.py`, `tests/test_memory.py` |
| Execution | Installed CLI, two-process persistence and local VS Code setup | `pyproject.toml`, `run.cmd`, `src/smriti/__main__.py` |

Benchmark and environment limitations appear in [BENCHMARKS.md](BENCHMARKS.md)
and [TEST_REPORT.md](TEST_REPORT.md). The next implementation task is an
embedding adapter with a held-out retrieval suite.
