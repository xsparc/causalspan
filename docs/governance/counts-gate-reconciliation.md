# Counts gates and coarse-clock replay

Baseline: `0d20b0585235781a8edb2f0cd3eeac17bc83f02f` (2026-12-09).
The default-branch Windows/Python 3.11 run failed in
`test_async_results_and_failures_replay_in_order`. Draft #15 also conflicted
with the merged counts envelope. These foundation repairs take priority over
new tracing integrations.

The reconciled gate accepts legacy, versioned and mixed reports, preserving
explicit inclusive token/error/retry limits, missing-usage failure and optional
drop checks. It does not establish workload comparability or authenticate counts.
Replay now resolves valid sequence metadata before checking intervals. Actual
overlap, nested tool calls, incomplete metadata and ambiguous external recordings
remain rejected. No timestamps or recording metadata are rewritten.

OpenTelemetry permits millisecond timestamp precision; distinct nanosecond start
values cannot be assumed. [Tracing API time contract](https://opentelemetry.io/docs/specs/otel/trace/api/#time)

## Verification

On Windows/Python 3.14.5, 2026-12-09:

- `python -m pytest -q`: 115 passed, 3 POSIX-only checks skipped.
- `python -m ruff check .`: passed.
- `python -m ruff format --check .`: 52 files passed.
- `python scripts/check_governance.py`: passed.
- `python scripts/check_governance.py --as-of 2026-12-09 --strict`: passed.
- `uv build --offline --no-python-downloads --python .venv/Scripts/python.exe`:
  source distribution and wheel built. Installed-wheel offline demo passed.

The deterministic regression reverses span-ID ordering for tied starts and
different end times. Its negative control preserves a real overlap. Existing
async cancellation, concurrent sibling and nested-parent tests remain active.
The package has no configured static type checker. Hosted Python 3.11 and Linux
results are recorded on the draft checks; local results do not substitute for
that matrix. Independent review remains pending.
