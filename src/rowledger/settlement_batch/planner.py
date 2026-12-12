"""Plan whole-round or flight-first settlement from a closed evidence report."""
from .contracts import FlightClaim, POLICIES, SettlementPlan


def plan_settlement(report, policy="whole_wait"):
    if policy not in POLICIES:
        raise ValueError(f"unknown settlement policy {policy!r}")
    pending = tuple(
        row.flight_id for row in report.flights if not row.closed
    )
    scope = tuple(row.flight_id for row in report.flights)
    if policy == "whole_wait":
        return _plan_whole(report, scope, pending)
    return _plan_flight_first(report, scope, pending)


def _plan_whole(report, scope, pending):
    if pending:
        return SettlementPlan(
            "wait", None, scope, pending, None,
            "awaiting-flights", (), report.fingerprint,
            policy="whole_wait",
        )
    return SettlementPlan(
        "whole", "whole", scope, (), report.overweight_fee,
        "complete", ("round",), report.fingerprint,
        policy="whole_wait",
    )


def _plan_flight_first(report, scope, pending):
    claims = tuple(
        FlightClaim(
            flight_id=row.flight_id,
            amount=row.overweight_fee,
            fingerprint=row.fingerprint,
            target=f"flight:{row.flight_id}",
        )
        for row in report.flights if row.closed
    )
    if not claims:
        return SettlementPlan(
            "wait", None, scope, pending, None,
            "awaiting-flights", (), report.fingerprint,
            policy="flight_first",
        )
    amount = sum((row.amount for row in claims), report.overweight_fee * 0)
    return SettlementPlan(
        "flight", "flight", scope, pending, amount,
        "flight-settlement",
        tuple(row.target for row in claims),
        report.fingerprint,
        policy="flight_first",
        claims=claims,
    )


def settlement_scope(plan):
    return {
        "flights": list(plan.scope),
        "pending": list(plan.pending),
        "kind": plan.kind,
        "amount": None if plan.amount is None else str(plan.amount),
    }
