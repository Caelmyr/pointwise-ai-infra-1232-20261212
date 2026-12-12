"""Claim history and target coverage helpers."""
from collections import Counter


def ticket_view(ticket):
    return {
        "ticket_id": ticket.ticket_id,
        "target": ticket.target,
        "kind": ticket.kind,
        "flights": list(ticket.flights),
        "amount": ticket.amount,
        "status": ticket.status,
    }


def claim_history(tickets, receipts):
    by_ticket = {row.ticket_id: row for row in receipts}
    return tuple({
        **ticket_view(ticket),
        "receipt": (
            None if ticket.ticket_id not in by_ticket
            else by_ticket[ticket.ticket_id].payload()
        ),
    } for ticket in tickets)


def target_ledger(tickets):
    result = {}
    for ticket in tickets:
        result.setdefault(ticket.target, []).append(ticket.ticket_id)
    return result


def overlapping_targets(tickets):
    return {
        target: ids for target, ids in target_ledger(tickets).items()
        if len(ids) > 1
    }


def pending_targets(tickets):
    return tuple(row.target for row in tickets if row.status == "pending")


def claim_counts(tickets, receipts):
    return {
        "tickets": len(tickets),
        "pending": sum(row.status == "pending" for row in tickets),
        "settled": sum(row.status == "settled" for row in tickets),
        "receipts": len(receipts),
        "kinds": dict(sorted(Counter(row.kind for row in tickets).items())),
    }


def flight_coverage(tickets):
    coverage = {}
    for ticket in tickets:
        for flight in ticket.flights:
            coverage.setdefault(flight, []).append(ticket.ticket_id)
    return coverage


def duplicate_payment_guard(tickets, receipts):
    receipt_ids = {row.ticket_id for row in receipts}
    return {
        "duplicate_receipts": [
            row.ticket_id for row in tickets
            if row.status != "settled" and row.ticket_id in receipt_ids
        ],
        "unpaid_settled": [
            row.ticket_id for row in tickets
            if row.status == "settled" and row.ticket_id not in receipt_ids
        ],
    }


def claim_manifest(tickets, receipts):
    return {
        "history": list(claim_history(tickets, receipts)),
        "counts": claim_counts(tickets, receipts),
        "overlaps": overlapping_targets(tickets),
    }


def settled_ticket_ids(tickets):
    return tuple(row.ticket_id for row in tickets if row.status == "settled")


def receipt_targets(receipts):
    return tuple(row.target for row in receipts)


def claim_balance(tickets, receipts):
    return {
        "tickets": len(tickets),
        "receipts": len(receipts),
        "pending_targets": list(pending_targets(tickets)),
        "balanced": len(tickets) == len(receipts),
    }


def ticket_kind_counts(tickets):
    return dict(sorted(Counter(row.kind for row in tickets).items()))


def claim_target_map(tickets):
    return {row.target: row.status for row in tickets}


def settled_targets(tickets):
    return tuple(row.target for row in tickets if row.status == "settled")


def paid_targets(tickets, receipts):
    paid = {row.ticket_id for row in receipts}
    return tuple(
        row.target for row in tickets if row.ticket_id in paid
    )


def unclaimed_targets(tickets):
    return tuple(row.target for row in tickets if row.status == "pending")


def claim_status_map(tickets):
    return {
        row.target: {
            "status": row.status,
            "ticket_id": row.ticket_id,
            "flights": list(row.flights),
        }
        for row in tickets
    }
