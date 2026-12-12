"""Public baggage segment intake facade."""
from .contracts import Segment, SegmentError, SegmentIntake, wire
from .service import (
    merge_stored_segments, normalize_segments, segment_flight_counts,
    segment_total,
)

__all__ = [
    "Segment",
    "SegmentError",
    "SegmentIntake",
    "merge_stored_segments",
    "normalize_segments",
    "segment_flight_counts",
    "segment_total",
    "wire",
]

