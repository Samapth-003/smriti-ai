from dataclasses import asdict
from tempfile import TemporaryDirectory
from pathlib import Path
import json

from smriti import MemoryStore

with TemporaryDirectory() as temporary:
    database = Path(temporary) / "example.sqlite3"
    first = MemoryStore(database)
    memory = first.create("demo", "The east embankment gauge was inspected.", category="episodic")
    reopened = MemoryStore(database)
    print(json.dumps(asdict(reopened.get("demo", memory.memory_id)), indent=2))
