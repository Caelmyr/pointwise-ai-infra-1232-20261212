"""Revision selection for baggage segments."""
import json

from .contracts import Isolation, SegmentError, segment_from_row


def content(row):
    return json.dumps(
        {key: value for key, value in row.items() if key != "revision"},
        ensure_ascii=False, sort_keys=True, separators=(",", ":"),
    )


def collapse(rows):
    groups = {}
    isolated = []
    for raw in rows:
        row = segment_from_row(raw)
        if not row.raw["valid"]:
            isolated.append(Isolation(row.segment_id, row.flight_id, "masked"))
            continue
        groups.setdefault(row.segment_id, []).append(row)
    selected = []
    duplicates = 0
    for segment_id in sorted(groups):
        items = sorted(groups[segment_id], key=lambda row: row.revision)
        newest = items[-1]
        latest = content(newest.raw)
        for row in items[:-1]:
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
    return tuple(selected), tuple(isolated), duplicates

