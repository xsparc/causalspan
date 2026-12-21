# Implementation roadmap

## CS-001: local tracing and replay foundation

Initial project creation authorized by the maintainer on 2026-11-17.
Acceptance: instrument a synthetic agent with nested model/tool spans; read the
result as OTLP JSON; inspect parentage and token usage; generate a safe HTML
timeline; compare two runs; evaluate a token/error threshold; replay captured
tool results without calling a live tool; reject mismatches and malformed input.
Provide installation instructions, tests, CI, a license, and maintenance guidance.

Expected paths: `src/`, `tests/`, `examples/`, `scripts/`, `docs/`, `.github/`,
and root package/community files. Validate with pytest, Ruff, wheel installation,
the offline demo and CLI, and static plus dated strict governance checks.

## CS-005: replay ordering on coarse clocks

Initial GitHub CI exposed tied timestamps on Windows/Python 3.11. Preserve explicit
tool invocation order and detect same-trace overlap independently of clock
resolution. Reject ambiguous external recordings. Acceptance: deterministic tied
timestamp, nested-parent, concurrent-sibling, and invalid-metadata regressions pass,
followed by the four-platform/version CI matrix. Merge remains a maintainer action.

The [counts-gate reconciliation](../governance/counts-gate-reconciliation.md)
adds tied starts with unequal end times and integrates the outstanding saved
counts gates with the v1 envelope.

## Future slices

- CS-002 external OTLP compatibility is implemented below; further semantic-convention migrations remain proposed.
- CS-003: MCP and A2A context propagation adapters with protocol-specific tests.
- CS-004: asynchronous tool wrappers, richer comparison alignment, and evaluation
  datasets after the core API has user feedback.

These are proposed directions. Review scope and evidence before implementation.
No release, deployment, paid provider call, or merge is authorized by this roadmap.

## CS-002: Otlp compatibility (2026-11-18)

Implemented `docs/architecture/decisions/0002-otlp-compatibility.md`. Workflow: `docs/otlp-compatibility.md`.
Evidence: `docs/governance/otlp-compatibility-validation.md`. Next five tasks: `docs/next-milestone.md`.

## CS-006: Event link groups (2026-12-06)

Decision: `docs/architecture/decisions/0003-event-link-groups.md`. Usage and limitations: `docs/event-link-groups.md`.
Evidence: `docs/governance/event-link-groups-validation.md`. Next five planned tasks: `docs/next-milestone.md`.

## CS-007: Version counts reports and inspect event/link counts

Add `inspect --counts-only --counts-version 1`, `counts-schema`, and `counts-check`. The closed v1 envelope contains the unchanged nine counters and the fixed observed-counts interpretation. Compare legacy, versioned or mixed reports with the existing delta output. Add separate `inspect --evidence-counts` output for event/link entries and their nested dropped-attribute totals.

Acceptance: Legacy defaults and delta output stay unchanged. Reject duplicate/unknown members, unsupported claims, incorrect types, inconsistent token totals and impossible span counters. Count external and repeated links as entries without affecting parent/token metrics. Reduced outputs reject grouping; selecting a counts version requires counts-only mode.

Design: `docs/architecture/decisions/0004-versioned-counts.md`. Evidence: `docs/governance/versioned-counts-validation.md`.

## Record awaited tool calls

`await tracer.call_tool_async(name, function, arguments)` keeps the tool span open until the awaitable returns, raises, or is cancelled. See [verification](../../tests/test_async_tools.py).

## Offline self-time attribution

A single selected trace uses sorted, parent-clipped direct-child intervals
to avoid double counting concurrent operations. See the CLI example in the
README and overlap, orphan and clock-skew cases in `tests/test_self_time.py`.

## Offline tool capacity projection

Compare fixed-arrival schedules using synthetic overlap and equal-time fixtures.
The 21 December review checked the local evidence links across seven requirements
and added the projection tests to the trace workflow. No exporter change.
