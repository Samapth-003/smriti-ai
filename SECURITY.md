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

This version trusts local code to select the correct namespace. It offers no
remote authentication layer or database encryption. Deletion affects the
active database; copies, backups and discarded storage are outside the SDK.
