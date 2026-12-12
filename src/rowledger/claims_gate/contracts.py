"""Baggage settlement claim decision."""
from dataclasses import dataclass


class ClaimError(ValueError):
    """A baggage settlement claim is invalid."""


@dataclass(frozen=True, slots=True)
class ClaimDecision:
    allowed: bool
    reason: str
    target: str
    status: str

    def payload(self):
        return {
            "allowed": self.allowed,
            "reason": self.reason,
            "target": self.target,
            "status": self.status,
        }

