# Verification of 0.3.0

33 tests passed under Python 3.12.16. Python 3.13.5 passed 31 tests and skipped 2 optional HTTP cases in the standard-library environment.

Validity endpoints, claim expiry, rollback during a failed index write, deletion, agent and namespace scope, model replacement and legacy migrations passed. A loopback integration with DRISHTI verified idempotent records and reusable procedure memory.

The 0.2.0 CLI wrote a record with a retry key. After the v5 schema migration, the installed 0.3.0 CLI retrieved it through hybrid search and returned the original ID for a repeated write. The as-of CLI also returned a past CEO claim only within its supplied interval.

The source-line probe measured 665/723 executable line locations (92.0%) on Linux x86-64, CPython 3.12.16. The included script measures CPython bytecode line-table execution in the test runner and non-isolated child processes. The count includes isolated workers in the denominator. This metric measures source-line execution only.

The core package was installed without network access in an isolated virtual environment. Both wheels produced the same evaluation counts as their respective source trees. A native Windows ARM64 run and the hosted CI matrix for the modified build remain pending.

### Previous hosted baseline

The [v0.2.0 GitHub Actions run](https://github.com/Samapth-003/smriti-ai/actions/runs/48855547421) passed the Windows and Linux Python 3.12/3.13 matrix. That run does not validate the v0.3.0 commit or native Windows ARM64, Docker, or live-site behavior.
