"""Durable settlement ticket and receipt records."""
from dataclasses import dataclass


class LedgerError(ValueError):
    """A billing transition is invalid."""


@dataclass(frozen=True, slots=True)
class TicketRecord:
    ticket_id: str
    round_id: str
    kind: str
    target: str
    flights: tuple[str, ...]
    amount: str
    relation: str
    config_version: int
    fingerprint: str
    status: str

    def payload(self):
        return {
            "ticket_id": self.ticket_id,
            "round_id": self.round_id,
            "kind": self.kind,
            "target": self.target,
            "flights": list(self.flights),
            "amount": self.amount,
            "relation": self.relation,
            "config_version": self.config_version,
            "fingerprint": self.fingerprint,
            "status": self.status,
        }


@dataclass(frozen=True, slots=True)
class ReceiptRecord:
    receipt_id: str
    ticket_id: str
    round_id: str
    target: str
    amount: str
    fingerprint: str

    def payload(self):
        return {
            "receipt_id": self.receipt_id,
            "ticket_id": self.ticket_id,
            "round_id": self.round_id,
            "target": self.target,
            "amount": self.amount,
            "fingerprint": self.fingerprint,
        }

