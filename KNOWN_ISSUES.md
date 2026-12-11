# Known issues and release gates

- Concept training covers 16 hand-labeled topics. The 32 retrieval queries target those domains. Out-of-domain language, independently labeled corpora, published long-memory benchmarks and category classification accuracy remain unmeasured.
- Retrieval scans a filtered namespace. Very large collections, persistent ANN indexes, PostgreSQL/pgvector and multi-host deployments remain open.
- Temporal and contradiction benchmarks use explicit single-valued subject/relation/value triples. Overlapping values remain unresolved. Free-form contradiction reasoning, generalized entity extraction, inferred identity resolution and semantic consolidation require further work.
- Memory histories preserve revision time. The fact query uses current evidence records and their effective intervals. Full historical belief snapshots and automatic supersession are pending.
- Last-access persistence and separate user-configured retention schedules remain open. Run purge to physically remove expired rows. Backups must be handled separately.
- Authentication was exercised locally. Production TLS termination, encryption at rest, Windows ARM64, Docker execution and remote CI remain unverified.
