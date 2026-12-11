# Known limitations

- Search scans current records in the selected namespace. PostgreSQL,
  full-text and vector indexes, embeddings and fusion are pending.
- Stored dates record observation, expiration and ingestion. Real-world
  validity intervals, contradiction analysis, knowledge graphs and fact
  consolidation remain future work.
- Local callers control namespaces. Remote authentication, encryption,
  per-agent authorization and public service deployment require further work.
- Expiration hides records immediately at query time. Call `purge` to remove
  the database rows.
- Windows ARM64 execution remains unverified.
