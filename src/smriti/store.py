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

from .schema import migrate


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


CURRENT = """
    SELECT m.memory_id, m.namespace, m.agent, m.category, m.created_at,
           r.content, r.source, r.observed_at, r.expires_at, r.recorded_at, r.version
    FROM memories AS m
    JOIN revisions AS r ON r.memory_id = m.memory_id
"""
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
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds")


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
    def _revision(connection, memory_id, version, payload, recorded_at, fingerprint):
        connection.execute(
            "INSERT INTO revisions VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (memory_id, version, *payload, recorded_at, fingerprint),
        )

    def create(
        self, namespace, content, *, agent="local", category="semantic", source=None,
        observed_at=None, expires_at=None, idempotency_key=None,
    ):
        namespace = _identifier(namespace, "Namespace")
        agent = _identifier(agent, "Agent")
        category = _category(category)
        payload = _prepare(content, source, observed_at, expires_at)
        if category == "working" and payload[3] is None:
            raise ValueError("Working memory requires an expiration datetime.")
        fingerprint = _fingerprint(category, agent, payload)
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
                self._revision(connection, memory_id, 1, payload, now, fingerprint)
                memory = self._get(connection, namespace, memory_id, now)
            else:
                memory = Memory(**dict(existing))
            if idempotency_key is not None:
                connection.execute(
                    "INSERT INTO ingestion_keys VALUES (?, ?, ?, ?, ?)",
                    (namespace, idempotency_key, memory.memory_id, memory.version, fingerprint),
                )
            return memory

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
            self._revision(connection, memory_id, version, payload, now, _fingerprint(current.category, current.agent, payload))
            connection.execute(
                "UPDATE memories SET current_version = ? WHERE namespace = ? AND memory_id = ?",
                (version, namespace, memory_id),
            )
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

    def delete(self, namespace, memory_id):
        _identifier(namespace, "Namespace")
        _identifier(memory_id, "Memory ID")
        with self._session(write=True) as connection:
            action = connection.execute(
                "DELETE FROM memories WHERE namespace = ? AND memory_id = ?", (namespace, memory_id)
            )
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
            return action.rowcount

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

    def search(self, namespace, query, *, category=None, limit=5):
        """Return (cosine score, Memory) pairs ranked over word counts."""
        limit = _max_results(limit)
        terms = _tokens(_nonempty(query, "Query", 1000))
        if not terms:
            raise ValueError("Query must include a searchable word or number.")
        query_norm = sqrt(sum(weight * weight for weight in terms.values()))
        with self._session() as connection:
            sql, parameters = self._active_rows(connection, namespace, category)
            rows = connection.execute(sql, parameters)
            return heapq.nlargest(
                limit,
                self._matching(rows, terms, query_norm),
                key=lambda pair: (pair[0], pair[1].recorded_at, pair[1].memory_id),
            )

    @staticmethod
    def _matching(rows, terms, query_norm):
        for row in rows:
            words = _tokens(row["content"])
            overlap = sum(count * words[word] for word, count in terms.items())
            if overlap:
                norm = sqrt(sum(weight * weight for weight in words.values()))
                yield min(1.0, overlap / (query_norm * norm)), Memory(**dict(row))
