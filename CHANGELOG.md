# Changelog

## Unreleased

- A datetime that leaves the supported range after conversion to UTC is a validation error (HTTP 400) instead of a crash (HTTP 500).
- Installation steps no longer point at a wheel that is absent from the GitHub repository. Launcher line endings are normalized.

## 0.3.0 development build

- Indexed hybrid and vector retrieval, added validity filtering to all five search modes and exposed as-of search through the CLI, Python SDK and HTTP API.
- Rechecked offline upgrades and both evaluation splits.

## 0.2.0 development build

- Trained concept embeddings, hybrid retrieval, category classification, validity intervals, conflict-aware facts, graph edges and scoped HTTP API.
- Added reproducible training, held-out evaluation and source distributions.

## 0.1.0

- Added the first runnable SMRITI implementation, with a command-line
  interface, Python SDK, sample inputs, and a VS Code debug configuration.
