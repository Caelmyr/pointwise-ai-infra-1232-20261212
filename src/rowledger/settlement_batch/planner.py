"""Plan a whole-round settlement after all flight batches close."""
from .contracts import SettlementPlan


def plan_settlement(report):
    pending = tuple(
        row.flight_id for row in report.flights if not row.closed
    )
    scope = tuple(row.flight_id for row in report.flights)
    if pending:
        return SettlementPlan(
            "wait", None, scope, pending, None,
            "awaiting-flights", (), report.fingerprint,
        )
    return SettlementPlan(
        "whole", "whole", scope, (), report.overweight_fee,
        "complete", ("round",), report.fingerprint,
    )


def settlement_scope(plan):
    return {
        "flights": list(plan.scope),
        "pending": list(plan.pending),
        "kind": plan.kind,
        "amount": None if plan.amount is None else str(plan.amount),
    }
