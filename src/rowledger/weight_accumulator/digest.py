"""Stable round settlement fingerprints."""
from hashlib import sha256
import json


def settlement_fingerprint(round_id, version, flights, segment_ids):
    value = {
        "round_id": round_id,
        "config_version": version,
        "flights": {
            row.flight_id: [
                str(row.weight), str(row.overweight_fee),
                row.segment_count, row.closed, list(row.missing_keys),
            ]
            for row in flights
        },
        "segment_ids": list(segment_ids),
    }
    return sha256(json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")).hexdigest()


def flight_fingerprint(round_id, version, flight_id, weight, fee,
                       segment_ids, missing_keys):
    """Stable fingerprint for one flight's evidence and computed totals.

    Flight-level tickets bind to this digest so that later evidence for other
    flights (or later revisions of this flight) cannot be paid silently.
    """
    value = {
        "round_id": round_id,
        "config_version": version,
        "flight_id": flight_id,
        "weight": str(weight),
        "overweight_fee": str(fee),
        "segment_ids": list(segment_ids),
        "missing_keys": list(missing_keys),
    }
    return sha256(json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")).hexdigest()

