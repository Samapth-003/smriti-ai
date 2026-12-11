# Executed verification

CPython 3.12.16 with API dependencies: 26 passed. CPython 3.13.5 with stdlib only: 25 passed, 1 optional API case skipped.

Tests exercise interleaved retries, delete cascades, scope filters, agent-bound HTTP access, migration from v1, model replacement, revision review status, context budgets and historical boundary dates.

Source line execution: 616/671 (91.8%) on CPython 3.12 x86-64 Linux. The included stdlib measurement counts executed bytecode line locations across the unittest runner and non-isolated Python child processes. Isolated workers are included in the denominator. This measure differs from branch coverage.

Base wheels were built from source and exercised from a clean virtual environment. See `benchmarks/` for evaluation outputs. The configured GitHub Actions matrix and Docker image have not been executed here. ARM64 Windows requires native validation.
