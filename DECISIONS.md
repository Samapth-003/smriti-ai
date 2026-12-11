# Engineering decisions

- Use SQLite for a runnable local milestone with no database service.
- Split identity from revisions so ingestion retries can refer to the
  revision originally returned.
- Use transactions for record creation, revision changes and permanent row
  deletion. Require an expected version to avoid silent overwrites.
- Use word-count cosine similarity as the initial benchmark baseline.
- Use MIT for this source release. Runtime code uses the Python standard
  library. Fixture records were authored for this project.

## Model development build

Use learned sparse concept vectors for reproducible local CPU inference. Store one projection per revision and backfill in the migration transaction. Select hybrid weights on development data. Constrain automatic claim parsing to an explicit assertion grammar with supplied validity dates. A conflict preserves both source records. The database scan remains appropriate for the measured small namespace sizes.

Retain the existing MIT license for project code, authored fixtures and trained parameters. The core wheel contains project files and uses the Python standard library. Optional dependencies are installed separately. Installed distribution metadata identifies FastAPI and Pydantic as MIT, Uvicorn as BSD-3-Clause and HTTPX as BSD.
