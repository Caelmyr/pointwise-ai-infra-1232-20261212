"""Planning object for whole-round and flight-level settlement."""
from dataclasses import dataclass, field
from decimal import Decimal

from ..segment_intake import wire


POLICIES = ("flight_first", "whole_wait")


@dataclass(frozen=True, slots=True)
class FlightClaim:
    """A concrete flight-level ticket the workbench must persist."""

    flight_id: str
    amount: Decimal
    fingerprint: str
    target: str

    def payload(self):
        return {
            "flight_id": self.flight_id,
            "target": self.target,
            "amount": wire(self.amount),
            "fingerprint": self.fingerprint,
        }


@dataclass(frozen=True, slots=True)
class SettlementPlan:
    action: str
    kind: str | None
    scope: tuple[str, ...]
    pending: tuple[str, ...]
    amount: Decimal | None
    relation: str
    accepted_targets: tuple[str, ...]
    fingerprint: str
    policy: str = "whole_wait"
    claims: tuple[FlightClaim, ...] = field(default_factory=tuple)

    @property
    def creates_claim(self):
        return self.kind is not None

    def payload(self):
        return {
            "action": self.action,
            "kind": self.kind,
            "scope": list(self.scope),
            "pending": list(self.pending),
            "amount": None if self.amount is None else wire(self.amount),
            "relation": self.relation,
            "accepted_targets": list(self.accepted_targets),
            "fingerprint": self.fingerprint,
            "policy": self.policy,
            "claims": [row.payload() for row in self.claims],
        }
