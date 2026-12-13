"""Observed tool overlap in one selected trace, without names or identifiers."""

from collections import Counter

from .reader import SpanRecord


def tool_concurrency(spans: list[SpanRecord]) -> dict:
    # Coalesce endpoints so touching and zero-length calls cannot inflate the peak.
    changes: Counter[int] = Counter()
    calls = 0
    for span in spans:
        if span.attributes.get("gen_ai.operation.name") == "execute_tool":
            calls += 1
            changes[span.start_ns] += 1
            changes[span.end_ns] -= 1

    active = 0
    previous = min(changes, default=0)
    durations: Counter[int] = Counter()
    for instant in sorted(changes):
        if instant > previous:
            durations[active] += instant - previous
        active += changes[instant]
        previous = instant
    return {
        "tool_calls": calls,
        "peak_active": max(durations, default=0),
        "busy_ns": sum(ns for level, ns in durations.items() if level),
        "overlap_ns": sum(ns for level, ns in durations.items() if level >= 2),
        "time_by_active_count": [
            {"active": level, "duration_ns": durations[level]} for level in sorted(durations)
        ],
    }
