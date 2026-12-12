import unittest

from rowledger.segment_intake import normalize_segments
from rowledger.settlement_batch import plan_settlement, settlement_scope
from rowledger.weight_accumulator import accumulate_round

ROWS = [
    {"segment_id": "a1", "round_id": "R", "flight_id": "A",
     "weight": "23", "revision": 1, "config_version": 52},
    {"segment_id": "a2", "round_id": "R", "flight_id": "A",
     "weight": "18", "revision": 1, "config_version": 52},
]


def report(rows=ROWS, expected=None):
    return accumulate_round("R", normalize_segments(rows, "R", 52).segments,
                            expected or {"A": ("a1", "a2")}, 52, "20", "5")


class TestSettlementBatch(unittest.TestCase):
    def test_closed_round_creates_whole_claim(self):
        plan = plan_settlement(report())
        self.assertEqual(plan.kind, "whole")
        self.assertEqual(plan.amount, 15)

    def test_missing_key_waits(self):
        plan = plan_settlement(report(expected={"A": ("a1", "a2", "a3")}))
        self.assertFalse(plan.creates_claim)
        self.assertEqual(plan.pending, ("A",))

    def test_scope_contains_flight(self):
        self.assertEqual(settlement_scope(plan_settlement(report()))["flights"], ["A"])

    def test_wait_has_no_amount(self):
        self.assertIsNone(plan_settlement(report(expected={"A": ("a1", "a2", "a3")})).amount)

    def test_whole_target_is_round(self):
        self.assertEqual(plan_settlement(report()).accepted_targets, ("round",))

    def test_wait_relation(self):
        plan = plan_settlement(report(expected={"A": ("a1", "a2", "a3")}))
        self.assertEqual(plan.relation, "awaiting-flights")

