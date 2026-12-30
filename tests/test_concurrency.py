import json
from itertools import product

import pytest

from causalspan.cli import main
from causalspan.concurrency import minimum_slots, project_queue, tool_concurrency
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

    assert main([*args, "--trace-id", "1" * 32, "--slots", "2"]) == 0
    output = capsys.readouterr().out
    assert json.loads(output)["queue_projection"]["delayed_calls"] == 0
    assert "private" not in output and "1" * 16 not in output
    assert main([*args, "--trace-id", "1" * 32, "--max-wait-ns", "0"]) == 0
    output = capsys.readouterr().out
    assert json.loads(output)["minimum_capacity"]["slots"] == 1
    assert "private" not in output and "1" * 16 not in output
    assert main([*args, "--trace-id", "1" * 32, "--slots", "0"]) == 2
    assert not capsys.readouterr().out


def test_capacity_projection_has_stable_ties_and_no_phantom_jobs():
    calls = [
        SpanRecord(
            "t", str(i), None, "private", a, b, {"gen_ai.operation.name": "execute_tool"}, 0, (), 0
        )
        for i, (a, b) in enumerate([(0, 9), (0, 3), (2, 4), (4, 7), (1, 1)])
    ]
    assert project_queue(calls, 2) == {
        "slots": 2,
        "delayed_calls": 2,
        "total_wait_ns": 2,
        "max_wait_ns": 1,
        "finish_delay_ns": 0,
    }
    serial = project_queue(calls, 1)
    assert serial == project_queue(calls[::-1], 1)
    assert serial["total_wait_ns"] == 3 + 10 + 10
    assert serial["finish_delay_ns"] == 8
    assert project_queue(calls, 2**63 - 1)["delayed_calls"] == 0
    assert project_queue([], 2)["finish_delay_ns"] == 0


def test_minimum_capacity_matches_exhaustive_slot_search():
    for windows in product([(0, 2), (0, 4), (1, 2), (2, 3), (3, 3)], repeat=4):
        calls = [
            SpanRecord(
                "t",
                str(i),
                None,
                "private",
                a,
                b,
                {"gen_ai.operation.name": "execute_tool"},
                0,
                (),
                0,
            )
            for i, (a, b) in enumerate(windows)
        ]
        projections = [project_queue(calls, n) for n in range(1, 5)]
        for bound in (0, 1, 2, 10):
            expected = next(p for p in projections if p["max_wait_ns"] <= bound)
            assert minimum_slots(calls[::-1], bound) == expected
    assert minimum_slots([], 0)["slots"] == 1
    with pytest.raises(ValueError):
        minimum_slots([], -1)
