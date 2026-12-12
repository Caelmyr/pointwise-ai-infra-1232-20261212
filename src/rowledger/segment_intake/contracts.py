"""Validated baggage weighing segments."""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation


class SegmentError(ValueError):
    """A baggage segment is invalid."""


def decimal_of(value, name):
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise SegmentError(f"{name} must be decimal") from None
    if not result.is_finite():
        raise SegmentError(f"{name} must be finite")
    return result


def wire(value):
    result = value if isinstance(value, Decimal) else Decimal(str(value))
    text = format(result.normalize(), "f")
    return "0" if text in {"", "-0"} else text


def word(value, name):
    if not isinstance(value, str) or not value.strip():
        raise SegmentError(f"{name} must be non-empty")
    return value.strip()


def integer(value, name):
    if isinstance(value, bool):
        raise SegmentError(f"{name} must be integer")
    try:
        result = int(value)
    except (TypeError, ValueError):
        raise SegmentError(f"{name} must be integer") from None
    if result < 1:
        raise SegmentError(f"{name} must be positive")
    return result


def flag(value):
    if isinstance(value, bool):
        return value
    if value in (0, 1):
        return bool(value)
    if isinstance(value, str) and value.strip().lower() in {
        "true", "false", "1", "0", "yes", "no",
    }:
        return value.strip().lower() in {"true", "1", "yes"}
    raise SegmentError("valid must be boolean")


@dataclass(frozen=True, slots=True)
class Segment:
    segment_id: str
    round_id: str
    flight_id: str
    weight: Decimal
    revision: int
    config_version: int
    raw: dict


@dataclass(frozen=True, slots=True)
class Isolation:
    segment_id: str
    flight_id: str
    reason: str

    def payload(self):
        return {
            "segment_id": self.segment_id,
            "flight_id": self.flight_id,
            "reason": self.reason,
        }


@dataclass(frozen=True, slots=True)
class SegmentIntake:
    segments: tuple[Segment, ...]
    isolated: tuple[Isolation, ...]
    duplicates: int

    @property
    def segment_ids(self):
        return tuple(row.segment_id for row in self.segments)

    def payload(self):
        return {
            "accepted": len(self.segments),
            "duplicates": self.duplicates,
            "isolated": [row.payload() for row in self.isolated],
            "segment_ids": list(self.segment_ids),
        }


def segment_from_row(row):
    if not isinstance(row, dict):
        raise SegmentError("segment must be an object")
    segment_id = word(row.get("segment_id"), "segment_id")
    round_id = word(row.get("round_id"), "round_id")
    flight_id = word(row.get("flight_id"), "flight_id").upper()
    weight = decimal_of(row.get("weight"), "weight")
    if weight <= 0:
        raise SegmentError("weight must be positive")
    raw = dict(row)
    raw["valid"] = flag(row.get("valid", True))
    return Segment(
        segment_id, round_id, flight_id, weight,
        integer(row.get("revision", 1), "revision"),
        integer(row.get("config_version"), "config_version"), raw,
    )

