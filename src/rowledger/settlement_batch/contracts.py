"""Planning object for whole-round and flight-level settlement."""
from dataclasses import dataclass
from decimal import Decimal

from ..segment_intake import wire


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
        }

