"""Observed tool overlap in one selected trace, without names or identifiers."""

from collections import Counter
from heapq import heappop, heappush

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


def project_queue(spans: list[SpanRecord], slots: int) -> dict[str, int]:
    """Replay fixed arrivals and observed service times through a shared FIFO."""
    if type(slots) is not int or slots < 1:
        raise ValueError("positive slot count required")
    # Break equal arrival times by observed duration, independent of file order.
    calls = sorted(
        (s.start_ns, s.end_ns - s.start_ns)
        for s in spans
        if s.attributes.get("gen_ai.operation.name") == "execute_tool" and s.end_ns > s.start_ns
    )
    ends: list[int] = []
    delayed = total = longest = latest = 0
    for arrival, duration in calls:
        start = max(arrival, heappop(ends)) if len(ends) == slots else arrival
        wait = start - arrival
        delayed += int(wait > 0)
        total += wait
        longest = max(longest, wait)
        latest = max(latest, arrival + duration)
        heappush(ends, start + duration)
    return {
        "slots": slots,
        "delayed_calls": delayed,
        "total_wait_ns": total,
        "max_wait_ns": longest,
        "finish_delay_ns": max(ends, default=0) - latest,
    }


def minimum_slots(spans: list[SpanRecord], max_wait_ns: int) -> dict[str, int]:
    """Smallest positive capacity meeting a per-call wait bound for this trace."""
    if type(max_wait_ns) is not int or max_wait_ns < 0:
        raise ValueError("nonnegative wait bound required")
    low, high = 1, max(1, tool_concurrency(spans)["peak_active"])
    # With fixed FIFO ties, extra slots cannot delay a start: by induction
    # each earlier call finishes no later, and fewer finishes are required.
    while low < high:
        mid = (low + high) // 2
        if project_queue(spans, mid)["max_wait_ns"] <= max_wait_ns:
            high = mid
        else:
            low = mid + 1
    return project_queue(spans, low)
