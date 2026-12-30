# Architecture

CausalSpan is a Python library and offline CLI for debugging agent runs. It uses
the OpenTelemetry SDK for context, parentage, span IDs, timing, and status. A local
exporter writes OTLP JSON export requests, one request per line. It does not define
a replacement trace format or require a server.

The first slice provides explicit agent, model, and tool instrumentation; safe
metadata capture; local trace loading; parent-linked timelines; run summaries and
comparison; threshold evaluation; and strict mocked tool replay. Public APIs live
under `src/causalspan/`. Tests use synthetic traces without model providers.

GenAI fields follow the upstream development conventions. Product-specific retry,
policy, and replay metadata use the `causalspan.*` namespace. Model token counts
are recorded on model spans; summaries avoid adding agent-level token totals.

The exporter defaults to an allowlist of metadata and omits tool payloads. Payload
capture requires explicit opt-in, redacts sensitive mapping keys, and is not a
secret detector. Span names and allowed metadata are caller-supplied and can still
contain sensitive information. Captured payloads must be reviewed before sharing.
New exporter files and explicit CLI timeline reports request owner-only access
on POSIX. Existing file permissions are unchanged; Windows access is governed
by the directory and file ACLs.

Replay reads recorded tool arguments and results from OTLP attributes. It matches
calls in recorded order and checks the tool name and exact JSON arguments. The
instrumentation assigns a per-tracer tool sequence and marks same-trace overlap;
replay uses those fields and parentage so coarse clocks cannot reorder calls or
hide nested/concurrent tool execution. External records without sequence metadata
need distinct start times. It has
no live-tool fallback. It is an explicit test double, not deterministic replay of
an entire model or distributed application.

Interval overlap checks run after resolving explicit sequence order. Two calls
may share a start timestamp while only the later call has a measurable duration;
sorting by span ID first would incorrectly reject this sequential recording.

Each local exporter serializes writes within one process. Concurrent processes
must use separate files. Input loading is size-bounded and validates required span
fields, IDs, timestamps, duplicate spans, and parent cycles. Missing parents are
shown as incomplete roots. HTML is escaped and has no scripts or remote assets.

Counts-only reports can be compared or gated without original traces. The gate
uses the same bounded local report reader, rejects impossible span counters, and
returns only selected numeric deltas and fixed failure codes in a versioned
result. Token limits require no recorded missing model usage on either run.
Zero observed drops or missing usage does not prove trace completeness.

Future integrations may attach the exporter to existing SDK providers. Automatic
framework instrumentation, OTLP ingestion servers, distributed MCP/A2A adapters,
model quality judges, live policy enforcement, and hosted services are out of
scope for this slice.

## CS-002: Otlp compatibility (2026-11-18)

Implemented `docs/architecture/decisions/0002-otlp-compatibility.md`. Workflow: `docs/otlp-compatibility.md`.
Evidence: `docs/governance/otlp-compatibility-validation.md`. Next five tasks: `docs/next-milestone.md`.

## CS-006: Event link groups (2026-12-06)

Decision: `docs/architecture/decisions/0003-event-link-groups.md`. Usage and limitations: `docs/event-link-groups.md`.
Evidence: `docs/governance/event-link-groups-validation.md`. Next five planned tasks: `docs/next-milestone.md`.

## Version counts reports and inspect event/link counts

Add `inspect --counts-only --counts-version 1`, `counts-schema`, and `counts-check`. The closed v1 envelope contains the unchanged nine counters and the fixed observed-counts interpretation. Compare legacy, versioned or mixed reports with the existing delta output. Add separate `inspect --evidence-counts` output for event/link entries and their nested dropped-attribute totals.

See `docs/architecture/decisions/0004-versioned-counts.md` for the evidence boundary.

## Record awaited tool calls

`await tracer.call_tool_async(name, function, arguments)` keeps the tool span open until the awaitable returns, raises, or is cancelled. It uses the same payload redaction, sequence numbering, and overlap tracking as `call_tool`. With capture enabled, sequential successful calls and recorded failures can be replayed offline. Overlapping calls remain ambiguous for ordered replay.

## Offline self-time attribution

A single selected trace uses sorted, parent-clipped direct-child intervals
to avoid double counting concurrent operations. See the CLI example in the
README and overlap, orphan and clock-skew cases in `tests/test_self_time.py`.

The optional queue projection schedules positive-duration tool calls by start
time then duration. Each takes the earliest free slot. A heap stores at most
one finish per observed call, regardless of supplied capacity. No calls are
executed and neither span identifiers nor absolute timestamps are emitted.

Minimum-capacity search uses fixed FIFO tie order. Binary search runs
between one and the observed peak (at least one). More slots can only
advance starts under this model. Only aggregate durations and counts leave
the trace reader. No scheduling action or exporter change occurs.
