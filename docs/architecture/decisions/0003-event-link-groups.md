# ADR 0003: Event link groups

Status: accepted
Date: 2026-12-06

## Decision and acceptance


External OTLP spans retain at most 1024 events and 1024 links each, within the
existing file and span limits. Events preserve name, attributes, unsigned 64-bit
nanosecond timestamp (absent means zero), and unsigned 32-bit dropped attribute
count. Links preserve normalized nonzero trace/span IDs, trace state string,
attributes, unsigned 32-bit flags and dropped attribute count. Unknown fields
remain ignored for forward compatibility. Trace state is retained as a string,
not interpreted as a complete W3C tracestate grammar or trust assertion.
This reader supports nonzero link contexts only; OTLP metadata-only links with
zero IDs remain outside this supported subset.

Links can refer to other traces or absent spans. They never become parent edges,
participate in parent-cycle detection, fetch data or contribute token counters.
Event timestamps need not lie inside the span interval. Nested dropped attribute
counts are retained; the existing summary dropped_items remains the span-level
counter for compatibility. No link or event payload is added to reduced reports.

`causalspan inspect traces.json --group-by service` adds deterministically sorted
metadata groups with the existing nine numeric counters. `resource` uses the full
resource attributes/schema URL; `scope` uses name/version/attributes/schema URL.
Service grouping distinguishes absent service.name from explicit null or typed
values. A span belongs to exactly one group, and token counting uses the existing
model-span rule. Missing-parent counts are not recomputed inside groups.

`causalspan timeline traces.json --output review.html --group-by scope` adds
escaped metadata labels while retaining parent order. Grouping is incompatible
with --counts-only and --hide-identifiers and is rejected before output creation.
Default inspection and timeline output stay unchanged. Group labels can contain
sensitive metadata: keep them local and review before sharing. HTML escaping
prevents markup execution; it is not redaction.

Acceptance: the contract and negative cases in `tests/test_event_link_groups.py` pass,
existing tests and required lint/build checks pass, and strict governance passes.
Scope excludes live services, releases and changing retained encodings.

Research: `docs/governance/event-link-groups-direction.md`. Verification: `docs/governance/event-link-groups-validation.md`.
