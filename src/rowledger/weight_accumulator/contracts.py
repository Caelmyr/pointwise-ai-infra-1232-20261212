"""Per-flight and whole-round baggage totals."""
from dataclasses import dataclass
from decimal import Decimal

from ..segment_intake import wire


@dataclass(frozen=True, slots=True)
class FlightTotals:
    flight_id: str
    weight: Decimal
    overweight_fee: Decimal
    segment_count: int
    closed: bool
    missing_keys: tuple[str, ...]
    fingerprint: str

    def payload(self):
        return {
            "weight": wire(self.weight),
            "overweight_fee": wire(self.overweight_fee),
            "segment_count": self.segment_count,
            "closed": self.closed,
            "missing_keys": list(self.missing_keys),
            "fingerprint": self.fingerprint,
        }


@dataclass(frozen=True, slots=True)
class RoundTotals:
    round_id: str
    config_version: int
    flights: tuple[FlightTotals, ...]
    all_closed: bool
    weight: Decimal
    overweight_fee: Decimal
    fingerprint: str

    def payload(self):
        return {
            "round_id": self.round_id,
            "config_version": self.config_version,
            "flights": {
                row.flight_id: row.payload() for row in self.flights
            },
            "all_closed": self.all_closed,
            "weight": wire(self.weight),
            "overweight_fee": wire(self.overweight_fee),
            "fingerprint": self.fingerprint,
        }

