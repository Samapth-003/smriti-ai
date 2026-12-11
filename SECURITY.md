# Security and privacy

Report issues to a maintainer privately. Omit stored content and credentials
from public reports.

| Threat | Control in 0.1.0 |
|---|---|
| Accidental access across namespaces | Read, update, search, retry, purge and deletion queries include the caller's namespace. |
| Input treated as SQL | Content and identifiers are bound SQLite parameters. |
| Retention and stale index data | Expiry hides records before purge. A delete transaction cascades to revisions and ingestion keys. |
| Direct access to stored data | Store the database under your OS account. New database files on POSIX start with owner-only permissions. On Windows, protect the containing directory with OS access controls. |
| Indirect prompt injection | Stored text is returned as data. The calling AI application must preserve that trust boundary. |

The local SDK trusts callers to select a namespace. The HTTP API binds tokens to a namespace and agent, scopes CRUD and retrieval, and requires a token before serving memory. Revision and retry conflicts are explicit. Source content is stored locally in SQLite under filesystem permissions. No database encryption or public TLS deployment was tested. Configure a TLS reverse proxy and device or volume encryption for a deployed installation. Permanent deletion applies to the active database and its dependent rows, not independent backups. Audit entries retain an opaque record ID without content.
