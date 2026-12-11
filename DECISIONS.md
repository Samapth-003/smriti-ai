# Engineering decisions

- Use SQLite for a runnable local milestone with no database service.
- Split identity from revisions so ingestion retries can refer to the
  revision originally returned.
- Use transactions for record creation, revision changes and permanent row
  deletion. Require an expected version to avoid silent overwrites.
- Use word-count cosine similarity as the initial benchmark baseline.
- Use MIT for this source release. Runtime code uses the Python standard
  library. Fixture records were authored for this project.
