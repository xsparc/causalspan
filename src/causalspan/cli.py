"""Offline command-line entry point."""

import argparse
import json
import os
import stat
import sys
from pathlib import Path

from ._files import open_private
from .concurrency import minimum_slots, project_queue, tool_concurrency
from .counts_report import counts_envelope, counts_schema, validate_counts_report
from .demo import create_demo
from .reader import MAX_FILE_BYTES, load_traces, select_trace
from .replay import Replay
from .report import (
    _MAX_GATE_LIMIT,
    compare,
    compare_counts,
    evaluate,
    gate_counts,
    inspect_summary,
    summarize_counts,
    summarize_evidence_counts,
    timeline_html,
)
from .self_time import self_time


def _gate_limit(value: str) -> int:
    # Bound and validate before converting; argparse prints our fixed type error.
    if len(value) <= 19 and value.isascii() and value.isdecimal():
        limit = int(value)
        if limit <= _MAX_GATE_LIMIT:
            return limit
    raise argparse.ArgumentTypeError("expected a nonnegative decimal integer up to 2^63-1")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="causalspan", description="Inspect local OTLP agent traces"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("inspect", "timeline", "evaluate", "replay"):
        child = commands.add_parser(command)
        child.add_argument("trace_file", type=Path)
        child.add_argument("--trace-id")
        if command in {"inspect", "timeline"}:
            child.add_argument("--group-by", choices=("service", "resource", "scope"))
        if command == "inspect":
            reduced = child.add_mutually_exclusive_group()
            reduced.add_argument(
                "--counts-only",
                action="store_true",
                help="show numeric counts for one trace without IDs, timing, or labels",
            )
            reduced.add_argument(
                "--evidence-counts",
                action="store_true",
                help="count events, links and their dropped attributes for one trace",
            )
            child.add_argument("--counts-version", type=int, choices=(1,))
        elif command == "timeline":
            child.add_argument("--output", type=Path, required=True)
            child.add_argument(
                "--hide-identifiers",
                action="store_true",
                help="omit span names, span IDs, and the trace ID from the report",
            )
        elif command == "evaluate":
            child.add_argument("--max-tokens", type=int)
            child.add_argument("--max-errors", type=int, default=0)
            child.add_argument("--max-duration-ms", type=float)
        elif command == "replay":
            child.add_argument(
                "--calls", type=Path, required=True, help="JSON array of {name, arguments} calls"
            )
    concurrency = commands.add_parser(
        "tool-concurrency", help="measure time at each observed tool concurrency level"
    )
    concurrency.add_argument("trace_file", type=Path)
    concurrency.add_argument("--trace-id")
    capacity = concurrency.add_mutually_exclusive_group()
    capacity.add_argument(
        "--max-wait-ns", type=_gate_limit, help="find minimum FIFO slots for this wait bound"
    )
    capacity.add_argument(
        "--slots", type=_gate_limit, help="project FIFO waits with a positive tool capacity"
    )
    timing = commands.add_parser("self-time", help="rank spans by time outside direct children")
    timing.add_argument("trace_file", type=Path)
    timing.add_argument("--trace-id")
    diff = commands.add_parser("compare")
    diff.add_argument("before", type=Path)
    diff.add_argument("after", type=Path)
    diff.add_argument("--before-trace-id")
    diff.add_argument("--after-trace-id")
    counts = commands.add_parser(
        "compare-counts", help="compare two local counts-only JSON reports"
    )
    counts.add_argument("before", type=Path)
    counts.add_argument("after", type=Path)
    gate = commands.add_parser(
        "gate-counts", help="apply explicit limits to two local counts-only JSON reports"
    )
    gate.add_argument("before", type=Path)
    gate.add_argument("after", type=Path)
    gate.add_argument("--max-token-increase", type=_gate_limit)
    gate.add_argument("--max-error-increase", type=_gate_limit)
    gate.add_argument("--max-retry-increase", type=_gate_limit)
    gate.add_argument("--require-no-drops", action="store_true")
    commands.add_parser("counts-schema", help="print the versioned counts envelope schema")
    counts_check = commands.add_parser("counts-check", help="validate a saved v1 counts envelope")
    counts_check.add_argument("path", type=Path)
    demo = commands.add_parser("demo")
    demo.add_argument("--output-dir", type=Path, default=Path("traces/demo"))
    return parser


def _calls(path: Path) -> list[dict]:
    with path.open("rb") as stream:
        raw = stream.read(MAX_FILE_BYTES + 1)
    if len(raw) > MAX_FILE_BYTES:
        raise ValueError("replay request exceeds the size limit")
    calls = json.loads(raw)
    if not isinstance(calls, list) or not all(
        isinstance(c, dict)
        and isinstance(c.get("name"), str)
        and isinstance(c.get("arguments"), dict)
        and set(c) == {"name", "arguments"}
        for c in calls
    ):
        raise ValueError("expected an array of tool calls with name and arguments")
    return calls


_MAX_COUNTS_REPORT_BYTES = 4096


