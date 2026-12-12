"""Align observed baggage segments with expected flight manifests."""
from .contracts import FlightBatch


def align_flights(segments, expected_keys):
    by_flight = {}
    for row in segments:
        by_flight.setdefault(row.flight_id, set()).add(row.segment_id)
    batches = []
    for flight_id, keys in sorted(expected_keys.items()):
        expected = tuple(sorted(set(keys)))
        present_set = by_flight.get(flight_id, set())
        present = tuple(sorted(present_set & set(expected)))
        missing = tuple(sorted(set(expected) - present_set))
        batches.append(FlightBatch(flight_id, expected, present, missing))
    return tuple(batches)


def alignment_payload(batches):
    return {
        row.flight_id: row.payload() for row in batches
    }


def closed_flights(batches):
    return tuple(row.flight_id for row in batches if row.closed)


def pending_flights(batches):
    return tuple(row.flight_id for row in batches if not row.closed)
