"""Baggage round audit result."""
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AuditResult:
    round_id: str
    settlement_fingerprint: str
    ledger_fingerprint: str
    tickets: int
    receipts: int
    pending_flights: tuple[str, ...]
    valid: bool
    issues: tuple[str, ...]

    def payload(self):
        return {
            "round_id": self.round_id,
            "settlement_fingerprint": self.settlement_fingerprint,
            "ledger_fingerprint": self.ledger_fingerprint,
            "tickets": self.tickets,
            "receipts": self.receipts,
            "pending_flights": list(self.pending_flights),
            "valid": self.valid,
            "issues": list(self.issues),
        }

