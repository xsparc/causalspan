# Version counts reports and inspect event/link counts

Status: accepted
Date: 2026-12-08

## Scope and acceptance

Add `inspect --counts-only --counts-version 1`, `counts-schema`, and `counts-check`. The closed v1 envelope contains the unchanged nine counters and the fixed observed-counts interpretation. Compare legacy, versioned or mixed reports with the existing delta output. Add separate `inspect --evidence-counts` output for event/link entries and their nested dropped-attribute totals.

Legacy defaults and delta output stay unchanged. Reject duplicate/unknown members, unsupported claims, incorrect types, inconsistent token totals and impossible span counters. Count external and repeated links as entries without affecting parent/token metrics. Reduced outputs reject grouping; selecting a counts version requires counts-only mode.

## Rationale and alternative

Retain explicitly versioned aggregate reports and inspect event/link volume without sharing identifiers or payloads. The alternative is manual JSON inspection/extraction, which leaves format mistakes undetected. This bounded extension follows the existing offline workflow without changing runtime, service or storage behavior.

See [the direction brief](../../governance/versioned-counts-direction.json) for current primary-source review. The maintainer requested milestone selection, implementation and a draft PR; merge and release remain separate decisions.

## Limits

Counts are observed aggregates, not authenticated evidence of complete or equivalent workloads. Numeric aggregates can still be sensitive. The schema defines shape; the reader additionally reconciles totals. Event/link counts concern preserved entries, not unique linked spans or missing entries. Nested dropped attributes remain separate from the legacy dropped_items counter.
