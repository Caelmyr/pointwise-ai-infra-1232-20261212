"""Manifest coverage helpers for flight baggage batches."""
from hashlib import sha256
import json


def normalize_manifest(expected_keys):
    return {
        str(flight).upper(): tuple(sorted({str(key) for key in keys}))
        for flight, keys in expected_keys.items()
    }


def manifest_size(expected_keys):
    return {
        "flights": len(expected_keys),
        "segments": sum(len(keys) for keys in expected_keys.values()),
    }


def coverage_rows(batches):
    return tuple({
        "flight_id": batch.flight_id,
        "expected": len(batch.expected_keys),
        "present": len(batch.present_keys),
        "missing": len(batch.missing_keys),
        "closed": batch.closed,
    } for batch in batches)


def missing_matrix(batches):
    return {batch.flight_id: list(batch.missing_keys) for batch in batches}


def flight_order(batches):
    return tuple(batch.flight_id for batch in sorted(
        batches, key=lambda row: (row.closed, row.flight_id)
    ))


def manifest_fingerprint(batches):
    value = {
        row.flight_id: [
            list(row.expected_keys), list(row.present_keys),
            list(row.missing_keys),
        ] for row in batches
    }
    return sha256(json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")).hexdigest()


def closed_set(batches):
    return {row.flight_id for row in batches if row.closed}


def pending_set(batches):
    return {row.flight_id for row in batches if not row.closed}


def manifest_delta(before, after):
    old = closed_set(before)
    new = closed_set(after)
    return {
        "newly_closed": sorted(new - old),
        "reopened": sorted(old - new),
        "still_open": sorted(pending_set(after)),
    }


def manifest_complete(batches):
    return all(row.closed for row in batches)


def manifest_scope(batches):
    return {
        "flights": [row.flight_id for row in batches],
        "closed": sorted(closed_set(batches)),
        "pending": sorted(pending_set(batches)),
    }


def expected_key_count(expected_keys):
    return sum(len(set(keys)) for keys in expected_keys.values())


def missing_key_count(batches):
    return sum(len(row.missing_keys) for row in batches)


def coverage_ratio(batches):
    expected = sum(len(row.expected_keys) for row in batches)
    present = sum(len(row.present_keys) for row in batches)
    return {
        "expected": expected,
        "present": present,
        "missing": expected - present,
        "ratio": "1" if expected == 0 else f"{present}/{expected}",
    }


def manifest_summary(batches):
    return {
        "size": manifest_size({
            row.flight_id: row.expected_keys for row in batches
        }),
        "coverage": coverage_ratio(batches),
        "scope": manifest_scope(batches),
        "complete": manifest_complete(batches),
    }


def coverage_by_flight(batches):
    return {
        row.flight_id: {
            "expected": len(row.expected_keys),
            "present": len(row.present_keys),
            "missing": len(row.missing_keys),
            "closed": row.closed,
        }
        for row in batches
    }


def first_pending(batches):
    pending = [row.flight_id for row in batches if not row.closed]
    return pending[0] if pending else None


def comparison_rows(before, after):
    old = {row.flight_id: row for row in before}
    new = {row.flight_id: row for row in after}
    return tuple({
        "flight_id": flight,
        "before_missing": list(old[flight].missing_keys)
        if flight in old else None,
        "after_missing": list(new[flight].missing_keys)
        if flight in new else None,
    } for flight in sorted(set(old) | set(new)))


def validate_manifest(expected_keys):
    errors = []
    if not expected_keys:
        errors.append("manifest-empty")
    seen = {}
    for flight, keys in expected_keys.items():
        if not keys:
            errors.append(f"{flight}:no-expected-segments")
        for key in keys:
            if key in seen:
                errors.append(f"{key}:shared-by-{seen[key]}-and-{flight}")
            seen[key] = flight
    return tuple(errors)


def coverage_gap_rows(batches):
    return tuple({
        "flight_id": row.flight_id,
        "missing": len(row.missing_keys),
        "complete": row.closed,
    } for row in sorted(
        batches, key=lambda item: (-len(item.missing_keys), item.flight_id)
    ))


def pending_key_total(batches):
    return sum(len(row.missing_keys) for row in batches)


def pending_flight_total(batches):
    return sum(not row.closed for row in batches)


def batch_boundary(batches):
    return {
        "first": batches[0].flight_id if batches else None,
        "last": batches[-1].flight_id if batches else None,
        "count": len(batches),
    }


def manifest_comparison_key(expected_keys):
    normalized = normalize_manifest(expected_keys)
    return sha256(json.dumps(
        normalized, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")).hexdigest()
