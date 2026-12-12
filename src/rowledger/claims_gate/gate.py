"""Validate settlement ticket target and identity."""
from .contracts import ClaimDecision, ClaimError


def verify_ticket(ticket, target, version, fingerprint):
    if ticket.status != "pending":
        return ClaimDecision(False, "ticket-not-pending", str(target),
                             ticket.status)
    if not _shape_matches(ticket):
        return ClaimDecision(False, "ticket-shape-mismatch", str(target),
                             ticket.status)
    if ticket.target != str(target):
        return ClaimDecision(False, "flight-or-round-mismatch", str(target),
                             ticket.status)
    if not _target_in_scope(ticket, str(target)):
        return ClaimDecision(False, "ticket-scope-mismatch", str(target),
                             ticket.status)
    if ticket.config_version != int(version):
        return ClaimDecision(False, "configuration-mismatch", str(target),
                             ticket.status)
    if ticket.fingerprint != str(fingerprint):
        return ClaimDecision(False, "settlement-fingerprint-mismatch",
                             str(target), ticket.status)
    return ClaimDecision(True, "eligible", str(target), ticket.status)


def _shape_matches(ticket):
    if ticket.kind == "flight":
        return (
            ticket.target.startswith("flight:")
            and len(ticket.flights) == 1
            and ticket.target == f"flight:{ticket.flights[0]}"
        )
    if ticket.kind == "whole":
        return ticket.target == "round" and len(ticket.flights) >= 1
    return False


def _target_in_scope(ticket, target):
    if ticket.kind == "whole":
        return target == "round"
    return target == f"flight:{ticket.flights[0]}"


def claim_ticket(store, ticket_id, target, version, fingerprint):
    ticket = store.ticket(ticket_id)
    decision = verify_ticket(ticket, target, version, fingerprint)
    if not decision.allowed:
        raise ClaimError(decision.reason)
    receipt = store.settle(ticket_id, target, version, fingerprint)
    return {
        "decision": decision.payload(),
        "ticket": store.ticket(ticket_id).payload(),
        "receipt": receipt.payload(),
    }


def target_parts(target):
    parts = str(target).split(":", 1)
    if len(parts) != 2 or not all(parts):
        raise ClaimError("target must be kind:identity")
    return parts[0], parts[1]