def _counts_report(path: Path) -> dict:
    def unique_fields(pairs: list[tuple]) -> dict:
        fields = dict(pairs)
        if len(fields) != len(pairs):
            raise ValueError("duplicate report field")
        return fields

    initial = path.lstat()
    if not stat.S_ISREG(initial.st_mode):
        raise ValueError("counts-only report is not a regular file")

    def open_report(filename: str, flags: int) -> int:
        return os.open(
            filename, flags | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        )

    with open(path, "rb", opener=open_report) as stream:
        opened = os.fstat(stream.fileno())
        if (
            not stat.S_ISREG(opened.st_mode)
            or not os.path.samestat(initial, opened)
            or opened.st_size > _MAX_COUNTS_REPORT_BYTES
        ):
            raise ValueError("counts-only report is not a stable, bounded regular file")
        raw = stream.read(_MAX_COUNTS_REPORT_BYTES + 1)
        finished = os.fstat(stream.fileno())
        if (
            len(raw) > _MAX_COUNTS_REPORT_BYTES
            or len(raw) != opened.st_size
            or (finished.st_size, finished.st_mtime_ns) != (opened.st_size, opened.st_mtime_ns)
        ):
            raise ValueError("counts-only report changed during read or exceeds the size limit")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_fields)


def main(argv=None) -> int:
    args = _parser().parse_args(argv)
    try:
        if getattr(args, "group_by", None) and (
            getattr(args, "counts_only", False)
            or getattr(args, "hide_identifiers", False)
            or getattr(args, "evidence_counts", False)
        ):
            raise ValueError("group labels cannot be combined with reduced reports")
        if getattr(args, "counts_version", None) is not None and not args.counts_only:
            raise ValueError("counts version requires counts-only output")
        if args.command == "counts-schema":
            result = counts_schema()
        elif args.command == "counts-check":
            validate_counts_report(_counts_report(args.path))
            result = {
                "schema_version": 1,
                "valid": True,
                "interpretation": "counts_report_validity_only",
            }
        elif args.command == "demo":
            result = create_demo(args.output_dir)
        elif args.command in {"compare-counts", "gate-counts"}:
            if args.command == "gate-counts" and (
                args.max_token_increase is None
                and args.max_error_increase is None
                and args.max_retry_increase is None
                and not args.require_no_drops
            ):
                print(
                    "causalspan: gate-counts requires at least one explicit check", file=sys.stderr
                )
                return 2
            try:
                records = [_counts_report(args.before), _counts_report(args.after)]
                before, after = [
                    validate_counts_report(record)
                    if isinstance(record, dict) and "schema_version" in record
                    else record
                    for record in records
                ]
                if args.command == "compare-counts":
                    result = compare_counts(before, after)
                else:
                    result = gate_counts(
                        before,
                        after,
                        max_token_increase=args.max_token_increase,
                        max_error_increase=args.max_error_increase,
                        max_retry_increase=args.max_retry_increase,
                        require_no_drops=args.require_no_drops,
                    )
            except (OSError, ValueError, TypeError, RecursionError):
                print(
                    f"causalspan: {args.command} requires two readable, unchanged "
                    "local regular files containing valid UTF-8 counts-only JSON",
                    file=sys.stderr,
                )
                return 2
        elif args.command == "tool-concurrency":
            spans = select_trace(load_traces(args.trace_file), args.trace_id)
            result = tool_concurrency(spans)
            if args.slots is not None:
                result["queue_projection"] = project_queue(spans, args.slots)
            elif args.max_wait_ns is not None:
                result["minimum_capacity"] = minimum_slots(spans, args.max_wait_ns)
        elif args.command == "compare":
            result = compare(
                select_trace(load_traces(args.before), args.before_trace_id),
                select_trace(load_traces(args.after), args.after_trace_id),
            )
        elif args.command == "replay":
            replay = Replay(args.trace_file, trace_id=args.trace_id)
            result = {
                "results": [replay.call(c["name"], c["arguments"]) for c in _calls(args.calls)]
            }
            replay.assert_complete()
        else:
            spans = load_traces(args.trace_file)
            if args.command == "inspect" and args.counts_only:
                result = summarize_counts(select_trace(spans, args.trace_id))
                if args.counts_version is not None:
                    result = counts_envelope(result)
            elif args.command == "inspect" and args.evidence_counts:
                result = summarize_evidence_counts(select_trace(spans, args.trace_id))
            elif args.command == "inspect" and args.trace_id is None:
                result = {
                    "runs": [
                        inspect_summary(select_trace(spans, trace_id), args.group_by)
                        for trace_id in sorted({s.trace_id for s in spans})
                    ]
                }
            else:
                spans = select_trace(spans, args.trace_id)
                if args.command == "self-time":
                    result = self_time(spans)
                elif args.command == "inspect":
                    result = inspect_summary(spans, args.group_by)
                elif args.command == "evaluate":
                    result = evaluate(
                        spans,
                        max_tokens=args.max_tokens,
                        max_errors=args.max_errors,
                        max_duration_ms=args.max_duration_ms,
                    )
                else:
                    # Exclusive creation protects traces and existing reports.
                    with open(args.output, "x", encoding="utf-8", opener=open_private) as stream:
                        stream.write(
                            timeline_html(
                                spans,
                                hide_identifiers=args.hide_identifiers,
                                group_by=args.group_by,
                            )
                        )
                    result = {"written": True}
        print(json.dumps(result, indent=2, allow_nan=False))
        return 1 if args.command in {"evaluate", "gate-counts"} and not result["passed"] else 0
    except OSError:
        print(
            "causalspan: file access failed; check paths, permissions, and existing outputs",
            file=sys.stderr,
        )
        return 2
    except (ValueError, TypeError, RecursionError):
        print(
            "causalspan: invalid input or recording mismatch; check the documented format",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
