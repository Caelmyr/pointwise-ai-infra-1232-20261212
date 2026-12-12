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

