import unittest
from decimal import Decimal
from tempfile import TemporaryDirectory

from rowledger.billing_ledger import LedgerError
from rowledger.claims_gate import ClaimError
from rowledger.demo import EXPECTED, _for_round, EARLY, LATE
from rowledger.settlement_batch import plan_settlement
from rowledger.weight_accumulator import accumulate_round
from rowledger.workbench import Workbench
from rowledger.segment_intake import normalize_segments


def build(workbench, round_id="R", rows=EARLY, policy="flight_first"):
    workbench.configure(round_id, EXPECTED, 52, "20", "5", policy=policy)
    workbench.ingest(_for_round(rows, round_id))
    return workbench.prepare(round_id)


class TestFlightFirstPlanner(unittest.TestCase):
    def report(self, rows=EARLY):
        return accumulate_round(
            "ROUND-88", normalize_segments(rows, "ROUND-88", 52).segments,
            EXPECTED, 52, "20", "5",
        )

    def test_ready_flights_get_claims_while_pending_flight_waits(self):
        plan = plan_settlement(self.report(), "flight_first")
        self.assertEqual(plan.action, "flight")
        self.assertEqual(plan.kind, "flight")
        self.assertEqual(plan.pending, ("CZ303",))
        self.assertEqual(
            sorted(row.flight_id for row in plan.claims), ["CA101", "MU202"]
        )
        amounts = {row.flight_id: row.amount for row in plan.claims}
        self.assertEqual(amounts["CA101"], Decimal("15"))
        self.assertEqual(amounts["MU202"], Decimal("30"))

    def test_claims_bind_to_flight_fingerprints(self):
        report = self.report()
        plan = plan_settlement(report, "flight_first")
        digests = {row.flight_id: row.fingerprint for row in report.flights}
        for claim in plan.claims:
            self.assertEqual(claim.fingerprint, digests[claim.flight_id])
            self.assertEqual(claim.target, f"flight:{claim.flight_id}")

    def test_no_closed_flight_means_wait(self):
        plan = self._all_open_plan()
        self.assertEqual(plan.action, "wait")
        self.assertEqual(plan.claims, ())
        self.assertIsNone(plan.amount)

    def _all_open_plan(self):
        rows = [{**row, "segment_id": f"z-{i}"} for i, row in enumerate(EARLY)]
        report = accumulate_round(
            "ROUND-88", normalize_segments(rows, "ROUND-88", 52).segments,
            EXPECTED, 52, "20", "5",
        )
        return plan_settlement(report, "flight_first")

    def test_late_flight_only_adds_supplementary_claim(self):
        early = plan_settlement(self.report(), "flight_first")
        final = plan_settlement(self.report([*EARLY, *LATE]), "flight_first")
        self.assertEqual(final.pending, ())
        self.assertEqual(
            [row.flight_id for row in final.claims], ["CA101", "CZ303", "MU202"]
        )
        cz = next(row for row in final.claims if row.flight_id == "CZ303")
        self.assertEqual(cz.amount, Decimal("10"))
        early_ids = {row.flight_id for row in early.claims}
        self.assertTrue(early_ids.issubset(
            {row.flight_id for row in final.claims}
        ))

    def test_unknown_policy_rejected(self):
        with self.assertRaises(ValueError):
            plan_settlement(self.report(), "never")


