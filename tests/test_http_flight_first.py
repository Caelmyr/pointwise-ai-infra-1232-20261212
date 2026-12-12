import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

from rowledger.http_api import ROUTES, handler_for
from rowledger.workbench import Workbench


EXPECTED = {
    "CA101": ["a1", "a2"],
    "MU202": ["m1", "m2"],
    "CZ303": ["c1", "c2"],
}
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


class HttpFlightFirstTest(unittest.TestCase):
    def setUp(self):
        self.workbench = Workbench(":memory:")
        self.server = ThreadingHTTPServer(
            ("127.0.0.1", 0), handler_for(self.workbench)
        )
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever,
                                       daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.workbench.close()

    def call(self, method, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", data=data, method=method,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read())

    def test_flight_first_round_trip_over_http(self):
        status, _ = self.call("POST", "/v1/rounds", {
            "round_id": "R", "config_version": 52, "allowance": "20",
            "fee_rate": "5", "expected_keys": EXPECTED,
            "policy": "flight_first",
        })
        self.assertEqual(status, 200)
        self.call("POST", "/v1/segments", {"segments": EARLY})
        _, prepare = self.call("POST", "/v1/prepare", {"round_id": "R"})
        self.assertEqual(
            sorted(t["flights"][0] for t in prepare["tickets"]),
            ["CA101", "MU202"],
        )
        _, state = self.call("GET", "/v1/state?round_id=R")
        self.assertEqual(state["pending_flights"], ["CZ303"])
        ca = next(t for t in prepare["tickets"] if t["flights"] == ["CA101"])
        status, error = self.call("POST", "/v1/claim", {
            "ticket_id": ca["ticket_id"], "target": "round",
            "config_version": 52, "fingerprint": ca["fingerprint"],
        })
        self.assertEqual(status, 400)
        self.assertEqual(error["error"], "flight-or-round-mismatch")
        status, receipt = self.call("POST", "/v1/claim", {
            "ticket_id": ca["ticket_id"], "target": ca["target"],
            "config_version": 52, "fingerprint": ca["fingerprint"],
        })
        self.assertEqual(status, 200)
        self.assertEqual(receipt["receipt"]["amount"], "15")
        self.call("POST", "/v1/segments", {"segments": [LATE]})
        _, late = self.call("POST", "/v1/prepare", {"round_id": "R"})
        self.assertEqual(
            [t["flights"] for t in late["tickets"]], [["CZ303"]]
        )
        _, audit = self.call("GET", "/v1/audit?round_id=R")
        self.assertTrue(audit["valid"])

    def test_state_route_is_registered(self):
        paths = {path for _, path in ROUTES}
        self.assertIn("/v1/state", paths)


if __name__ == "__main__":
    unittest.main()
