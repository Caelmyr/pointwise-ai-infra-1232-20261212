import unittest

from rowledger.billing_ledger import BillingStore
from rowledger.claims_gate import ClaimError, claim_ticket, verify_ticket


class TestClaimsGate(unittest.TestCase):
    def setUp(self):
        self.store = BillingStore(":memory:")
        self.addCleanup(self.store.close)
        self.store.configure("R", 52, "20", "5", {"A": ("a1",)})
        self.ticket = self.store.issue_ticket("R", "whole", "round", ("A",), "15", "complete", 52, "fp")

    def test_exact_round_is_eligible(self):
        self.assertTrue(verify_ticket(self.ticket, "round", 52, "fp").allowed)

    def test_wrong_target_is_rejected(self):
        decision = verify_ticket(self.ticket, "A", 52, "fp")
        self.assertEqual(decision.reason, "flight-or-round-mismatch")

    def test_wrong_configuration_is_rejected(self):
        decision = verify_ticket(self.ticket, "round", 51, "fp")
        self.assertEqual(decision.reason, "configuration-mismatch")

    def test_stale_fingerprint_is_rejected(self):
        decision = verify_ticket(self.ticket, "round", 52, "old")
        self.assertEqual(decision.reason, "settlement-fingerprint-mismatch")

    def test_claim_creates_receipt(self):
        result = claim_ticket(self.store, self.ticket.ticket_id, "round", 52, "fp")
        self.assertEqual(result["receipt"]["amount"], "15")

    def test_second_claim_is_rejected(self):
        claim_ticket(self.store, self.ticket.ticket_id, "round", 52, "fp")
        with self.assertRaises(ClaimError):
            claim_ticket(self.store, self.ticket.ticket_id, "round", 52, "fp")

    def test_target_parts(self):
        from rowledger.claims_gate import target_parts
        self.assertEqual(target_parts("flight:A"), ("flight", "A"))