class TestFlightFirstWorkbench(unittest.TestCase):
    def test_early_tickets_are_flight_scoped(self):
        with Workbench(":memory:") as workbench:
            prep = build(workbench)
            for ticket in prep["tickets"]:
                self.assertEqual(ticket["kind"], "flight")
                self.assertEqual(len(ticket["flights"]), 1)
                self.assertEqual(
                    ticket["target"], f"flight:{ticket['flights'][0]}"
                )
            self.assertIsNone(prep["ticket"])
            self.assertEqual(prep["plan"]["policy"], "flight_first")

    def test_no_ticket_for_unclosed_flight(self):
        with Workbench(":memory:") as workbench:
            prep = build(workbench)
            self.assertFalse(
                any(ticket["flights"] == ["CZ303"] for ticket in prep["tickets"])
            )

    def test_reprepare_is_idempotent_and_never_repays(self):
        with Workbench(":memory:") as workbench:
            prep = build(workbench)
            for ticket in prep["tickets"]:
                workbench.claim(ticket["ticket_id"], ticket["target"],
                                ticket["config_version"], ticket["fingerprint"])
            again = workbench.prepare("R")
            self.assertEqual(again["tickets"], [])
            self.assertEqual(workbench.counts("R")["receipts"], 2)

    def test_late_segment_adds_only_new_flight_ticket(self):
        with Workbench(":memory:") as workbench:
            first = build(workbench)
            early_ids = {ticket["ticket_id"] for ticket in first["tickets"]}
            for ticket in first["tickets"]:
                workbench.claim(ticket["ticket_id"], ticket["target"],
                                ticket["config_version"], ticket["fingerprint"])
            workbench.ingest(_for_round(LATE, "R"))
            second = workbench.prepare("R")
            self.assertEqual(
                [ticket["flights"] for ticket in second["tickets"]], [["CZ303"]]
            )
            all_ids = {ticket["ticket_id"]
                       for ticket in workbench.tickets("R")}
            self.assertTrue(early_ids.issubset(all_ids))
            cz = second["tickets"][0]
            receipt = workbench.claim(
                cz["ticket_id"], cz["target"],
                cz["config_version"], cz["fingerprint"],
            )
            self.assertEqual(receipt["receipt"]["amount"], "10")
            total = sum(
                Decimal(ticket["amount"])
                for ticket in workbench.tickets("R")
                if ticket["status"] == "settled"
            )
            self.assertEqual(total, Decimal("55"))

    def test_wait_state_is_persisted_with_missing_keys(self):
        with Workbench(":memory:") as workbench:
            build(workbench)
            state = workbench.state("R")
            self.assertEqual(state["policy"], "flight_first")
            self.assertEqual(state["pending_flights"], ["CZ303"])
            self.assertEqual(state["missing_segments"], {"CZ303": ["c2"]})
            self.assertEqual(state["config_version"], 52)

    def test_policy_is_frozen_per_round(self):
        with Workbench(":memory:") as workbench:
            workbench.configure("R", EXPECTED, policy="flight_first")
            with self.assertRaises(LedgerError):
                workbench.configure("R", EXPECTED, policy="whole_wait")

    def test_flight_ticket_cannot_claim_round_or_other_flight(self):
        with Workbench(":memory:") as workbench:
            prep = build(workbench)
            ca = next(t for t in prep["tickets"] if t["flights"] == ["CA101"])
            with self.assertRaises(ClaimError):
                workbench.claim(ca["ticket_id"], "round", 52, ca["fingerprint"])
            with self.assertRaises(ClaimError):
                workbench.claim(
                    ca["ticket_id"], "flight:MU202", 52, ca["fingerprint"]
                )

    def test_stale_fingerprint_and_config_are_rejected(self):
        with Workbench(":memory:") as workbench:
            prep = build(workbench)
            ca = next(t for t in prep["tickets"] if t["flights"] == ["CA101"])
            with self.assertRaises(ClaimError):
                workbench.claim(ca["ticket_id"], ca["target"], 52, "stale")
            with self.assertRaises(ClaimError):
                workbench.claim(ca["ticket_id"], ca["target"], 51,
                                ca["fingerprint"])

    def test_settled_and_pending_state_survives_reopen(self):
        with TemporaryDirectory() as directory:
            path = f"{directory}/bag.db"
            with Workbench(path) as workbench:
                prep = build(workbench)
                ca = next(t for t in prep["tickets"] if t["flights"] == ["CA101"])
                workbench.claim(ca["ticket_id"], ca["target"], 52,
                                ca["fingerprint"])
            with Workbench(path) as reopened:
                tickets = {ticket["flights"][0]: ticket
                           for ticket in reopened.tickets("R")}
                self.assertEqual(tickets["CA101"]["status"], "settled")
                self.assertEqual(tickets["MU202"]["status"], "pending")
                state = reopened.state("R")
                self.assertEqual(state["pending_flights"], ["CZ303"])
                # late flight after restart
                reopened.ingest(_for_round(LATE, "R"))
                late = reopened.prepare("R")
                self.assertEqual(
                    [t["flights"] for t in late["tickets"]], [["CZ303"]]
                )
                audit = reopened.audit("R")
                self.assertTrue(audit["valid"])

    def test_audit_detects_duplicate_flight_coverage(self):
        with Workbench(":memory:") as workbench:
            prep = build(workbench)
            ca = next(t for t in prep["tickets"] if t["flights"] == ["CA101"])
            # Forge a second ticket covering the same flight.
            workbench.store.issue_ticket(
                "R", "flight", "flight:CA101", ("CA101",), "15",
                "forged", 52, ca["fingerprint"],
            )
            audit = workbench.audit("R")
            self.assertFalse(audit["valid"])
            self.assertIn("duplicate-flight-coverage", audit["issues"])

    def test_whole_ticket_blocks_new_flight_coverage(self):
        with Workbench(":memory:") as workbench:
            workbench.configure(
                "R", {"A": ("a1",), "B": ("b1",)}, policy="flight_first"
            )
            # A whole ticket whose scope omits B must still block a flight
            # ticket for B, so the round can never double-pay.
            workbench.store.issue_ticket(
                "R", "whole", "round", ("A",), "1", "forged", 52, "fp"
            )
            workbench.ingest([
                {"segment_id": "a1", "round_id": "R", "flight_id": "A",
                 "weight": "23", "revision": 1, "config_version": 52},
                {"segment_id": "b1", "round_id": "R", "flight_id": "B",
                 "weight": "22", "revision": 1, "config_version": 52},
            ])
            with self.assertRaises(LedgerError):
                workbench.prepare("R")

    def test_audit_flags_superseded_flight_evidence(self):
        with Workbench(":memory:") as workbench:
            prep = build(workbench)
            ca = next(t for t in prep["tickets"] if t["flights"] == ["CA101"])
            # Revise a1 after the ticket was issued: stored digest no longer
            # matches the bound fingerprint.
            workbench.ingest([{
                "segment_id": "a1", "round_id": "R", "flight_id": "CA101",
                "weight": "29", "revision": 3, "config_version": 52,
            }])
            audit = workbench.audit("R")
            self.assertIn("ticket-fingerprint-mismatch", audit["issues"])
            # The already-issued ticket itself is untouched and still pending.
            stored = next(t for t in workbench.tickets("R")
                          if t["ticket_id"] == ca["ticket_id"])
            self.assertEqual(stored["status"], "pending")
            self.assertEqual(stored["amount"], "15")


class TestWholeWaitStillSupported(unittest.TestCase):
    def test_whole_wait_persists_and_then_pays_one_round_ticket(self):
        with Workbench(":memory:") as workbench:
            prep = build(workbench, "W", policy="whole_wait")
            self.assertIsNone(prep["ticket"])
            self.assertEqual(workbench.state("W")["action"], "wait")
            workbench.ingest(_for_round(LATE, "W"))
            final = workbench.prepare("W")
            ticket = final["ticket"]
            self.assertEqual(ticket["kind"], "whole")
            self.assertEqual(ticket["amount"], "55")
            receipt = workbench.claim(
                ticket["ticket_id"], "round", 52, ticket["fingerprint"]
            )
            self.assertEqual(receipt["receipt"]["target"], "round")
            self.assertTrue(workbench.audit("W")["valid"])


if __name__ == "__main__":
    unittest.main()
