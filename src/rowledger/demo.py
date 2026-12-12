"""Representative baggage settlement, replay checks, and benchmark."""
from random import Random
from time import perf_counter
import tracemalloc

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


def sample(workbench):
    configured = workbench.configure("ROUND-88", EXPECTED, 52, "20", "5")
    early_ingest = workbench.ingest([dict(row) for row in EARLY])
    early = workbench.report("ROUND-88").payload()
    waiting = workbench.prepare("ROUND-88")
    late = workbench.ingest([dict(row) for row in LATE])
    final = workbench.report("ROUND-88").payload()
    built = workbench.prepare("ROUND-88")
    ticket = built["ticket"]
    settled = workbench.claim(
        ticket["ticket_id"], ticket["target"], 52, ticket["fingerprint"]
    )
    return {
        "configured": configured,
        "early_ingest": early_ingest,
        "early": early,
        "waiting": waiting,
        "late": late,
        "final": final,
        "built": built,
        "settled": settled,
        "audit": workbench.audit("ROUND-88"),
        "counts": workbench.counts("ROUND-88"),
    }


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

