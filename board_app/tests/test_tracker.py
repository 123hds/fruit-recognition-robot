import unittest

from guobao_eyes.detector import Detection
from guobao_eyes.tracker import FruitTracker


def det(x=100.0, conf=0.9):
    return Detection("orange", "橙子", conf, (x, 100.0, 100.0, 100.0))


class TrackerTest(unittest.TestCase):
    def test_confirm_and_dedup(self):
        tr = FruitTracker(confirm_hits=2, dedup_window_s=4.0)
        self.assertFalse(tr.update([det()], 0.0)[0][1])
        self.assertTrue(tr.update([det(102.0)], 0.1)[0][1])
        self.assertFalse(tr.update([det(104.0)], 0.2)[0][1])

    def test_reappear_after_dedup(self):
        tr = FruitTracker(confirm_hits=1, dedup_window_s=3.0)
        self.assertTrue(tr.update([det()], 0.0)[0][1])
        self.assertFalse(tr.update([det()], 1.0)[0][1])
        self.assertTrue(tr.update([det()], 3.1)[0][1])

    def test_announce_once_while_track_stays_visible(self):
        tr = FruitTracker(confirm_hits=1, announce_once_per_track=True)
        self.assertTrue(tr.update([det()], 0.0)[0][1])
        self.assertFalse(tr.update([det()], 5.0)[0][1])


if __name__ == "__main__":
    unittest.main()

