# Version counts reports and inspect event/link counts

Retain explicitly versioned aggregate reports and inspect event/link volume without sharing identifiers or payloads.

```sh
causalspan inspect trace.json --counts-only --counts-version 1
causalspan counts-schema
causalspan counts-check counts-v1.json
causalspan compare-counts counts-legacy.json counts-v1.json
causalspan inspect trace.json --evidence-counts
```

Add `inspect --counts-only --counts-version 1`, `counts-schema`, and `counts-check`. The closed v1 envelope contains the unchanged nine counters and the fixed observed-counts interpretation. Compare legacy, versioned or mixed reports with the existing delta output. Add separate `inspect --evidence-counts` output for event/link entries and their nested dropped-attribute totals.

Exit 0 means the supplied format is valid; invalid or unavailable input exits 2 with no success JSON.

Counts are observed aggregates, not authenticated evidence of complete or equivalent workloads. Numeric aggregates can still be sensitive. The schema defines shape; the reader additionally reconciles totals. Event/link counts concern preserved entries, not unique linked spans or missing entries. Nested dropped attributes remain separate from the legacy dropped_items counter.
