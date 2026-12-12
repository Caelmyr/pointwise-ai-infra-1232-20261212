"""Restart snapshot for a baggage settlement round."""
from .service import round_summary


def checkpoint(store, round_id, report, plan):
    return {
        "round_id": round_id,
        "config_version": report.config_version,
        "settlement_fingerprint": report.fingerprint,
        "segments": store.segments(round_id),
        "plan": plan.payload(),
        "ledger": round_summary(store, round_id),
    }
