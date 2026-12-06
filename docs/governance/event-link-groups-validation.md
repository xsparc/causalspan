# Validation: event link groups

2026-12-06, local Windows verification.

Full pytest: **91 passed, 3 skipped**. The skips exercise POSIX-only permissions
and filesystem objects on Windows. All 12 new event/link/group tests passed,
including exact collection boundaries, malformed fields, metadata escaping,
parent/token separation and reduced-output rejection. Ruff lint and formatting,
wheel and source distribution builds passed.

Static and dated strict governance (`--as-of 2026-12-06 --strict`) passed.
The project-specific checker is used because the plugin checker validates the
OpenSteward repository identity. Public diff, file scope and whitespace were
reviewed. No live service, deployment, release or merge was performed. Hosted CI
results belong to the draft PR and are not asserted by these local results.

The evidence review covers current index/reference integrity, this implementation
and its documented semantics. Historical runtime reports retain their original
scope and dates; this review is not dependency or runtime recertification.
