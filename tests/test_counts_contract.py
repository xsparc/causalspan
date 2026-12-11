import json
from pathlib import Path

import pytest
from test_otlp_compatibility import document, span

from causalspan.cli import main
from causalspan.counts_report import counts_envelope, counts_schema, read_counts_report
from causalspan.reader import load_traces
from causalspan.report import summarize, summarize_counts


def source(tmp_path):
    path = tmp_path / "private-trace.json"
    path.write_text(json.dumps(document()), encoding="utf-8")
    return path


def test_legacy_versioned_and_mixed_reports_keep_comparison(tmp_path, capsys):
    path = source(tmp_path)
    assert main(["inspect", str(path), "--counts-only"]) == 0
    legacy = json.loads(capsys.readouterr().out)
    assert main(["inspect", str(path), "--counts-only", "--counts-version", "1"]) == 0
    output = capsys.readouterr().out
    envelope = json.loads(output)
    assert envelope == counts_envelope(legacy)
    assert read_counts_report(output.encode()) == legacy
    before, after = tmp_path / "before.json", tmp_path / "after.json"
    before.write_text(json.dumps(legacy))
    after.write_text(output)
    path.unlink()  # Saved reports remain useful without their source.
    for left, right in ((before, before), (before, after), (after, before), (after, after)):
        assert main(["compare-counts", str(left), str(right)]) == 0
        assert json.loads(capsys.readouterr().out) == {"delta": dict.fromkeys(legacy, 0)}
        assert main(["gate-counts", str(left), str(right), "--max-token-increase", "0"]) == 0
        assert json.loads(capsys.readouterr().out)["delta"] == {"total_tokens": 0}
    assert main(["counts-check", str(after)]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "schema_version": 1,
        "valid": True,
        "interpretation": "counts_report_validity_only",
    }
    assert main(["counts-schema"]) == 0
    assert json.loads(capsys.readouterr().out) == counts_schema()
    assert counts_schema() == json.loads(Path("schemas/counts-report.schema.json").read_text())


@pytest.mark.parametrize(
    "change",
    [
        {"schema_version": True},
        {"schema_version": 2},
        {"verified": True},
        {"interpretation": "private-claim"},
        {"counts": {}},
        {"counts": {"private": 1}},
    ],
)
def test_closed_envelope(tmp_path, capsys, change):
    path = source(tmp_path)
    record = counts_envelope(summarize_counts(load_traces(path))) | change
    path.write_text(json.dumps(record))
    assert main(["counts-check", str(path)]) == 2
    captured = capsys.readouterr()
    assert not captured.out and "private" not in captured.err
    with pytest.raises(ValueError):
        read_counts_report(path.read_bytes())


@pytest.mark.parametrize(
    "field,value",
    [
        ("spans", 0),
        ("errors", 2),
        ("model_spans_missing_usage", 2),
        ("total_tokens", 900),
        ("input_tokens", True),
        ("retries", -1),
        ("errors", 0.0),
        ("private", 0),
    ],
)
def test_impossible_and_unknown_counts(tmp_path, field, value):
    path = source(tmp_path)
    record = counts_envelope(summarize_counts(load_traces(path)))
    record["counts"][field] = value
    with pytest.raises(ValueError):
        read_counts_report(json.dumps(record).encode())


def test_duplicate_members_size_invalid_utf8_and_files(tmp_path, capsys):
    path = source(tmp_path)
    record = json.dumps(counts_envelope(summarize_counts(load_traces(path))))
    raw = record.encode().ljust(4096, b" ")
    assert read_counts_report(raw)["spans"] == 1
    for invalid in (
        raw + b" ",
        b"\xff",
        b"[]",
        record.replace("{", '{"schema_version":1,', 1).encode(),
        record.replace('"spans": 1', '"spans": 1, "sp\\u0061ns": 1').encode(),
        (record + " {}").encode(),
    ):
        path.write_bytes(invalid)
        assert main(["counts-check", str(path)]) == 2
        assert not capsys.readouterr().out
    for bad in (tmp_path, tmp_path / "private-missing"):
        assert main(["counts-check", str(bad)]) == 2
        captured = capsys.readouterr()
        assert not captured.out and "private" not in captured.err


def test_event_link_counts_are_entry_counts_and_do_not_change_metrics(tmp_path, capsys):
    path = source(tmp_path)
    baseline = summarize(load_traces(path))
    data = document()
    raw = span(data)
    raw["events"] = [{"name": "private-event", "droppedAttributesCount": 3}] * 2
    raw["links"] = [
        {
            "traceId": "ef" * 16,
            "spanId": "ab" * 8,
            "traceState": "private-state",
            "droppedAttributesCount": 7,
        }
    ] * 3
    path.write_text(json.dumps(data))
    assert summarize(load_traces(path)) == baseline
    assert main(["inspect", str(path), "--evidence-counts"]) == 0
    captured = capsys.readouterr()
    assert "private" not in captured.out and "efef" not in captured.out
    assert json.loads(captured.out) == {
        "schema_version": 1,
        "interpretation": "observed_event_link_counts_only",
        "events": 2,
        "links": 3,
        "event_dropped_attributes": 6,
        "link_dropped_attributes": 21,
    }
    for flags in (["--counts-version", "1"], ["--evidence-counts", "--group-by", "scope"]):
        assert main(["inspect", str(path), *flags]) == 2
        assert not capsys.readouterr().out
