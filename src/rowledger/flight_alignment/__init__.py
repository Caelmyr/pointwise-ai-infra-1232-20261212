"""Public flight batch alignment facade."""
from .contracts import FlightBatch
from .manifest import (
    closed_set, coverage_rows, flight_order, manifest_complete,
    manifest_delta, manifest_fingerprint, manifest_scope, manifest_size,
    missing_matrix, normalize_manifest, pending_set, coverage_ratio,
    expected_key_count, manifest_summary, missing_key_count, coverage_by_flight,
    comparison_rows, first_pending, batch_boundary, coverage_gap_rows,
    manifest_comparison_key, pending_flight_total, pending_key_total,
    validate_manifest,
)
from .service import align_flights, alignment_payload, closed_flights, pending_flights

__all__ = [
    "FlightBatch",
    "align_flights",
    "alignment_payload",
    "closed_flights",
    "closed_set",
    "coverage_rows",
    "flight_order",
    "manifest_complete",
    "manifest_delta",
    "manifest_fingerprint",
    "manifest_scope",
    "manifest_size",
    "missing_matrix",
    "normalize_manifest",
    "pending_set",
    "coverage_ratio",
    "coverage_by_flight",
    "comparison_rows",
    "first_pending",
    "batch_boundary",
    "coverage_gap_rows",
    "manifest_comparison_key",
    "pending_flight_total",
    "pending_key_total",
    "validate_manifest",
    "expected_key_count",
    "manifest_summary",
    "missing_key_count",
    "pending_flights",
]

