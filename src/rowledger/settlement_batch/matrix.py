"""Settlement matrices and state transitions."""
from hashlib import sha256
import json


def flight_scope_matrix(report):
    return tuple({
        "flight_id": row.flight_id,
        "closed": row.closed,
        "weight": str(row.weight),
        "fee": str(row.overweight_fee),
    } for row in report.flights)


def pending_flights(report):
    return tuple(row.flight_id for row in report.flights if not row.closed)


def ready_flights(report):
    return tuple(row.flight_id for row in report.flights if row.closed)


def fee_matrix(report):
    return {row.flight_id: str(row.overweight_fee) for row in report.flights}


def plan_identity(plan):
    return sha256(json.dumps(
        plan.payload(), ensure_ascii=False, sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")).hexdigest()


def plan_transition(before, after):
    return {
        "action_changed": before.action != after.action,
        "newly_ready": sorted(set(before.pending) - set(after.pending)),
        "still_pending": sorted(set(after.pending)),
        "fingerprint_changed": before.fingerprint != after.fingerprint,
    }


def plan_counts(report, plan):
    return {
        "flights": len(report.flights),
        "pending": len(plan.pending),
        "ready": len(report.flights) - len(plan.pending),
        "can_issue": plan.creates_claim,
    }


def claim_target(plan):
    return plan.accepted_targets[0] if plan.accepted_targets else None


def plan_snapshot(report, plan):
    return {
        "plan": plan.payload(),
        "counts": plan_counts(report, plan),
        "flights": list(flight_scope_matrix(report)),
        "fees": fee_matrix(report),
    }


def ready_fee_total(report):
    return sum(
        (row.overweight_fee for row in report.flights if row.closed),
        report.overweight_fee * 0,
    )


def pending_fee_total(report):
    return sum(
        (row.overweight_fee for row in report.flights if not row.closed),
        report.overweight_fee * 0,
    )


def flight_claim_targets(plan):
    return tuple(plan.scope) if plan.creates_claim else ()


def settlement_summary(report, plan):
    return {
        "plan": plan.payload(),
        "ready_flights": list(ready_flights(report)),
        "pending_flights": list(pending_flights(report)),
        "ready_fee": str(ready_fee_total(report)),
        "pending_fee": str(pending_fee_total(report)),
        "targets": list(flight_claim_targets(plan)),
    }


def target_matrix(plan):
    return tuple({
        "flight_id": flight,
        "claimable": plan.creates_claim,
        "target": claim_target(plan),
    } for flight in plan.scope)


def pending_reason(plan):
    return "none" if not plan.pending else "missing-flight-segments"


def plan_delta(before, after):
    return {
        "before_action": before.action,
        "after_action": after.action,
        "cleared": sorted(set(before.pending) - set(after.pending)),
        "remaining": sorted(set(after.pending)),
    }


def ready_map(report):
    return {
        row.flight_id: row.closed for row in report.flights
    }


def target_state(report, plan):
    return {
        "can_issue": plan.creates_claim,
        "target": claim_target(plan),
        "flights": ready_map(report),
        "pending": list(plan.pending),
    }
