"""Accumulate baggage weight and per-bag overweight charges."""
from decimal import Decimal

from ..flight_alignment import align_flights
from ..segment_intake import SegmentError
from .contracts import FlightTotals, RoundTotals
from .digest import flight_fingerprint, settlement_fingerprint


def accumulate_round(
    round_id,
    segments,
    expected_keys,
    config_version,
    allowance="20",
    rate="5",
):
    versions = {row.config_version for row in segments}
    if len(versions) > 1 or (
        versions and next(iter(versions)) != int(config_version)
    ):
        raise SegmentError("mixed configuration evidence")
    unexpected = sorted({row.flight_id for row in segments} - set(expected_keys))
    if unexpected:
        raise SegmentError("unexpected flight")
    allowance = Decimal(str(allowance))
    rate = Decimal(str(rate))
    if allowance < 0 or rate <= 0:
        raise SegmentError("fee configuration must be positive")
    batches = {row.flight_id: row for row in align_flights(segments, expected_keys)}
    totals = []
    for flight_id in sorted(expected_keys):
        rows = [row for row in segments if row.flight_id == flight_id]
        weight = sum((row.weight for row in rows), Decimal(0))
        fee = sum(
            (max(Decimal(0), row.weight - allowance) * rate for row in rows),
            Decimal(0),
        )
        batch = batches[flight_id]
        flight_ids = tuple(sorted(row.segment_id for row in rows))
        digest = flight_fingerprint(
            round_id, int(config_version), flight_id, weight, fee,
            flight_ids, batch.missing_keys,
        )
        totals.append(FlightTotals(
            flight_id, weight, fee, len(rows), batch.closed,
            batch.missing_keys, digest,
        ))
    total_weight = sum((row.weight for row in totals), Decimal(0))
    total_fee = sum((row.overweight_fee for row in totals), Decimal(0))
    ids = tuple(sorted(row.segment_id for row in segments))
    all_closed = all(row.closed for row in totals)
    fingerprint = settlement_fingerprint(
        round_id, int(config_version), totals, ids
    )
    return RoundTotals(
        round_id, int(config_version), tuple(totals), all_closed,
        total_weight, total_fee, fingerprint,
    )


def round_statistics(report):
    return {
        "flights": len(report.flights),
        "closed": sum(row.closed for row in report.flights),
        "pending": sum(not row.closed for row in report.flights),
        "segments": sum(row.segment_count for row in report.flights),
    }


def flight_summary(report):
    return {
        row.flight_id: {
            "weight": str(row.weight),
            "fee": str(row.overweight_fee),
            "segments": row.segment_count,
            "closed": row.closed,
        }
        for row in report.flights
    }


def fee_total(report):
    return sum((row.overweight_fee for row in report.flights), report.overweight_fee * 0)


def pending_flight_count(report):
    return sum(not row.closed for row in report.flights)


def closed_flight_count(report):
    return sum(row.closed for row in report.flights)


def final_total_payload(report):
    return {
        "weight": str(report.weight),
        "overweight_fee": str(report.overweight_fee),
        "all_closed": report.all_closed,
        "flights": flight_summary(report),
    }


def report_delta(before, after):
    return {
        "before": final_total_payload(before),
        "after": final_total_payload(after),
        "fingerprint_changed": before.fingerprint != after.fingerprint,
    }


def close_ratio(report):
    total = len(report.flights)
    return "1" if total == 0 else f"{closed_flight_count(report)}/{total}"


def fee_breakdown(report):
    return {
        row.flight_id: {
            "weight": str(row.weight),
            "fee": str(row.overweight_fee),
        }
        for row in report.flights
    }


def total_segments(report):
    return sum(row.segment_count for row in report.flights)


def average_bag_weight(report):
    count = total_segments(report)
    if count == 0:
        return None
    return report.weight / count
