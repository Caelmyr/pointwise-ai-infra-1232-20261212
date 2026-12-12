from tempfile import TemporaryDirectory
import unittest

from rowledger.demo import EARLY, failure_probes, sample
from rowledger.http_api import ROUTES
from rowledger.workbench import Workbench


class TestWorkbench(unittest.TestCase):
    def test_flight_first_demo_settles_ready_flights(self):
        with Workbench(":memory:") as workbench:
            result = sample(workbench, "flight_first")
            early = result["early_prepare"]
            self.assertEqual(early["plan"]["action"], "flight")
            self.assertEqual(
                sorted(ticket["flights"][0] for ticket in early["tickets"]),
                ["CA101", "MU202"],
            )
            self.assertEqual(
                [ticket["amount"] for ticket in early["tickets"]],
                ["15", "30"],
            )
            self.assertEqual(result["final_report"]["overweight_fee"], "55")
            self.assertEqual(result["receipt_total"], "55")
            self.assertEqual(
                result["late_prepare"]["tickets"][0]["flights"], ["CZ303"]
            )
            self.assertTrue(result["audit"]["valid"])

    def test_whole_wait_demo_waits_then_settles(self):
        with Workbench(":memory:") as workbench:
            result = sample(workbench, "whole_wait", "ROUND-88")
            self.assertEqual(result["waiting"]["plan"]["action"], "wait")
            self.assertIsNone(result["waiting"]["ticket"])
            self.assertEqual(result["built"]["plan"]["action"], "whole")
            self.assertEqual(result["final_report"]["overweight_fee"], "55")
            self.assertTrue(result["audit"]["valid"])

    def test_failure_probes_reject_every_bad_claim(self):
        with Workbench(":memory:") as workbench:
            result = failure_probes(workbench, "PROBE-ROUND-1")
            self.assertEqual(len(result["probes"]), 5)
            self.assertTrue(all("SUCCESS" not in row["reason"]
                                for row in result["probes"]))
            # Only the one legitimate CA101 receipt exists.
            self.assertEqual(result["counts"]["receipts"], 1)

    def test_state_survives_reopen(self):
        with TemporaryDirectory() as directory:
            path = f"{directory}/bag.db"
            with Workbench(path) as workbench:
                workbench.configure("R", {"A": ("a1", "a2")})
                workbench.ingest([{**EARLY[0], "round_id": "R", "flight_id": "A"},
                                  {**EARLY[3], "round_id": "R", "flight_id": "A"}])
                ticket = workbench.prepare("R")["ticket"]
                workbench.claim(ticket["ticket_id"], ticket["target"], 52, ticket["fingerprint"])
            with Workbench(path) as reopened:
                self.assertEqual(reopened.counts("R")["receipts"], 1)

    def test_early_round_is_not_closed(self):
        with Workbench(":memory:") as workbench:
            workbench.configure("R", {"CA101": ("a1", "a2"), "CZ303": ("c1", "c2")})
            workbench.ingest([
                {"segment_id": "a1", "round_id": "R", "flight_id": "CA101",
                 "weight": "23", "revision": 1, "config_version": 52},
                {"segment_id": "a2", "round_id": "R", "flight_id": "CA101",
                 "weight": "18", "revision": 1, "config_version": 52},
                {"segment_id": "c1", "round_id": "R", "flight_id": "CZ303",
                 "weight": "22", "revision": 1, "config_version": 52},
            ])
            self.assertFalse(workbench.report("R").all_closed)

    def test_exact_fee_calculation(self):
        with Workbench(":memory:") as workbench:
            workbench.configure("R", {"A": ("a1", "a2")})
            workbench.ingest([
                {"segment_id": "a1", "round_id": "R", "flight_id": "A",
                 "weight": "23", "revision": 1, "config_version": 52},
                {"segment_id": "a2", "round_id": "R", "flight_id": "A",
                 "weight": "18", "revision": 1, "config_version": 52},
            ])
            self.assertEqual(workbench.report("R").overweight_fee, 15)

    def test_http_route_table(self):
        paths = {path for _, path in ROUTES}
        self.assertIn("/healthz", paths)
        self.assertIn("/v1/claim", paths)
        self.assertGreaterEqual(len(paths), 5)

    def test_pending_prepare_has_no_ticket(self):
        with Workbench(":memory:") as workbench:
            workbench.configure("R", {"A": ("a1", "a2")})
            workbench.ingest([{"segment_id": "a1", "round_id": "R", "flight_id": "A",
                               "weight": "23", "revision": 1, "config_version": 52}])
            self.assertIsNone(workbench.prepare("R")["ticket"])

