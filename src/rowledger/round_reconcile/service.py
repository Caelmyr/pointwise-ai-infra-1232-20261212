"""Reconcile baggage totals, claims, and receipts."""
from hashlib import sha256
import json

from .contracts import AuditResult


def ledger_fingerprint(store, round_id):
    value = {
        "tickets": [row.payload() for row in store.tickets(round_id)],
        "receipts": [row.payload() for row in store.receipts(round_id)],
    }
    return sha256(json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")).hexdigest()


def audit(store, round_id, report, plan):
    tickets = store.tickets(round_id)
    receipts = store.receipts(round_id)
    receipt_ids = {row.ticket_id for row in receipts}
    flight_digests = {row.flight_id: row.fingerprint for row in report.flights}
    issues = []
    covered = {}
    for ticket in tickets:
        if ticket.status == "settled" and ticket.ticket_id not in receipt_ids:
            issues.append("settled-ticket-without-receipt")
        if ticket.kind == "flight":
            expected = tuple(flight_digests.get(flight) for flight in ticket.flights)
            if (ticket.target != f"flight:{ticket.flights[0]}"
                    or len(ticket.flights) != 1):
                issues.append("ticket-shape-mismatch")
            if ticket.fingerprint not in expected:
                issues.append("ticket-fingerprint-mismatch")
        elif ticket.fingerprint != report.fingerprint:
            issues.append("ticket-fingerprint-mismatch")
        if plan.pending and ticket.kind == "whole" and ticket.status == "pending":
            issues.append("ticket-while-flights-pending")
        for flight in ticket.flights:
            if flight in covered:
                issues.append("duplicate-flight-coverage")
            covered[flight] = ticket.ticket_id
    return AuditResult(
        round_id, report.fingerprint, ledger_fingerprint(store, round_id),
        len(tickets), len(receipts), tuple(plan.pending),
        not issues, tuple(sorted(set(issues))),
    )


def round_summary(store, round_id):
    return {
        "tickets": [row.payload() for row in store.tickets(round_id)],
        "receipts": [row.payload() for row in store.receipts(round_id)],
    }


def audit_identity(store, round_id, report):
    return {
        "round_id": round_id,
        "settlement": report.fingerprint,
        "ledger": ledger_fingerprint(store, round_id),
    }


def issue_counts(result):
    return {
        "valid": result.valid,
        "issues": len(result.issues),
        "codes": list(result.issues),
    }


def receipt_balance(store, round_id):
    tickets = store.tickets(round_id)
    receipts = store.receipts(round_id)
    return {
        "tickets": len(tickets),
        "receipts": len(receipts),
        "pending_targets": [
            row.target for row in tickets if row.status == "pending"
        ],
        "balanced": len(tickets) == len(receipts),
    }


def ticket_delta(before, after):
    old = {row["ticket_id"]: row for row in before}
    new = {row["ticket_id"]: row for row in after}
    return {
        "added": sorted(set(new) - set(old)),
        "removed": sorted(set(old) - set(new)),
        "changed": sorted(
            ticket_id for ticket_id in set(old) & set(new)
            if old[ticket_id].get("status") != new[ticket_id].get("status")
        ),
    }


def receipt_delta(before, after):
    old = {row["receipt_id"] for row in before}
    new = {row["receipt_id"] for row in after}
    return {"added": sorted(new - old), "removed": sorted(old - new)}


def snapshot_manifest(snapshot):
    return {
        "round_id": snapshot["round_id"],
        "fingerprint": snapshot["settlement_fingerprint"],
        "segments": len(snapshot["segments"]),
    }


def checkpoint_delta(before, after):
    return {
        "fingerprint_changed": (
            before["settlement_fingerprint"]
            != after["settlement_fingerprint"]
        ),
        "tickets": ticket_delta(
            before["ledger"]["tickets"], after["ledger"]["tickets"]
        ),
        "receipts": receipt_delta(
            before["ledger"]["receipts"], after["ledger"]["receipts"]
        ),
    }


def audit_codes(result):
    return {
        "valid": result.valid,
        "codes": list(result.issues),
        "pending_flights": list(result.pending_flights),
    }


def snapshot_counts(snapshot):
    return {
        "segments": len(snapshot["segments"]),
        "tickets": len(snapshot["ledger"]["tickets"]),
        "receipts": len(snapshot["ledger"]["receipts"]),
    }


def audit_manifest(result):
    return {
        "round_id": result.round_id,
        "valid": result.valid,
        "issues": list(result.issues),
        "counts": {
            "tickets": result.tickets,
            "receipts": result.receipts,
        },
    }

