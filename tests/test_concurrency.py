import json

from causalspan.cli import main
from causalspan.concurrency import tool_concurrency
from causalspan.reader import SpanRecord


def test_duration_distribution_matches_discrete_oracle():
    windows = [(1, 9), (2, 4), (4, 6), (3, 5), (3, 3), (12, 14)]
    spans = [
        SpanRecord(
            "t",
            str(i),
            None,
            "private",
            start,
            end,
            {"gen_ai.operation.name": "execute_tool"},
            0,
            (),
            0,
        )
        for i, (start, end) in enumerate(reversed(windows))
    ]
    levels = [sum(start <= t < end for start, end in windows) for t in range(1, 14)]
    report = tool_concurrency(spans)
    assert report == {
        "tool_calls": 6,
        "peak_active": 3,
        "busy_ns": 10,
        "overlap_ns": 4,
        "time_by_active_count": [{"active": n, "duration_ns": levels.count(n)} for n in range(4)],
    }
    assert tool_concurrency([spans[1]])["peak_active"] == 0
    assert tool_concurrency([])["time_by_active_count"] == []


def test_trace_selection_and_private_output(tmp_path, capsys):
    path = tmp_path / "private.json"
    spans = [
        {
            "traceId": str(i) * 32,
            "spanId": str(i) * 16,
            "name": "private tool",
            "startTimeUnixNano": "1000000000000000001",
            "endTimeUnixNano": "1000000000000000008",
            "attributes": [{"key": "gen_ai.operation.name", "value": {"stringValue": op}}],
        }
        for i, op in [(1, "execute_tool"), (2, "invoke_agent")]
    ]
    path.write_text(json.dumps({"resourceSpans": [{"scopeSpans": [{"spans": spans}]}]}))
    args = ["tool-concurrency", str(path)]
    assert main(args) == 2
    assert "private" not in capsys.readouterr().err
    for i, busy in [(1, 7), (2, 0)]:
        assert main([*args, "--trace-id", str(i) * 32]) == 0
        output = capsys.readouterr().out
        assert json.loads(output)["busy_ns"] == busy
        assert "private" not in output and str(i) * 16 not in output
