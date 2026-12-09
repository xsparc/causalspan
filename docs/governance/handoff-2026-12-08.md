# Next milestone: saved diagnostics and trace review contracts

Status: planned handoff, 2026-12-06. The completed iteration and stale-handoff
reconciliation are recorded in [the milestone archive](governance/handoff-2026-12-06.md).

1. **ToolCapsule: validate saved format diagnostics.** Add a bounded closed reader and offline CLI check for the published diagnostic schema; reject duplicate/unknown fields and unsafe file types, emit validity-only output, and test schema/CLI parity.
2. **SimWeave: validate saved export diagnostics.** Expose the diagnostic reader through an offline CLI with regular-file intake and fixed validity-only output. Test all five stage records, bounded reads and private-value rejection without loading bundles.
3. **CausalSpan: version counts reports.** Add an opt-in versioned counts envelope and closed schema/reader with compatibility fixtures. Preserve existing counts-only and compare-counts defaults and reject inconsistent totals and unsupported claims.
4. **CausalSpan: inspect link/event counts.** Add opt-in per-trace counts of preserved events, links and nested dropped attributes without names, IDs or payloads. Test external links and repeated link references without changing parent or token metrics.
5. **EdgeForge: validate saved verification responses.** Add an offline CLI around the closed reader, with bounded regular-file intake, sanitized diagnostics and validity-only output. Test every scope combination and prove no inference or underlying evidence reads occur.

Recheck merged PRs before implementing: a stale task already completed must be
reconciled with the newest code and PR handoff. EdgeForge remains stacked on
feat/runtime-benchmarks until the foundation merges. These tasks are planned;
merges, deployment and releases remain maintainer actions.
