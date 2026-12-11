# SMRITI design and requirements

This section records the 0.1.0 foundation. The current extensions and v1 REST contracts follow in [models.md](models.md).

The first runnable release stores, retrieves, revises and deletes memory
through a trusted local process. An on-disk SQLite database keeps its data
between runs. Namespace constraints are enforced through the SDK.

```mermaid
flowchart TD
    A["CLI or Python SDK"] --> B["Validate namespace and input"]
    B --> C{"Operation"}
    C -->|Write| D["Transaction and revision checks"]
    C -->|Read| E["Namespace and expiry filters"]
    D --> F["SQLite"]
    F --> E
    E --> G["Records or keyword ranking"]
```

| Table | Purpose |
|---|---|
| `memories` | Identity, namespace, agent, category, current revision and initial creation time |
| `revisions` | Content, optional source and observation time, expiration, recording time and exact input fingerprint |
| `ingestion_keys` | Optional client key scoped to a namespace, bound to the original payload and response revision |

The SDK opens short SQLite transactions and enables foreign keys for each
connection. Migration 1 creates tables and indexes inside an immediate
transaction. A database with a newer schema cannot be opened with an older
SDK. The database has no vector index at this stage.

## SDK contract

- `create` takes namespace and content, with an agent, category, source,
  observed time, expiry and idempotency key as optional keyword arguments.
  Matching current records with identical normalized input collapse within
  one namespace. Replaying a key with a different request raises
  `ConflictError`.
- `get` returns the current revision by ID. `list` returns active records
  with an optional category and limit.
- `update` requires the expected current version. It creates a revision,
  keeps the expiration policy and accepts source and observed date for the
  new revision. When the normalized values are unchanged, the current
  revision is returned.
- `history` returns an active record's revisions in ascending order.
  Revision timestamps record when changes entered the database. They
  do not define the real-world validity intervals for facts.
- `search` returns pairs of token cosine score and record. The score measures
  word overlap and is uncalibrated. Search uses current versions and supports
  an optional category. The SDK returns up to 100 results per call.
- `delete` removes a record and cascades to revisions and retry keys.
  `purge_expired` deletes expired records within one namespace. Expired records
  are unavailable to ordinary reads even before purge.

Working memory requires an explicit future expiration. Other categories
allow optional expiration. All date inputs require a timezone offset and
are stored in UTC. The evidence state starts as `unverified`.

## Acceptance for this milestone

- Store and retrieve information across independent invocations.
- Keep revision history and reject stale writes.
- Keep reads, updates, deletions and retries within the named namespace.
- Record one row after concurrent ingestion retries.
- Remove revisions and retries when deleting a record.
