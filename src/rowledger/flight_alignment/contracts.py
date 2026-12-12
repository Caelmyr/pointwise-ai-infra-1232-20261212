"""Expected and observed baggage keys for one flight."""
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FlightBatch:
    flight_id: str
    expected_keys: tuple[str, ...]
    present_keys: tuple[str, ...]
    missing_keys: tuple[str, ...]

    @property
    def closed(self):
        return not self.missing_keys

    def payload(self):
        return {
            "flight_id": self.flight_id,
            "expected_keys": list(self.expected_keys),
            "present_keys": list(self.present_keys),
            "missing_keys": list(self.missing_keys),
            "closed": self.closed,
        }

