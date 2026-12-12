# Known issues and limitations

- The challenge has 16 queries against 32 records. Five relevant records ranked second or third. First-place performance on this split is 11/16 in both builds. The training corpus has 16 concepts. A larger independently labeled benchmark is pending.
- Sparse indexing uses extra disk space and requires SQLite JSON functions. The v5 migration can take additional time on large stores. Older SDKs reject a database once it has been upgraded. Save a backup if rollback is required.
- Effective dates apply to explicit claims. Unstructured notes have no inferred validity interval. Full transaction-time belief snapshots, general contradiction reasoning and multi-host database operation remain open.
- The active database controls retention. External backups follow their own policies. Public TLS termination, Windows ARM64, Docker and hosted CI for this build remain unverified.
