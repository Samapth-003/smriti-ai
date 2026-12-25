# SMRITI AI 0.3.0

SMRITI stores agent memories in SQLite and retrieves them with a locally trained concept model. It preserves dated evidence, labels unresolved contradictions and supports scoped deletion. The base install runs on Python 3.12+.

```powershell
.\run.cmd --namespace research add "Cedar appointed a new chief executive." --source "Board notice"
.\run.cmd --namespace research search "Cedar CEO" --method hybrid
```

The included wheel installs without a compiler, model download, database server or paid API. Installing `.[api]` adds the optional HTTP service.

[Models, dated claims and API](docs/models.md) · [Measured results](BENCHMARKS.md) · [Known issues](KNOWN_ISSUES.md)

## Changes in 0.3.0

Search and context now apply effective dates for structured claims in all five ranking modes. A persistent sparse index speeds up repeated hybrid retrieval. Opening an existing database runs schema migration 5 automatically, including index backfill. Make a backup if you plan to reopen a database with 0.2.0. SQLite with JSON support is required for indexed search.

```powershell
.\run.cmd --namespace research add "Cedar :: CEO = Mira" --valid-from "2025-06-01T00:00:00Z"
.\run.cmd --namespace research search "Cedar CEO" --as-of "2025-07-01T00:00:00Z"
```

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

## Install and evaluation

From the project folder in PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\python.exe scripts/check.py
.\.venv\Scripts\python.exe benchmarks/model_eval.py
```

Run `python scripts/train.py` from this project to refit the included parameters. Reinstall the project or use its source tree after retraining. Use `python scripts/line_profile.py` to reproduce the stdlib line-execution measurement. Model tests check deterministic retraining. The automated results are from Linux x86-64. Windows and ARM64 have separate validation gates.

The downloadable source snapshot is a development build based on `Samapth-003/smriti-ai` at `889c7b27a366d0d18e8e6c552dcb22f1c792717e`. Changes and remaining release gates are tracked in [PROGRESS.md](PROGRESS.md).

The release ZIP also includes `repository.bundle`, with local commits for this development snapshot, and a prebuilt wheel under `dist/`. Neither file is stored in the GitHub repository. With the ZIP, use `git clone -b development-0.3 repository.bundle my-checkout` to open that history, or `python -m pip install --no-index` with the wheel's path to install offline.
