"""Command line entry point for SMRITI."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sqlite3
import sys

from . import CATEGORIES, ConflictError, MemoryNotFound, MemoryStore


def _parser():
    parser = argparse.ArgumentParser(description="Store and retrieve local, persistent AI memories.")
    parser.add_argument("--db", type=Path, default=Path(".data/memory.sqlite3"), help="SQLite database path")
    parser.add_argument("--namespace", default="local", help="Memory namespace")
    commands = parser.add_subparsers(dest="command", required=True)

    add = commands.add_parser("add", help="Store a memory")
    add.add_argument("content")
    add.add_argument("--agent", default="local")
    add.add_argument("--category", choices=(*CATEGORIES,"auto"), default="semantic")
    add.add_argument("--source")
    add.add_argument("--observed-at")
    add.add_argument("--expires-at")
    add.add_argument("--valid-from", help="Start of a subject :: relation = value claim")
    add.add_argument("--valid-until", help="Exclusive end of the claim interval")
    add.add_argument("--key", help="Idempotency key for retry-safe creation")

    for name in ("get", "history", "delete"):
        commands.add_parser(name).add_argument("memory_id")

    update = commands.add_parser("update", help="Create a new revision")
    update.add_argument("memory_id")
    update.add_argument("content")
    update.add_argument("--version", type=int, required=True, help="Current version to replace")
    update.add_argument("--source")
    update.add_argument("--observed-at")

    listing = commands.add_parser("list", help="List active memories")
    search = commands.add_parser("search", help="Rank memories at the requested validity time")
    search.add_argument("query")
    search.add_argument("--method", choices=("keyword","vector","hybrid","rrf","rerank"), default="hybrid")
    search.add_argument("--agent")
    search.add_argument("--as-of", help="Show claims valid at an ISO 8601 time with offset")
    for command, default in ((listing, 20), (search, 5)):
        command.add_argument("--category", choices=CATEGORIES)
        command.add_argument("--limit", type=int, default=default)

    commands.add_parser("purge", help="Delete expired memories and their revisions")
    commands.add_parser("demo", help="Save and retrieve a sample memory")
    return parser


def _run(store, args):
    namespace = args.namespace
    match args.command:
        case "add":
            return asdict(store.ingest(
                namespace, args.content, valid_from=args.valid_from, valid_until=args.valid_until, agent=args.agent, category=args.category, source=args.source,
                observed_at=args.observed_at, expires_at=args.expires_at, idempotency_key=args.key,
            ))
        case "get":
            return asdict(store.get(namespace, args.memory_id))
        case "history":
            return [asdict(record) for record in store.history(namespace, args.memory_id)]
        case "update":
            return asdict(store.update(
                namespace, args.memory_id, args.content, expected_version=args.version, source=args.source,
                observed_at=args.observed_at,
            ))
        case "delete":
            return {"deleted": store.delete(namespace, args.memory_id)}
        case "list":
            return [asdict(record) for record in store.list(namespace, category=args.category, limit=args.limit)]
        case "search":
            return [
                {"score": score, "memory": asdict(record)}
                for score, record in store.search(
                    namespace, args.query, category=args.category, limit=args.limit,
                    method=args.method, agent=args.agent, as_of=args.as_of,
                )
            ]
        case "purge":
            return {"purged": store.purge_expired(namespace)}
        case "demo":
            store.create(
                namespace, "Gauge maintenance is scheduled for the east embankment.",
                category="episodic", source="Bundled sample", idempotency_key="smriti-example-v1",
            )
            return {
                "database": str(store.path),
                "matches": [asdict(record) for _, record in store.search(namespace, "east embankment gauge")],
            }
    raise AssertionError(f"Unhandled command {args.command}")


def main():
    args = _parser().parse_args()
    try:
        output = _run(MemoryStore(args.db), args)
    except (MemoryNotFound, ConflictError, ValueError, sqlite3.Error, OSError) as error:
        print(str(error), file=sys.stderr)
        return 1
    print(json.dumps(output, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
