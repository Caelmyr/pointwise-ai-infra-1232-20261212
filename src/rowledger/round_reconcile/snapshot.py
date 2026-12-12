"""Restart snapshot for a baggage settlement round."""
from .service import round_summary


def checkpoint(store, round_id, report, plan, policy=None):
    config = store.round_config(round_id)
    return {
        "round_id": round_id,
        "policy": policy or config.get("policy", "whole_wait"),
        "config_version": report.config_version,
        "settlement_fingerprint": report.fingerprint,
        "segments": store.segments(round_id),
        "plan": plan.payload(),
        "state": store.round_state(round_id),
        "ledger": round_summary(store, round_id),
    }
