import unittest

from rowledger.billing_ledger import BillingStore
from rowledger.round_reconcile import audit, checkpoint
from rowledger.segment_intake import normalize_segments
from rowledger.settlement_batch import plan_settlement
from rowledger.weight_accumulator import accumulate_round

ROWS = [
    {"segment_id": "a1", "round_id": "R", "flight_id": "A",
     "weight": "23", "revision": 1, "config_version": 52},
    {"segment_id": "a2", "round_id": "R", "flight_id": "A",
     "weight": "18", "revision": 1, "config_version": 52},
]


class TestRoundReconcile(unittest.TestCase):
    def setUp(self):
        self.store = BillingStore(":memory:")
        self.addCleanup(self.store.close)
        self.store.configure("R", 52, "20", "5", {"A": ("a1", "a2")})
        self.report = accumulate_round("R", normalize_segments(ROWS, "R", 52).segments,
                                       {"A": ("a1", "a2")}, 52, "20", "5")

    def test_empty_round_is_valid(self):
        result = audit(self.store, "R", self.report, plan_settlement(self.report))
        self.assertTrue(result.valid)

    def test_checkpoint_contains_segments(self):
        value = checkpoint(self.store, "R", self.report, plan_settlement(self.report))
        self.assertEqual(value["segments"], [])

    def test_pending_ticket_is_valid(self):
        self.store.issue_ticket("R", "whole", "round", ("A",), "15", "complete", 52, self.report.fingerprint)
        result = audit(self.store, "R", self.report, plan_settlement(self.report))
        self.assertTrue(result.valid)

    def test_missing_receipt_is_detected(self):
        ticket = self.store.issue_ticket("R", "whole", "round", ("A",), "15", "complete", 52, self.report.fingerprint)
        self.store.connection.execute("UPDATE tickets SET status='settled' WHERE ticket_id=?", (ticket.ticket_id,))
        result = audit(self.store, "R", self.report, plan_settlement(self.report))
        self.assertFalse(result.valid)

    def test_receipt_round_is_reported(self):
        result = audit(self.store, "R", self.report, plan_settlement(self.report))
        self.assertEqual(result.round_id, "R")

    def test_summary_empty_lists(self):
        value = checkpoint(self.store, "R", self.report, plan_settlement(self.report))
        self.assertEqual(value["ledger"]["tickets"], [])

