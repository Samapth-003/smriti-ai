"""Persistent, namespace-scoped memory for trusted local Python applications."""

from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import heapq
import json
from math import sqrt
import os
from pathlib import Path
import re
import sqlite3
from uuid import uuid4

from .ingestion import classify, parse_claim
from .claims import normalize_claim
from .schema import migrate
from .retrieval import MODES, embed, fused, model, model_digest, words
from .index import SCORES, query_features, replace_postings


CATEGORIES = ("working", "episodic", "semantic", "procedural")
IDENTIFIER = re.compile(r"[A-Za-z0-9._-]{1,100}")


class MemoryNotFound(LookupError):
    """The requested memory is absent from the namespace or has expired."""


class ConflictError(ValueError):
    """A write reused a key or targeted a stale memory version."""


@dataclass(frozen=True)
class Memory:
    memory_id: str
    namespace: str
    agent: str
    category: str
    content: str
    source: str | None
    observed_at: str | None
    expires_at: str | None
    created_at: str
    recorded_at: str
    version: int
    evidence_status: str = "unverified"
    importance: float = 0.5


RECORD_COLUMNS = """
           m.memory_id, m.namespace, m.agent, m.category, m.created_at,
           r.content, r.source, r.observed_at, r.expires_at, r.recorded_at, r.version,
           COALESCE(a.importance,0.5) AS importance, COALESCE(a.evidence_status,'unverified') AS evidence_status
"""
RECORD_JOINS = """
    FROM memories AS m
    JOIN revisions AS r ON r.memory_id = m.memory_id
    LEFT JOIN annotations a ON a.memory_id=r.memory_id AND a.version=r.version
"""
CURRENT = f"SELECT {RECORD_COLUMNS} {RECORD_JOINS}"
ACTIVE = "m.current_version = r.version AND (r.expires_at IS NULL OR r.expires_at > ?)"
ORDER = "ORDER BY r.recorded_at DESC, m.memory_id"


def _identifier(value, label):
    if not isinstance(value, str) or not IDENTIFIER.fullmatch(value):
        raise ValueError(f"{label} must be 1–100 letters, digits, dots, underscores or hyphens.")
    return value


def _nonempty(value, label, limit):
    if not isinstance(value, str) or not (0 < len(value.strip()) <= limit) or "\x00" in value:
        raise ValueError(f"{label} must be nonempty text up to {limit} characters.")
    return value.strip()


def _now():
    return _time(datetime.now(timezone.utc))


def _time(value):
    if value is None:
        return None
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except ValueError as error:
            raise ValueError("Provide an ISO 8601 datetime with a timezone offset.") from error
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError("Provide a datetime with a timezone offset.")
    try:
        return value.astimezone(timezone.utc).isoformat(timespec="microseconds")
    except OverflowError as error:
        raise ValueError("The datetime is outside the supported range.") from error


def _prepare(content, source, observed_at, expires_at):
    return (
        _nonempty(content, "Content", 20_000),
        _nonempty(source, "Source", 1000) if source is not None else None,
        _time(observed_at),
        _time(expires_at),
    )


def _fingerprint(category, agent, payload):
    serialized = json.dumps((category, agent, payload), ensure_ascii=True)
    return hashlib.sha256(serialized.encode()).hexdigest()


def _category(value):
    if value not in CATEGORIES:
        raise ValueError(f"Category must be one of {', '.join(CATEGORIES)}.")
    return value


def _max_results(limit):
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Limit must be an integer from 1 through 100.")
    return limit


def _tokens(text):
    return Counter(re.findall(r"[^\W_]+", text.casefold()))


