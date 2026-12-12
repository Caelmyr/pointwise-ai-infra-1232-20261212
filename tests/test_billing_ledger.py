import unittest

from rowledger.billing_ledger import BillingStore, LedgerError


class TestBillingLedger(unittest.TestCase):
    def setUp(self):
        self.store = BillingStore(":memory:")
        self.addCleanup(self.store.close)
        self.store.configure("R", 52, "20", "5", {"A": ("a1",)})

    def test_configuration_is_frozen(self):
        with self.assertRaises(LedgerError):
            self.store.configure("R", 51, "20", "5", {"A": ("a1",)})

    def test_ticket_is_idempotent(self):
        first = self.store.issue_ticket("R", "whole", "round", ("A",), "15", "complete", 52, "fp")
        second = self.store.issue_ticket("R", "whole", "round", ("A",), "15", "complete", 52, "fp")
        self.assertEqual(first, second)

    def test_ticket_settles_once(self):
        ticket = self.store.issue_ticket("R", "whole", "round", ("A",), "15", "complete", 52, "fp")
        self.store.settle(ticket.ticket_id, "round", 52, "fp")
        with self.assertRaises(LedgerError):
            self.store.settle(ticket.ticket_id, "round", 52, "fp")

    def test_wrong_target_is_rejected(self):
        ticket = self.store.issue_ticket("R", "whole", "round", ("A",), "15", "complete", 52, "fp")
        with self.assertRaises(LedgerError):
            self.store.settle(ticket.ticket_id, "A", 52, "fp")

    def test_wrong_fingerprint_is_rejected(self):
        ticket = self.store.issue_ticket("R", "whole", "round", ("A",), "15", "complete", 52, "fp")
        with self.assertRaises(LedgerError):
            self.store.settle(ticket.ticket_id, "round", 52, "other")

    def test_receipts_are_durable(self):
        ticket = self.store.issue_ticket("R", "whole", "round", ("A",), "15", "complete", 52, "fp")
        self.store.settle(ticket.ticket_id, "round", 52, "fp")
        self.assertEqual(len(self.store.receipts("R")), 1)

    def test_segment_revision_is_monotonic(self):
        row = {"segment_id": "a1", "round_id": "R", "flight_id": "A",
               "weight": "20", "revision": 2, "config_version": 52}
        self.store.put_segments([row])
        with self.assertRaises(LedgerError):
            self.store.put_segments([{**row, "revision": 1}])

