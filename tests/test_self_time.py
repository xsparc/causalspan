import json

from causalspan.cli import main
from causalspan.reader import SpanRecord
from causalspan.self_time import self_time


def span(key, start, end, parent=None):
    return SpanRecord("a" * 32, key, parent, "private", start, end, {}, 0, (), 0)


def test_overlapping_nested_and_disjoint_children():
    spans = [
        span("a", 0, 100),
        span("b", 10, 50, "a"),
        span("c", 20, 55, "a"),
        span("d", 21, 30, "c"),
        span("e", 70, 90, "a"),
        span("f", 10, 11, "a"),
    ]
    result = self_time(list(reversed(spans)))
    assert result == self_time(spans)
    assert {r["span_id"]: r["self_ns"] for r in result["spans"]} == {
        "a": 35,
        "b": 40,
        "c": 26,
        "d": 9,
        "e": 20,
        "f": 1,
    }
    assert result["spans"][0]["span_id"] == "b"


def test_clock_skew_orphans_and_zero_duration():
    result = self_time(
        [span("a", 5, 10), span("b", 1, 7, "a"), span("c", 12, 14, "a"), span("d", 5, 5, "absent")]
    )
    assert (result["missing_parents"], result["clipped_children"]) == (1, 2)
    assert next(row for row in result["spans"] if row["span_id"] == "a")["self_ns"] == 3


def test_cli_selects_one_trace_and_excludes_names(tmp_path, capsys):
    path = tmp_path / "input.json"
    records = [
        {
            "traceId": t * 32,
            "spanId": "1" * 16,
            "name": "private",
            "startTimeUnixNano": "1",
            "endTimeUnixNano": "8",
        }
        for t in ("a", "b")
    ]
    path.write_text(json.dumps({"resourceSpans": [{"scopeSpans": [{"spans": records}]}]}))
    assert main(["self-time", str(path)]) == 2
    assert main(["self-time", str(path), "--trace-id", "a" * 32]) == 0
    output = capsys.readouterr().out
    assert "private" not in output
    assert json.loads(output)["spans"][0]["self_ns"] == 7


def test_tool_busy_time_matches_covered_parent_time(tmp_path, capsys):
    path = tmp_path / "trace.json"
    spans = []
    for i, (start, end) in enumerate([(0, 20), (1, 9), (5, 12), (12, 13)], 1):
        record = {
            "traceId": "a" * 32,
            "spanId": str(i) * 16,
            "name": "private",
            "startTimeUnixNano": str(start + 1),
            "endTimeUnixNano": str(end + 1),
        }
        if i > 1:
            record["parentSpanId"] = "1" * 16
            record["attributes"] = [
                {"key": "gen_ai.operation.name", "value": {"stringValue": "execute_tool"}}
            ]
        spans.append(record)
    path.write_text(json.dumps({"resourceSpans": [{"scopeSpans": [{"spans": spans}]}]}))
    assert main(["tool-concurrency", str(path)]) == 0
    busy = json.loads(capsys.readouterr().out)["busy_ns"]
    assert main(["self-time", str(path)]) == 0
    rows = json.loads(capsys.readouterr().out)["spans"]
    parent = next(row for row in rows if row["span_id"] == "1" * 16)
    assert parent["child_covered_ns"] == busy == 12
    assert parent["self_ns"] == 8
