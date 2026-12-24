"""Eye-camera input boundary; no real camera or MediaPipe dependency."""
import importlib.util
from pathlib import Path
import unittest

path = Path(__file__).resolve().parents[1] / 'scripts/eye_tracker_daemon.py'
spec = importlib.util.spec_from_file_location('eye_daemon', path)
daemon = importlib.util.module_from_spec(spec)
spec.loader.exec_module(daemon)


class TrackingFrames(unittest.TestCase):
    def test_first_closed_sample_counts_but_winking_does_not(self):
        eyes = daemon.EyeState()
        self.assertTrue(eyes.sample(0, True, .99, .44))
        self.assertFalse(eyes.sample(.033, True, .45, .45))
        self.assertTrue(eyes.sample(.066, True, .12, .12))

    def test_optional_debounce(self):
        eyes = daemon.EyeState(close_debounce=.10)
        self.assertTrue(eyes.sample(0, True, .45, .44))
        self.assertTrue(eyes.sample(.1, True, .45, .45))
        self.assertTrue(eyes.sample(.199, True, .45, .45))
        self.assertFalse(eyes.sample(.201, True, .45, .45))
        self.assertTrue(eyes.sample(.21, True, .44, .8))
        self.assertTrue(eyes.sample(.3, True, 1, 1))
        self.assertTrue(eyes.sample(.35, True, 0, 0))

    def test_no_face_is_closed_after_half_second_and_face_reopening_is_immediate(self):
        eyes = daemon.EyeState()
        self.assertTrue(eyes.sample(2, False))
        self.assertTrue(eyes.sample(2.499, False))
        self.assertFalse(eyes.sample(2.5, False))
        self.assertTrue(eyes.sample(2.51, True, .1, .1))


if __name__ == '__main__': unittest.main()
