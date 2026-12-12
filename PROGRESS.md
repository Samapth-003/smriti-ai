# Development build 0.3.0

Indexed hybrid and vector retrieval, added validity filtering to all five search modes and exposed as-of search through the CLI, Python SDK and HTTP API.

The v5 migration rebuilds lexical and concept postings for current revisions. A dated structured assertion defaults to semantic memory. The search and context paths apply claim validity before ranking. Current retention rules still apply to historical queries. The original keyword method remains available.

The main changes are in `src/smriti/index.py`, `schema.py`, `store.py`, `retrieval.py`, `api.py`, `__main__.py`, `scripts/train.py`, `tests/test_validity_search.py` and `tests/test_api.py`.

33 tests passed under Python 3.12.16. Python 3.13.5 passed 31 tests and skipped 2 optional HTTP cases in the standard-library environment.

The 0.2.0 CLI wrote a record with a retry key. After the v5 schema migration, the installed 0.3.0 CLI retrieved it through hybrid search and returned the original ID for a repeated write. The as-of CLI also returned a past CEO claim only within its supplied interval.

Expand the evaluation with independently labeled records containing several plausible matches and profile storage on larger datasets. See [measured results](BENCHMARKS.md) and [open issues](KNOWN_ISSUES.md).
