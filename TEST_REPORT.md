# Test report

| Environment | Command or check | Result |
|---|---|---|
| Linux x86_64, Python 3.12.16 | Install wheel via pip, run installed-package unit suite | 13 passed |
| Linux x86_64, Python 3.13.5 | `python3.13 scripts/check.py` | 13 passed |
| Linux x86_64, Python 3.12.16 | Installed CLI demo twice using one on-disk database | Same ID, revision and data across the two processes |
| Linux x86_64, Python 3.12.16 | Labeled keyword retrieval benchmark | Three of three expected memories ranked first |

Tests use temporary on-disk SQLite databases. They cover migration, CRUD,
seed replay, concurrency, expiry, namespace isolation and deletion of
revisions and ingestion keys. Windows ARM64, Docker, GitHub Actions and
coverage measurement were outside the tests run here.
