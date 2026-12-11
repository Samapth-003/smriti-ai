"""SQLite schema migrations, applied transactionally on open."""

MIGRATIONS = {
    1: (
        """
        CREATE TABLE memories (
            memory_id TEXT PRIMARY KEY,
            namespace TEXT NOT NULL,
            agent TEXT NOT NULL,
            category TEXT NOT NULL CHECK (category IN ('working','episodic','semantic','procedural')),
            created_at TEXT NOT NULL,
            current_version INTEGER NOT NULL CHECK (current_version > 0),
            UNIQUE (namespace, memory_id)
        )
        """,
        """
        CREATE TABLE revisions (
            memory_id TEXT NOT NULL REFERENCES memories(memory_id) ON DELETE CASCADE,
            version INTEGER NOT NULL CHECK (version > 0),
            content TEXT NOT NULL,
            source TEXT,
            observed_at TEXT,
            expires_at TEXT,
            recorded_at TEXT NOT NULL,
            fingerprint TEXT NOT NULL,
            PRIMARY KEY (memory_id, version)
        )
        """,
        """
        CREATE TABLE ingestion_keys (
            namespace TEXT NOT NULL,
            key TEXT NOT NULL,
            memory_id TEXT NOT NULL,
            version INTEGER NOT NULL,
            fingerprint TEXT NOT NULL,
            PRIMARY KEY (namespace, key),
            FOREIGN KEY (namespace, memory_id) REFERENCES memories(namespace, memory_id) ON DELETE CASCADE,
            FOREIGN KEY (memory_id, version) REFERENCES revisions(memory_id, version) ON DELETE CASCADE
        )
        """,
        "CREATE INDEX ix_memories_namespace ON memories(namespace, agent, category)",
        "CREATE INDEX ix_revisions_fingerprint ON revisions(fingerprint)",
    ),
}


def migrate(connection):
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    if version > len(MIGRATIONS):
        raise ValueError(f"Database schema {version} requires a newer SMRITI version.")
    for next_version in range(version + 1, len(MIGRATIONS) + 1):
        for statement in MIGRATIONS[next_version]:
            connection.execute(statement)
        connection.execute(f"PRAGMA user_version = {next_version}")
