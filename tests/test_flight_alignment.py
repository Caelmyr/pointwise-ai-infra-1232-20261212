import unittest

from rowledger.flight_alignment import align_flights, closed_flights, pending_flights
from rowledger.segment_intake import normalize_segments

ROWS = [
    {"segment_id": "a1", "round_id": "R", "flight_id": "CA101",
     "weight": "23", "revision": 1, "config_version": 52},
    {"segment_id": "a2", "round_id": "R", "flight_id": "CA101",
     "weight": "18", "revision": 1, "config_version": 52},
]


class TestFlightAlignment(unittest.TestCase):
    def setUp(self):
        self.segments = normalize_segments(ROWS, "R", 52).segments

    def test_closed_flight(self):
        batches = align_flights(self.segments, {"CA101": ("a1", "a2")})
        self.assertTrue(batches[0].closed)

    def test_missing_key_keeps_flight_open(self):
        batches = align_flights(self.segments, {"CA101": ("a1", "a2", "a3")})
        self.assertEqual(batches[0].missing_keys, ("a3",))

    def test_closed_list(self):
        batches = align_flights(self.segments, {"CA101": ("a1", "a2")})
        self.assertEqual(closed_flights(batches), ("CA101",))

    def test_pending_list(self):
        batches = align_flights(self.segments, {"CA101": ("a1", "a2", "a3")})
        self.assertEqual(pending_flights(batches), ("CA101",))

    def test_alignment_payload(self):
        from rowledger.flight_alignment.service import alignment_payload
        value = alignment_payload(align_flights(self.segments, {"CA101": ("a1",)}))
        self.assertIn("CA101", value)

    def test_extra_segment_not_expected_does_not_close_missing(self):
        batches = align_flights(self.segments, {"CA101": ("a1", "a3")})
        self.assertFalse(batches[0].closed)

