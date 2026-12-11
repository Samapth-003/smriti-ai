# SMRITI AI

SMRITI 0.1.0 gives local AI tools persistent memory through a Python SDK and CLI.
A SQLite database stores scoped records and revision history. Python 3.12 or
newer is sufficient. No external database or API key is required.

## Run in VS Code

Open this folder, then open a PowerShell terminal.

```powershell
.\run.cmd
py -3 scripts/check.py
```

The demo uses `.data/demo.sqlite3` and namespace `demo`. A normal command uses
`.data/memory.sqlite3` and namespace `local` by default. Pass `--db` and
`--namespace` before the subcommand to select different values.

```powershell
.\run.cmd --namespace research add "Gauge inspection finished today." --category episodic --key gauge-1
.\run.cmd --namespace research search "gauge inspection"
.\run.cmd --namespace research list
.\run.cmd --namespace research get MEMORY_ID
.\run.cmd --namespace research update MEMORY_ID "Gauge inspection finished at noon." --version 1
.\run.cmd --namespace research history MEMORY_ID
.\run.cmd --namespace research delete MEMORY_ID
```

Replace `MEMORY_ID` with the ID printed by `add`. SMRITI creates and migrates
the database on first open. Select **SMRITI sample** for F5 debugging.

For package development, create a virtual environment and select it in VS Code.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe benchmarks/evaluate.py
```

On Linux and macOS use `python3` to create the environment and then use
`.venv/bin/python`. The installed `smriti` command accepts the same arguments as
`python -m smriti`.

## Python SDK

```python
from smriti import MemoryStore

store = MemoryStore(".data/research.sqlite3")
memory = store.create(
    "research",
    "Inspect the river gauge after heavy rain.",
    category="procedural",
    source="project notes",
    idempotency_key="inspection-procedure-1",
)
matches = store.search("research", "river gauge")
assert matches[0][1].memory_id == memory.memory_id
```

See [the memory contract](docs/architecture.md) for revision, expiry and
namespace behavior.

## Docker

```sh
docker build -t smriti-ai .
docker run --rm -v smriti-data:/app/.data smriti-ai
docker run --rm -v smriti-data:/app/.data smriti-ai --db .data/demo.sqlite3 --namespace demo list
```

## Troubleshooting

- If the launcher cannot find Python, confirm `py -3 --version`. Install a
  supported Python and reopen the terminal if needed.
- Start `--db` and `--namespace` arguments before commands such as `search`.
- If another process revised a memory, run `get` and retry using its current
  version. Use a local writable directory for the SQLite database.
