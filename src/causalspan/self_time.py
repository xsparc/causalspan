"""Account for overlap between immediate children in one observed trace."""

from .reader import SpanRecord


def self_time(spans: list[SpanRecord]) -> dict:
    by_id = {span.span_id: span for span in spans}
    children: dict[str, list[tuple[int, int]]] = {}
    missing = clipped = 0
    for span in spans:
        if span.parent_id is None:
            continue
        parent = by_id.get(span.parent_id)
        if parent is None:
            missing += 1
            continue
        start = max(span.start_ns, parent.start_ns)
        end = min(span.end_ns, parent.end_ns)
        if start != span.start_ns or end != span.end_ns:
            clipped += 1
        if end > start:
            children.setdefault(parent.span_id, []).append((start, end))
    rows = []
    for span in spans:
        covered = 0
        cursor = span.start_ns
        for start, end in sorted(children.get(span.span_id, [])):
            covered += max(0, end - max(cursor, start))
            cursor = max(cursor, end)
        duration = span.end_ns - span.start_ns
        rows.append(
            {
                "span_id": span.span_id,
                "duration_ns": duration,
                "child_covered_ns": covered,
                "self_ns": duration - covered,
            }
        )
    rows.sort(key=lambda row: (-int(row["self_ns"]), str(row["span_id"])))
    return {"missing_parents": missing, "clipped_children": clipped, "spans": rows}
