"""Closed versioned envelope for observed counts; no trace authenticity claims."""

import json

from .report import _COUNT_FIELDS, compare_counts

INTERPRETATION = "observed_counts_only"
MAX_COUNTS_BYTES = 4096


def validate_counts_report(record: dict) -> dict:
    if (
        not isinstance(record, dict)
        or set(record) != {"schema_version", "interpretation", "counts"}
        or type(record["schema_version"]) is not int
        or record["schema_version"] != 1
        or record["interpretation"] != INTERPRETATION
    ):
        raise ValueError("invalid counts envelope")
    counts = record["counts"]
    compare_counts(counts, counts)
    if counts["spans"] < 1 or any(
        counts[field] > counts["spans"] for field in ("errors", "model_spans_missing_usage")
    ):
        raise ValueError("inconsistent span counts")
    return dict(counts)


def counts_envelope(counts: dict) -> dict:
    result = {"schema_version": 1, "interpretation": INTERPRETATION, "counts": dict(counts)}
    validate_counts_report(result)
    return result


def read_counts_report(raw: bytes) -> dict:
    """Validate bounded bytes, including duplicate decoded members at every level."""

    def unique_fields(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("duplicate count field")
        return result

    if len(raw) > MAX_COUNTS_BYTES:
        raise ValueError("counts report exceeds byte limit")
    try:
        return validate_counts_report(
            json.loads(raw.decode("utf-8"), object_pairs_hook=unique_fields)
        )
    except (ValueError, TypeError, RecursionError):
        raise ValueError("invalid counts report") from None


def counts_schema() -> dict:
    """JSON Schema covers shape; the reader also reconciles totals and span counts."""
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "CausalSpan observed counts v1",
        "type": "object",
        "additionalProperties": False,
        "required": ["schema_version", "interpretation", "counts"],
        "properties": {
            "schema_version": {"type": "integer", "const": 1},
            "interpretation": {"type": "string", "const": INTERPRETATION},
            "counts": {
                "type": "object",
                "additionalProperties": False,
                "required": list(_COUNT_FIELDS),
                "properties": {
                    key: {"type": "integer", "minimum": 1 if key == "spans" else 0}
                    for key in _COUNT_FIELDS
                },
            },
        },
    }