class MemoryStore:
    """Each operation takes a namespace. The caller maps users to namespaces."""

    def __init__(self, database):
        self.path = Path(database).expanduser().resolve()
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            descriptor = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(descriptor)
        with self._session(write=True) as connection:
            migrate(connection)
            digest = model_digest()
            active = connection.execute("SELECT digest FROM model_state WHERE id=1").fetchone()
            if active is None or active[0] != digest:
                rows = connection.execute(
                    """SELECT r.memory_id, r.version, r.content, m.namespace, m.current_version
                       FROM revisions r JOIN memories m USING(memory_id)"""
                )
                for row in rows:
                    vector = embed(row["content"])
                    connection.execute(
                        "INSERT OR REPLACE INTO embeddings VALUES (?,?,?)",
                        (row["memory_id"], row["version"], json.dumps(vector)),
                    )
                    if row["version"] == row["current_version"]:
                        replace_postings(connection, row["namespace"], row["memory_id"],
                                         row["version"], row["content"], vector)
                connection.execute("INSERT OR REPLACE INTO model_state VALUES (1,?)",(digest,))

    @contextmanager
    def _session(self, *, write=False):
        connection = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA foreign_keys = ON")
            if write:
                connection.execute("PRAGMA secure_delete = ON")
            connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield connection
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()

    @staticmethod
    def _get(connection, namespace, memory_id, now):
        row = connection.execute(
            f"{CURRENT} WHERE m.namespace = ? AND m.memory_id = ? AND {ACTIVE}",
            (namespace, memory_id, now),
        ).fetchone()
        if row is None:
            raise MemoryNotFound("Memory is unavailable in this namespace.")
        return Memory(**dict(row))

    @staticmethod
    def _revision(connection, namespace, memory_id, version, payload, recorded_at, fingerprint):
        connection.execute(
            "INSERT INTO revisions VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (memory_id, version, *payload, recorded_at, fingerprint),
        )

        vector = embed(payload[0])
        connection.execute("INSERT INTO embeddings VALUES (?, ?, ?)", (memory_id, version, json.dumps(vector)))
        replace_postings(connection, namespace, memory_id, version, payload[0], vector)

    def create(
        self, namespace, content, *, agent="local", category="semantic", source=None,
        observed_at=None, expires_at=None, idempotency_key=None, claim=None, importance=0.5, evidence_status="unverified",
    ):
        namespace = _identifier(namespace, "Namespace")
        agent = _identifier(agent, "Agent")
        if category == "auto":
            category = "semantic" if claim is not None else classify(_nonempty(content, "Content", 20000))
        category = _category(category)
        payload = _prepare(content, source, observed_at, expires_at)
        if category == "working" and payload[3] is None:
            raise ValueError("Working memory requires an expiration datetime.")
        claim = normalize_claim(claim, _nonempty, _time)
        if type(importance) not in (int,float) or not 0<=importance<=1:
            raise ValueError("Importance must be a number from 0 to 1.")
        if evidence_status not in ("unverified","reviewed"):
            raise ValueError("Use unverified or reviewed for evidence status.")
        identifying = (*payload, claim) if claim else payload
        if importance!=0.5 or evidence_status!="unverified":
            identifying = (*identifying,float(importance),evidence_status)
        fingerprint = _fingerprint(category,agent,identifying)
        if idempotency_key is not None:
            _identifier(idempotency_key, "Idempotency key")
        with self._session(write=True) as connection:
            now = _now()
            if idempotency_key is not None:
                prior = connection.execute(
                    "SELECT * FROM ingestion_keys WHERE namespace = ? AND key = ?",
                    (namespace, idempotency_key),
                ).fetchone()
                if prior:
                    if prior["fingerprint"] != fingerprint:
                        raise ConflictError("The idempotency key was previously used with different inputs.")
                    self._get(connection, namespace, prior["memory_id"], now)
                    row = connection.execute(
                        f"{CURRENT} WHERE m.namespace = ? AND m.memory_id = ? AND r.version = ?",
                        (namespace, prior["memory_id"], prior["version"]),
                    ).fetchone()
                    return Memory(**dict(row))

            if payload[3] is not None and payload[3] <= now:
                raise ValueError("Expiration must be in the future.")
            existing = connection.execute(
                f"{CURRENT} WHERE m.namespace = ? AND r.fingerprint = ? AND {ACTIVE} {ORDER} LIMIT 1",
                (namespace, fingerprint, now),
            ).fetchone()
            if existing is None:
                memory_id = str(uuid4())
                connection.execute(
                    "INSERT INTO memories VALUES (?, ?, ?, ?, ?, 1)", (memory_id, namespace, agent, category, now)
                )
                self._revision(connection, namespace, memory_id, 1, payload, now, fingerprint)
                if importance!=0.5 or evidence_status!="unverified":
                    connection.execute("INSERT INTO annotations VALUES (?,1,?,?)",(memory_id,importance,evidence_status))
                if claim:
                    connection.execute("INSERT INTO claims VALUES (?,1,?,?,?,?,?)",(memory_id,*claim))
                self._audit(connection,"created",namespace,memory_id,now)
                memory = self._get(connection, namespace, memory_id, now)
            else:
                memory = Memory(**dict(existing))
            if idempotency_key is not None:
                connection.execute(
                    "INSERT INTO ingestion_keys VALUES (?, ?, ?, ?, ?)",
                    (namespace, idempotency_key, memory.memory_id, memory.version, fingerprint),
                )
            return memory

    def ingest(self, namespace, content, *, valid_from=None, valid_until=None, category="auto", **metadata):
        """Classify content and extract an explicit subject :: relation = value when dated."""
        content = _nonempty(content,"Content",20000)
        claim = parse_claim(content,valid_from,valid_until)
        if (valid_from is not None or valid_until is not None) and claim is None:
            raise ValueError("Dated ingestion requires a subject :: relation = value assertion and valid_from.")
        return self.create(namespace,content,category=category,claim=claim,**metadata)

    def neighbors(self, namespace, subject, *, as_of=None, agent=None, limit=50):
        """Return active outgoing labeled edges, preserving competing claims."""
        _identifier(namespace,"Namespace")
        source = _nonempty(subject,"Subject",300).casefold()
        limit = _max_results(limit)
        instant = _time(as_of) if as_of is not None else _now()
        sql = """SELECT c.subject,c.relation,c.value,c.valid_from,c.valid_until,
                        m.memory_id,r.source,r.version FROM claims c JOIN revisions r USING(memory_id,version)
                 JOIN memories m USING(memory_id) WHERE m.namespace=? AND r.version=m.current_version
                 AND c.subject=? AND c.valid_from<=? AND (c.valid_until IS NULL OR c.valid_until>?)
                 AND (r.expires_at IS NULL OR r.expires_at>?)"""
        params = [namespace,source,instant,instant,_now()]
        if agent is not None:
            sql += " AND m.agent=?"
            params.append(_identifier(agent,"Agent"))
        with self._session() as db:
            return [dict(row) for row in db.execute(sql+" ORDER BY c.relation,c.value,m.memory_id LIMIT ?",(*params,limit))]

    def get(self, namespace, memory_id):
        _identifier(namespace, "Namespace")
        _identifier(memory_id, "Memory ID")
        with self._session() as connection:
            return self._get(connection, namespace, memory_id, _now())

    def update(self, namespace, memory_id, content, *, expected_version, source=None, observed_at=None):
        _identifier(namespace, "Namespace")
        _identifier(memory_id, "Memory ID")
        if type(expected_version) is not int or expected_version < 1:
            raise ValueError("Expected version must be a positive integer.")
        with self._session(write=True) as connection:
            now = _now()
            current = self._get(connection, namespace, memory_id, now)
            if expected_version != current.version:
                raise ConflictError(f"Memory is at version {current.version}.")
            payload = _prepare(content, source, observed_at, current.expires_at)
            existing = (current.content, current.source, current.observed_at, current.expires_at)
            if payload == existing:
                return current
            version = current.version + 1
            attributes = (*payload,current.importance,"unverified") if current.importance!=0.5 else payload
            self._revision(connection,namespace,memory_id,version,payload,now,_fingerprint(current.category,current.agent,attributes))
            if current.importance!=0.5:
                connection.execute("INSERT INTO annotations VALUES (?,?,?,?)",(memory_id,version,current.importance,"unverified"))
            connection.execute(
                "UPDATE memories SET current_version = ? WHERE namespace = ? AND memory_id = ?",
                (version, namespace, memory_id),
            )
            self._audit(connection,"revised",namespace,memory_id,now)
            return self._get(connection, namespace, memory_id, now)

    def history(self, namespace, memory_id):
        _identifier(namespace, "Namespace")
        _identifier(memory_id, "Memory ID")
        with self._session() as connection:
            now = _now()
            self._get(connection, namespace, memory_id, now)
            rows = connection.execute(
                f"{CURRENT} WHERE m.namespace = ? AND m.memory_id = ? ORDER BY r.version",
                (namespace, memory_id),
            )
            return [Memory(**dict(row)) for row in rows]

    def delete(self, namespace, memory_id, *, agent=None):
        _identifier(namespace, "Namespace")
        _identifier(memory_id, "Memory ID")
        with self._session(write=True) as connection:
            sql = "DELETE FROM memories WHERE namespace = ? AND memory_id = ?"
            params = [namespace,memory_id]
            if agent is not None:
                sql += " AND agent = ?"
                params.append(_identifier(agent,"Agent"))
            action = connection.execute(sql,params)
            if action.rowcount:
                self._audit(connection,"deleted",namespace,memory_id,_now())
            return bool(action.rowcount)

    def purge_expired(self, namespace):
        _identifier(namespace, "Namespace")
        with self._session(write=True) as connection:
            action = connection.execute(
                """
                DELETE FROM memories WHERE namespace = ? AND EXISTS (
                    SELECT 1 FROM revisions WHERE revisions.memory_id = memories.memory_id
                    AND revisions.version = memories.current_version AND revisions.expires_at <= ?
                )
                """,
                (namespace, _now()),
            )
            if action.rowcount:
                self._audit(connection,"purged",namespace,None,_now())
            return action.rowcount

    @staticmethod
    def _audit(connection, event, namespace, memory_id, now):
        connection.execute("INSERT INTO audit(event,namespace,record,at) VALUES (?,?,?,?)",
                           (event,namespace,memory_id,now))

    def facts(self, namespace, subject, relation, *, as_of=None, agent=None):
        """Retrieve supported claims active at a real-world time, including competing values."""
        _identifier(namespace,"Namespace")
        subject = _nonempty(subject,"Subject",300).casefold()
        relation = _nonempty(relation,"Relation",300).casefold()
        instant = _time(as_of) if as_of is not None else _now()
        sql = """SELECT c.subject,c.relation,c.value,c.valid_from,c.valid_until,r.source,r.content,
                        r.observed_at,m.memory_id,r.version FROM claims c
                 JOIN revisions r USING(memory_id,version) JOIN memories m USING(memory_id)
                 WHERE m.namespace=? AND m.current_version=r.version
                 AND (r.expires_at IS NULL OR r.expires_at>?)
                 AND c.subject=? AND c.relation=? AND c.valid_from<=?
                 AND (c.valid_until IS NULL OR c.valid_until>?)"""
        params = [namespace,_now(),subject,relation,instant,instant]
        if agent is not None:
            sql += " AND m.agent=?"
            params.append(_identifier(agent,"Agent"))
        with self._session() as connection:
            claims = [dict(row) for row in connection.execute(sql+" ORDER BY c.valid_from,m.memory_id",params)]
        values = {c["value"].casefold() for c in claims}
        status = "unresolved" if len(values)>1 else "reported" if values else "missing"
        return {"as_of":instant,"status":status,"claims":claims}

    def context(self, namespace, query, *, agent=None, limit=5, max_chars=4000,
                method="hybrid", category=None, as_of=None):
        if type(max_chars) is not int or not 1<=max_chars<=20000:
            raise ValueError("Use a context budget of 1 through 20000 characters.")
        items = []
        for score, record in self.search(namespace, query, method=method, agent=agent, limit=limit,
                                         category=category, as_of=as_of):
            content = record.content[:max_chars]
            items.append({"memory_id":record.memory_id,"version":record.version,"source":record.source,
                          "evidence_status":record.evidence_status,"score":score,"text":content})
            max_chars -= len(content)
            if not max_chars:
                break
        return {"schema_version":1,"items":items}

    @staticmethod
    def _active_rows(connection, namespace, category):
        _identifier(namespace, "Namespace")
        sql = f"{CURRENT} WHERE m.namespace = ? AND {ACTIVE}"
        parameters = [namespace, _now()]
        if category is not None:
            sql += " AND m.category = ?"
            parameters.append(_category(category))
        return sql, parameters

    def list(self, namespace, *, category=None, limit=20):
        limit = _max_results(limit)
        with self._session() as connection:
            sql, parameters = self._active_rows(connection, namespace, category)
            rows = connection.execute(f"{sql} {ORDER} LIMIT ?", (*parameters, limit))
            return [Memory(**dict(row)) for row in rows]

    def search(self, namespace, query, *, category=None, limit=5, method="keyword", agent=None, as_of=None):
        """Rank active memories. as_of selects claim validity, never the retention clock."""
        limit = _max_results(limit)
        if method not in MODES:
            raise ValueError(f"Retrieval method must be one of {MODES}.")
        _identifier(namespace, "Namespace")
        query = _nonempty(query, "Query", 1000)
        terms = _tokens(query)
        if not terms:
            raise ValueError("Query must include a searchable word or number.")
        now = _now()
        instant = _time(as_of) if as_of is not None else now
        filters = f"""LEFT JOIN claims c ON c.memory_id=m.memory_id AND c.version=r.version
                     WHERE m.namespace=? AND {ACTIVE}
                     AND (c.memory_id IS NULL OR
                         (c.valid_from <= ? AND (c.valid_until IS NULL OR c.valid_until > ?)))"""
        params = [namespace, now, instant, instant]
        if agent is not None:
            filters += " AND m.agent=?"
            params.append(_identifier(agent, "Agent"))
        if category is not None:
            filters += " AND m.category=?"
            params.append(_category(category))

        with self._session() as connection:
            if method == "keyword":
                rows = connection.execute(CURRENT + filters, params)
                query_norm = sqrt(sum(weight * weight for weight in terms.values()))
                return heapq.nlargest(
                    limit, self._matching(rows, terms, query_norm),
                    key=lambda pair: (pair[0], pair[1].recorded_at, pair[1].memory_id),
                )
            features = query_features(query, method)
            sql = SCORES + f"SELECT s.lexical, s.semantic, {RECORD_COLUMNS} {RECORD_JOINS}"
            sql += " JOIN scores s ON s.memory_id=m.memory_id AND s.version=r.version " + filters
            weights = model()["lexical_weight"]
            bind = [features, namespace, *params]
            if method in {"hybrid", "vector"}:
                weight = weights if method == "hybrid" else 0.0
                # Evidence from several distinct learned terms breaks ties on broad concepts.
                sql += """ ORDER BY (? * s.lexical + ? * s.semantic) DESC,
                           s.support DESC, r.content, m.memory_id LIMIT ?"""
                bind.extend([weight, 1 - weight, limit])

            records, candidates = {}, []
            for row in connection.execute(sql, bind):
                values = dict(row)
                lexical, semantic = values.pop("lexical"), values.pop("semantic")
                record = Memory(**values)
                records[record.memory_id] = record
                candidates.append((record.memory_id, lexical, semantic))
            scores = fused(candidates, "hybrid" if method == "rerank" else method, weights)
            if method in {"hybrid", "vector"}:
                return [(scores[key], record) for key, record in records.items() if scores[key] > 0]
            if method == "rerank":
                scores = self._rerank(scores, records, query)
            selected = heapq.nsmallest(limit, scores, key=lambda k: (-scores[k], records[k].content, k))
            return [(scores[key], records[key]) for key in selected]

    @staticmethod
    def _rerank(scores, records, query):
        """Experimental metadata reranker. Only positive relevance candidates compete."""
        now = datetime.now(timezone.utc)
        recent = bool(set(words(query)) & {"recent","latest","current","today"})
        intent = classify(query)
        output = {}
        for key, relevance in scores.items():
            if relevance<=0:
                continue
            row = records[key]
            age = max(0,(now-datetime.fromisoformat(row.observed_at or row.recorded_at)).days)
            recency = 1/(1+age/30) if recent else 0
            output[key] = (0.80*relevance + 0.07*row.importance + 0.05*(row.evidence_status=="reviewed")
                           + 0.05*recency + 0.03*(row.category==intent))
        return output

    @staticmethod
    def _matching(rows, terms, query_norm):
        for row in rows:
            words = _tokens(row["content"])
            overlap = sum(count * words[word] for word, count in terms.items())
            if overlap:
                norm = sqrt(sum(weight * weight for weight in words.values()))
                yield min(1.0, overlap / (query_norm * norm)), Memory(**dict(row))
