"""Representative baggage settlement, replay checks, and benchmark."""
from decimal import Decimal
from random import Random
from time import perf_counter
import tracemalloc

from .claims_gate import ClaimError
from .segment_intake import normalize_segments
from .weight_accumulator import accumulate_round


EARLY = (
    {"segment_id": "a1", "round_id": "ROUND-88", "flight_id": "CA101",
     "weight": "23", "revision": 2, "config_version": 52},
    {"segment_id": "a1", "round_id": "ROUND-88", "flight_id": "CA101",
     "weight": "23", "revision": 2, "config_version": 52},
    {"segment_id": "a1", "round_id": "ROUND-88", "flight_id": "CA101",
     "weight": "24", "revision": 1, "config_version": 52},
    {"segment_id": "a2", "round_id": "ROUND-88", "flight_id": "CA101",
     "weight": "18", "revision": 1, "config_version": 52},
    {"segment_id": "m1", "round_id": "ROUND-88", "flight_id": "MU202",
     "weight": "25", "revision": 1, "config_version": 52},
    {"segment_id": "m2", "round_id": "ROUND-88", "flight_id": "MU202",
     "weight": "21", "revision": 1, "config_version": 52},
    {"segment_id": "c1", "round_id": "ROUND-88", "flight_id": "CZ303",
     "weight": "22", "revision": 1, "config_version": 52},
    {"segment_id": "pad", "round_id": "ROUND-88", "flight_id": "CZ303",
     "weight": "999", "revision": 1, "config_version": 52, "valid": False},
)
LATE = (
    {"segment_id": "c2", "round_id": "ROUND-88", "flight_id": "CZ303",
     "weight": "18", "revision": 1, "config_version": 52},
)
EXPECTED = {
    "CA101": ("a1", "a2"),
    "MU202": ("m1", "m2"),
    "CZ303": ("c1", "c2"),
}


def _for_round(rows, round_id):
    return [{**dict(row), "round_id": round_id} for row in rows]


def _claim(workbench, ticket):
    return workbench.claim(
        ticket["ticket_id"], ticket["target"],
        ticket["config_version"], ticket["fingerprint"],
    )


def _expected_receipts(workbench, round_id):
    return sum(
        Decimal(ticket["amount"])
        for ticket in workbench.tickets(round_id)
        if ticket["status"] == "settled"
    )


def run_flight_first(workbench, round_id="ROUND-88"):
    """Closed flights settle first; late flights add supplementary tickets."""
    workbench.configure(round_id, EXPECTED, 52, "20", "5",
                        policy="flight_first")
    early_ingest = workbench.ingest(_for_round(EARLY, round_id))
    early_report = workbench.report(round_id).payload()
    early_prepare = workbench.prepare(round_id)
    early_tickets = {
        ticket["flights"][0]: ticket for ticket in early_prepare["tickets"]
    }
    # CA101 and MU202 are claimable while CZ303 still waits.
    assert sorted(early_tickets) == ["CA101", "MU202"]
    assert early_tickets["CA101"]["amount"] == "15"
    assert early_tickets["MU202"]["amount"] == "30"
    assert all(ticket["target"] == f"flight:{flight}"
               for flight, ticket in early_tickets.items())
    waiting_state = workbench.state(round_id)
    assert waiting_state["pending_flights"] == ["CZ303"]
    assert waiting_state["missing_segments"] == {"CZ303": ["c2"]}

    early_receipts = [
        _claim(workbench, ticket) for ticket in early_prepare["tickets"]
    ]
    # Re-preparing changes nothing: no duplicate tickets, no double payment.
    re_prepare = workbench.prepare(round_id)
    assert re_prepare["tickets"] == []
    late_ingest = workbench.ingest(_for_round(LATE, round_id))
    final_report = workbench.report(round_id).payload()
    late_prepare = workbench.prepare(round_id)
    assert [ticket["flights"][0] for ticket in late_prepare["tickets"]] == [
        "CZ303"
    ]
    cz_ticket = late_prepare["tickets"][0]
    assert cz_ticket["amount"] == "10"
    late_receipt = _claim(workbench, cz_ticket)

    # The two early receipts are read back byte-for-byte unchanged.
    stored = {row.ticket_id: row.payload()
              for row in workbench.store.receipts(round_id)}
    for receipt in early_receipts:
        assert stored[receipt["ticket"]["ticket_id"]] == receipt["receipt"]

    paid_total = _expected_receipts(workbench, round_id)
    assert paid_total == Decimal("55")
    return {
        "policy": "flight_first",
        "early_ingest": early_ingest,
        "early_report": early_report,
        "early_prepare": early_prepare,
        "waiting_state": waiting_state,
        "early_receipts": early_receipts,
        "re_prepare": re_prepare,
        "late_ingest": late_ingest,
        "final_report": final_report,
        "late_prepare": late_prepare,
        "late_receipt": late_receipt,
        "receipt_total": str(paid_total),
        "audit": workbench.audit(round_id),
        "snapshot": workbench.snapshot(round_id),
        "counts": workbench.counts(round_id),
    }


