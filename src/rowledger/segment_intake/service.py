"""Normalize baggage segments against durable history."""
from .contracts import Isolation, SegmentError, SegmentIntake, segment_from_row
from .revisions import collapse, content


def normalize_segments(rows, round_id=None, config_version=None):
    if not isinstance(rows, (list, tuple)):
        raise SegmentError("segments must be a list")
    for row in rows:
        if not isinstance(row, dict):
            raise SegmentError("segment must be an object")
        if round_id is not None and str(row.get("round_id", "")).strip() != str(round_id):
            raise SegmentError("segment belongs to another round")
        if config_version is not None:
            try:
                actual = int(row.get("config_version"))
            except (TypeError, ValueError):
                raise SegmentError("config_version must be integer") from None
            if actual != int(config_version):
                raise SegmentError("segment belongs to another configuration")
    segments, isolated, duplicates = collapse(rows)
    return SegmentIntake(segments, isolated, duplicates)


def merge_stored_segments(stored, incoming):
    groups = {}
    for raw in [*stored, *incoming]:
        row = segment_from_row(raw)
        groups.setdefault(row.segment_id, []).append(row)
    selected = []
    isolated = []
    duplicates = 0
    for segment_id in sorted(groups):
        rows = groups[segment_id]
        valid = [row for row in rows if row.raw["valid"]]
        for row in rows:
            if not row.raw["valid"]:
                isolated.append(Isolation(row.segment_id, row.flight_id, "masked"))
        if not valid:
            continue
        ordered = sorted(valid, key=lambda row: row.revision)
        newest = ordered[-1]
        latest = content(newest.raw)
        for row in ordered[:-1]:
            if row.revision < newest.revision:
                isolated.append(
                    Isolation(row.segment_id, row.flight_id, "older-revision")
                )
            elif content(row.raw) == latest:
                duplicates += 1
            else:
                raise SegmentError(
                    f"conflicting revision {segment_id} {row.revision}"
                )
        selected.append(newest)
    return SegmentIntake(tuple(selected), tuple(isolated), duplicates)


def segment_flight_counts(segments):
    counts = {}
    for row in segments:
        counts[row.flight_id] = counts.get(row.flight_id, 0) + 1
    return dict(sorted(counts.items()))


def segment_total(segments):
    return len(segments)
