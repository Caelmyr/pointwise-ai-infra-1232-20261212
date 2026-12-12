from decimal import Decimal
import unittest

from rowledger.segment_intake import SegmentError, normalize_segments


def segment(**changes):
    value = {"segment_id": "a1", "round_id": "R", "flight_id": "F1",
             "weight": "23", "revision": 1, "config_version": 52}
    value.update(changes)
    return value


class TestSegmentIntake(unittest.TestCase):
    def test_duplicate_is_counted_once(self):
        result = normalize_segments([segment(), segment()], "R", 52)
        self.assertEqual(result.segment_ids, ("a1",))
        self.assertEqual(result.duplicates, 1)

    def test_new_revision_replaces_old(self):
        result = normalize_segments([segment(), segment(revision=2, weight="24")], "R", 52)
        self.assertEqual(result.segments[0].weight, Decimal("24"))

    def test_conflicting_revision_is_rejected(self):
        with self.assertRaises(SegmentError):
            normalize_segments([segment(), segment(weight="24")], "R", 52)

    def test_mask_is_isolated(self):
        result = normalize_segments([segment(), segment(segment_id="pad", valid=False)], "R", 52)
        self.assertEqual(result.isolated[0].reason, "masked")

    def test_nonpositive_weight_is_rejected(self):
        with self.assertRaises(SegmentError):
            normalize_segments([segment(weight="0")], "R", 52)

    def test_wrong_round_is_rejected(self):
        with self.assertRaises(SegmentError):
            normalize_segments([segment(round_id="X")], "R", 52)

    def test_flight_is_uppercase(self):
        result = normalize_segments([segment(flight_id="ca101")], "R", 52)
        self.assertEqual(result.segments[0].flight_id, "CA101")

