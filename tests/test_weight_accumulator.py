from decimal import Decimal
import unittest

from rowledger.segment_intake import normalize_segments
from rowledger.weight_accumulator import accumulate_round, round_statistics

EARLY = [
    {"segment_id": "a1", "round_id": "R", "flight_id": "CA101",
     "weight": "23", "revision": 1, "config_version": 52},
    {"segment_id": "a2", "round_id": "R", "flight_id": "CA101",
     "weight": "18", "revision": 1, "config_version": 52},
    {"segment_id": "m1", "round_id": "R", "flight_id": "MU202",
     "weight": "25", "revision": 1, "config_version": 52},
    {"segment_id": "m2", "round_id": "R", "flight_id": "MU202",
     "weight": "21", "revision": 1, "config_version": 52},
    {"segment_id": "c1", "round_id": "R", "flight_id": "CZ303",
     "weight": "22", "revision": 1, "config_version": 52},
]
LATE = {"segment_id": "c2", "round_id": "R", "flight_id": "CZ303",
        "weight": "18", "revision": 1, "config_version": 52}
EXPECTED = {"CA101": ("a1", "a2"), "MU202": ("m1", "m2"),
            "CZ303": ("c1", "c2")}


def report(rows=EARLY):
    return accumulate_round("R", normalize_segments(rows, "R", 52).segments,
                            EXPECTED, 52, "20", "5")


class TestWeightAccumulator(unittest.TestCase):
    def test_ca_totals(self):
        ca = next(row for row in report().flights if row.flight_id == "CA101")
        self.assertEqual((ca.weight, ca.overweight_fee), (Decimal("41"), Decimal("15")))

    def test_mu_totals(self):
        mu = next(row for row in report().flights if row.flight_id == "MU202")
        self.assertEqual((mu.weight, mu.overweight_fee), (Decimal("46"), Decimal("30")))

    def test_late_flight_totals(self):
        cz = next(row for row in report([*EARLY, LATE]).flights if row.flight_id == "CZ303")
        self.assertEqual((cz.weight, cz.overweight_fee), (Decimal("40"), Decimal("10")))

    def test_pending_flight_is_not_closed(self):
        cz = next(row for row in report().flights if row.flight_id == "CZ303")
        self.assertFalse(cz.closed)

    def test_order_is_stable(self):
        self.assertEqual(report().fingerprint, report(list(reversed(EARLY))).fingerprint)

    def test_duplicate_is_stable(self):
        self.assertEqual(report([*EARLY, EARLY[0]]).fingerprint, report().fingerprint)

    def test_round_statistics(self):
        self.assertEqual(round_statistics(report())["pending"], 1)

