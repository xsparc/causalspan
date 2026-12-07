# Version counts reports and inspect event/link counts: validation

Date: 2026-12-08. Baseline: `3509288de6abdfb92e48c5c8ae3c6a8e7a3eccb0`.

Windows / Python 3.14.5: 108 offline tests passed, 3 POSIX-only tests skipped; Ruff lint and formatting passed. Compatibility tests compared actual legacy and versioned output after removing the source trace. Event/link fixtures cover repeated external references, nested drops and unchanged parent/token metrics.

The implementation/test snapshot digest below binds local results; the PR head
binds the final documentation and code. Independent review and hosted checks are
reported separately and are not implied by local verification.

Scope: Legacy defaults and delta output stay unchanged. Reject duplicate/unknown members, unsupported claims, incorrect types, inconsistent token totals and impossible span counters. Count external and repeated links as entries without affecting parent/token metrics. Reduced outputs reject grouping; selecting a counts version requires counts-only mode.

Limitations: Counts are observed aggregates, not authenticated evidence of complete or equivalent workloads. Numeric aggregates can still be sensitive. The schema defines shape; the reader additionally reconciles totals. Event/link counts concern preserved entries, not unique linked spans or missing entries. Nested dropped attributes remain separate from the legacy dropped_items counter.

Snapshot SHA-256: `6cf2b1aea010f9b6864f33fa29ee05658ad7a61aaf594e9291f2744214844c82`.
Method: sorted relative filenames and canonical LF bytes, each terminated with NUL.
Only platform line endings differ from the local test inputs.
Files: `pyproject.toml`, `schemas/counts-report.schema.json`, `src/causalspan/cli.py`, `src/causalspan/counts_report.py`, `src/causalspan/report.py`, `tests/test_cli.py`, `tests/test_counts_contract.py`, `tests/test_event_link_groups.py`, `uv.lock`.

Static governance and the strict gate dated 2026-12-08 passed.

Wheel and sdist builds using the offline cached build backend passed; installing
the built wheel into an isolated target and exercising its new CLI commands passed.
The initial non-isolated build lacked Hatchling; the isolated offline build resolved it.