def run_whole_wait(workbench, round_id="ROUND-88"):
    """Whole round waits for every flight, then issues one round ticket."""
    workbench.configure(round_id, EXPECTED, 52, "20", "5",
                        policy="whole_wait")
    early_ingest = workbench.ingest(_for_round(EARLY, round_id))
    early_report = workbench.report(round_id).payload()
    waiting = workbench.prepare(round_id)
    assert waiting["ticket"] is None
    waiting_state = workbench.state(round_id)
    assert waiting_state["pending_flights"] == ["CZ303"]
    assert waiting_state["missing_segments"] == {"CZ303": ["c2"]}
    late_ingest = workbench.ingest(_for_round(LATE, round_id))
    final_report = workbench.report(round_id).payload()
    built = workbench.prepare(round_id)
    ticket = built["ticket"]
    assert ticket["kind"] == "whole"
    assert ticket["target"] == "round"
    assert ticket["flights"] == ["CA101", "CZ303", "MU202"]
    assert ticket["amount"] == "55"
    settled = _claim(workbench, ticket)
    return {
        "policy": "whole_wait",
        "early_ingest": early_ingest,
        "early_report": early_report,
        "waiting": waiting,
        "waiting_state": waiting_state,
        "late_ingest": late_ingest,
        "final_report": final_report,
        "built": built,
        "settled": settled,
        "audit": workbench.audit(round_id),
        "counts": workbench.counts(round_id),
    }


def sample(workbench, policy="flight_first", round_id=None):
    if round_id is None:
        round_id = "ROUND-88" if policy == "flight_first" else "ROUND-99"
    if policy == "flight_first":
        return run_flight_first(workbench, round_id)
    if policy == "whole_wait":
        return run_whole_wait(workbench, round_id)
    raise ValueError(f"unknown settlement policy {policy!r}")


def failure_probes(workbench, round_id="ROUND-88-PROBE"):
    """Every invalid claim must be refused; none of them writes a receipt."""
    workbench.configure(round_id, EXPECTED, 52, "20", "5",
                        policy="flight_first")
    early_rows = _for_round(EARLY, round_id)
    workbench.ingest(early_rows)
    early = workbench.prepare(round_id)
    by_flight = {ticket["flights"][0]: ticket for ticket in early["tickets"]}
    ca, mu = by_flight["CA101"], by_flight["MU202"]

    # CZ303 is not closed: no claimable ticket must exist for it.
    assert all(ticket["flights"] != ["CZ303"]
               for ticket in workbench.tickets(round_id))

    probes = []

    def probe(name, ticket, target, version, fingerprint):
        before = workbench.counts(round_id)["receipts"]
        try:
            workbench.claim(ticket["ticket_id"], target, version, fingerprint)
        except ClaimError as error:
            reason = str(error)
        else:
            reason = "UNEXPECTED-SUCCESS"
        after = workbench.counts(round_id)["receipts"]
        assert reason != "UNEXPECTED-SUCCESS" and before == after
        probes.append({"name": name, "reason": reason})

    probe("round-target-on-flight-ticket", ca, "round", 52,
          ca["fingerprint"])
    probe("other-flight-target", ca, "flight:MU202", 52, ca["fingerprint"])
    probe("stale-fingerprint", mu, mu["target"], 52, "stale")
    probe("wrong-config-version", mu, mu["target"], 51, mu["fingerprint"])
    # A settled ticket cannot be claimed a second time.
    _claim(workbench, ca)
    probe("duplicate-claim", ca, ca["target"], 52, ca["fingerprint"])
    return {"round_id": round_id, "probes": probes,
            "counts": workbench.counts(round_id)}



def generated_segments(count, seed):
    rng = Random(seed)
    rows = []
    for index in range(count):
        rows.append({
            "segment_id": f"s-{index:05d}",
            "round_id": "BENCH",
            "flight_id": f"F{index % 4}",
            "weight": str(rng.randrange(5, 35)),
            "revision": 1,
            "config_version": 52,
        })
    return rows


def fuzz(count, turns, seed):
    rows = generated_segments(count, seed)
    expected = {f"F{i}": tuple(f"s-{j:05d}" for j in range(i, count, 4)) for i in range(4)}
    baseline = accumulate_round(
        "BENCH", normalize_segments(rows, "BENCH", 52).segments,
        expected, 52, "20", "5",
    ).payload()
    rng = Random(seed)
    for _ in range(turns):
        replay = [dict(row) for row in rows]
        rng.shuffle(replay)
        replay.extend(replay[::max(1, count // 7)])
        current = accumulate_round(
            "BENCH", normalize_segments(replay, "BENCH", 52).segments,
            expected, 52, "20", "5",
        ).payload()
        if current != baseline:
            raise AssertionError("partition or replay changed settlement")
    return {"segments": count, "turns": turns, "stable": True,
            "fingerprint": baseline["fingerprint"]}


def benchmark(count, runs):
    rows = generated_segments(count, 47)
    expected = {f"F{i}": tuple(f"s-{j:05d}" for j in range(i, count, 4)) for i in range(4)}
    rng = Random(47)
    tracemalloc.start()
    started = perf_counter()
    fingerprints = []
    for _ in range(runs):
        replay = [dict(row) for row in rows]
        rng.shuffle(replay)
        report = accumulate_round(
            "BENCH", normalize_segments(replay, "BENCH", 52).segments,
            expected, 52, "20", "5",
        )
        fingerprints.append(report.fingerprint)
    elapsed = perf_counter() - started
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    if len(set(fingerprints)) != 1:
        raise AssertionError("benchmark settlement was not deterministic")
    return {"segments": count, "runs": runs, "seconds": round(elapsed, 6),
            "segments_per_second": round(count * runs / max(elapsed, 1e-9), 2),
            "peak_bytes": peak}

