import copy
import json

import pytest
from test_otlp_compatibility import document, span

from causalspan.cli import main
from causalspan.reader import TraceFormatError, load_traces
from causalspan.report import inspect_summary, summarize, timeline_html


def load(tmp_path, data):
    path = tmp_path / "traces.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return load_traces(path)


def test_preserves_events_links_without_parent_or_token_edges(tmp_path):
    data = document()
    raw = span(data)
    raw["events"] = [{"name": "event", "timeUnixNano": "18446744073709551615"}]
    raw["links"] = [{"traceId": "EF" * 16, "spanId": "AB" * 8, "flags": 257}]
    records = load(tmp_path, data)
    record = records[0]
    assert record.events[0]["time_unix_nano"] == 2**64 - 1
    assert record.links[0]["trace_id"] == "ef" * 16
    assert record.links[0]["span_id"] == "ab" * 8
    assert record.links[0]["flags"] == 257
    assert record.parent_id is None
    assert summarize(records)["total_tokens"] == 15
    assert summarize(records)["missing_parents"] == 0


def test_collection_boundaries_and_defaults(tmp_path):
    data = document()
    raw = span(data)
    raw["events"] = [{"name": "event"}] * 1024
    raw["links"] = [{"traceId": "ab" * 16, "spanId": "cd" * 8}] * 1024
    record = load(tmp_path, data)[0]
    assert len(record.events) == len(record.links) == 1024
    assert record.events[0]["time_unix_nano"] == 0
    assert record.links[0]["flags"] == record.links[0]["dropped_attributes_count"] == 0
    assert record.links[0]["trace_state"] == ""
    raw.pop("links")
    raw.pop("events")
    record = load(tmp_path, data)[0]
    assert record.links == record.events == ()


@pytest.mark.parametrize(
    "field,value",
    [
        ("events", [{"name": "x", "timeUnixNano": True}]),
        ("events", [{"name": "x", "timeUnixNano": str(2**64)}]),
        ("events", [{"name": "x", "droppedAttributesCount": -1}]),
        ("events", [{"name": "x"}] * 1025),
        ("links", [{"traceId": "00" * 16, "spanId": "ab" * 8}]),
        ("links", [{"traceId": "ab" * 16, "spanId": 1}]),
        ("links", [{"traceId": "ab" * 16, "spanId": "cd" * 8, "flags": 2**32}]),
        ("links", [{"traceId": "ab" * 16, "spanId": "cd" * 8, "traceState": False}]),
        ("links", [{}] * 1025),
    ],
)
def test_rejects_malformed_or_unbounded_evidence(tmp_path, field, value):
    data = document()
    span(data)[field] = value
    with pytest.raises(TraceFormatError):
        load(tmp_path, data)


def test_grouping_is_deterministic_and_reduced_outputs_stay_private(tmp_path, capsys):
    data = document()
    other = copy.deepcopy(data["resourceSpans"][0])
    other["scopeSpans"][0]["spans"][0]["spanId"] = "ef" * 8
    other["scopeSpans"][0]["spans"][0]["parentSpanId"] = "cd" * 8
    other["resource"]["attributes"][0]["value"] = {"stringValue": "<script>private</script>"}
    other["scopeSpans"][0]["scope"]["name"] = "<b>scope</b>"
    data["resourceSpans"].append(other)
    records = load(tmp_path, data)
    assert inspect_summary(records) == summarize(records)
    for mode in ("service", "resource", "scope"):
        report = inspect_summary(records, mode)
        assert report == inspect_summary(list(reversed(records)), mode)
        assert len(report["groups"]) == 2
        assert sum(g["counts"]["total_tokens"] for g in report["groups"]) == 30
        assert all("missing_parents" not in g["counts"] for g in report["groups"])
        html = timeline_html(records, group_by=mode)
        assert "<script>private" not in html and "<b>scope" not in html
    assert "&lt;script&gt;private" in timeline_html(records, group_by="service")
    assert "private" not in timeline_html(records, hide_identifiers=True)
    path = str(tmp_path / "traces.json")
    assert main(["inspect", path, "--group-by", "scope"]) == 0
    assert len(json.loads(capsys.readouterr().out)["runs"][0]["groups"]) == 2
    assert main(["inspect", path, "--counts-only", "--group-by", "service"]) == 2
    assert not capsys.readouterr().out
    output = tmp_path / "hidden.html"
    assert (
        main(
            [
                "timeline",
                path,
                "--output",
                str(output),
                "--hide-identifiers",
                "--group-by",
                "resource",
            ]
        )
        == 2
    )
    assert not output.exists()
