# Memory model, validity and service contract

SMRITI supports trusted local SDK use and token-scoped REST access. Schema v5 stores memory identity, versioned evidence, ingestion keys, per-revision sparse embeddings, a current-revision feature index, structured claims, ranking annotations, model digest and content-free audit events. Opening the database runs migrations and any required vector rebuild in one transaction. Deleting a memory cascades to its claims, embeddings, annotations, revisions and retry keys. The audit retains an operation, scope, ID and timestamp. Backups and storage outside the active database have a separate lifecycle.

## Ranking and training

`scripts/train.py` learns a term-to-concept projection from 64 labeled texts across 16 concepts. Per-concept document counts weight terms, and inverse group frequency discounts vocabulary shared across concepts. A record projects into the resulting sparse concept space. Hybrid retrieval fuses vector cosine and lexical cosine, with its lexical weight selected by MRR on 12 separate development queries and 12 development records. The test corpus has 24 different records and 32 queries. Only one record is labeled relevant per query.

| Method | Scoring |
|---|---|
| keyword | Original Unicode word-count cosine baseline |
| vector | Cosine in the learned concept space |
| hybrid | Development-selected weighted sum of normalized lexical and concept cosine |
| rrf | Reciprocal rank fusion over the two component rankings with tie handling |
| rerank | Experimental heuristic combining hybrid relevance with recency for time-sensitive queries, importance, evidence review status and category intent |

The optional category classifier uses normalized category prototypes fitted from 24 additional labeled memories. The retrieval benchmark measures ranking only. Category accuracy and the generality of the metadata reranker remain unmeasured. The SDK accepts `method="hybrid"` on `search`. Existing calls to `search` retain keyword scoring. CLI and HTTP search default to hybrid. Scores express ranking relevance. The original keyword scorer scans filtered rows. The other modes use an indexed join from sparse query features to current lexical and semantic postings. Hybrid and vector ranking apply the result limit in SQLite. Equal scores favor evidence containing more learned terms, then deterministic content and ID order. Model changes rebuild the projection and index in one transaction. SQLite JSON support is required for indexed queries.

## Facts, claims and context

```python
from smriti import MemoryStore

s = MemoryStore(".data/research.sqlite3")
s.ingest("research", "Cedar :: director = Isha", valid_from="2025-01-01T00:00:00Z",
         valid_until="2025-06-01T00:00:00Z", source="January board record")
s.ingest("research", "Cedar :: director = Mira", valid_from="2025-06-01T00:00:00Z",
         source="June board record")
print(s.facts("research", "Cedar", "director", as_of="2025-02-01T00:00:00Z"))
print(s.neighbors("research", "Cedar"))
print(s.context("research", "Cedar director", max_chars=800))
```

Use the SDK's explicit `claim` dictionary for arbitrary observed text, or `ingest` for the single-valued `subject :: relation = value` format. A knowledge graph edge links that subject, predicate and value to the source revision. Queries use half-open validity intervals. Observation and recording times are independent. Overlapping distinct values return `unresolved`; a single distinct value returns `reported`. A statement and its extracted fact retain the caller's provenance. A text revision withdraws the prior active structured claim. Submit dated claims as separate records to preserve real-world intervals. Historical queries read current evidence records at a specified validity time. A full as-known-at transaction-time query across withdrawn claims is pending.

Working memory requires a future expiry, episodic and semantic memories preserve evidence, and procedural memories can retain workflows. `category="auto"` opts into classification. Reviewed evidence and importance are optional trusted SDK annotations. The REST input does not elevate evidence to reviewed. Context responses return bounded quoted data with source, version and verification status.

## Authenticated v1 API

Create token scopes through environment configuration. Each entry maps a secret token to exactly one namespace and agent. PowerShell example for a loopback service in an activated environment:

```powershell
$token = python -c "import secrets; print(secrets.token_urlsafe(32))"
$bindings = @{}
$bindings[$token] = @("research", "drishti")
$env:SMRITI_BINDINGS = ConvertTo-Json -InputObject $bindings -Compress
$env:SMRITI_DB = ".data/research.sqlite3"
python -m uvicorn smriti.api:create_app --factory --host 127.0.0.1 --port 8012
```

Use the same secret as the DRISHTI memory bridge token. Pass it only in the Authorization bearer header. The server derives scope from that token. The interactive contract is at `/docs`.

| Route | Behavior |
|---|---|
| POST /v1/memories | Create or replay a scoped ingestion, optionally with source, explicit claim and expiry |
| GET /v1/memories/{id} | Read the current active version |
| PATCH /v1/memories/{id} | Revise with content and expected_version |
| DELETE /v1/memories/{id} | Remove the record and dependent rows |
| GET /v1/memories/{id}/history | Read an active record's revision history |
| POST /v1/search | Ranked memory objects and relevance scores |
| POST /v1/facts | Values, validity intervals, sources and conflict status |
| POST /v1/context | Bounded source-linked text for an application |

HTTP 401 indicates missing authentication, 404 an unavailable scoped record, 409 a revision or retry-key conflict, and 400/422 invalid input. Configure TLS at a reverse proxy before external exposure. The supplied setup is local and does not include a public deployment.


## Validity in v0.3

An explicit `as_of` applies to structured claims in SDK search, context and both corresponding POST requests. If omitted, the current time is used. The test is start-inclusive and end-exclusive. Records without structured validity retain their prior search behavior. Retention expiry always uses wall-clock time. `get`, `list` and `history` remain record-management operations. By default dated structured assertions are semantic memories. Explicit category choices still take precedence.

The CLI accepts `--valid-from` and `--valid-until` on `add` with the assertion format shown above. Use `--as-of` on `search`. The precision of historical answers depends on the supplied dates.

## Upgrade

Close older running processes before opening a database with this version. The v5 migration backfills sparse postings in the existing SQLite transaction. The index is replaced with each revision and removed on deletion or purge. A failed write rolls back its evidence and postings together. Older SDK versions reject schema v5, so retain a backup if rollback is required.
