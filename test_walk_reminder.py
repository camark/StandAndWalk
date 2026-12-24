import unittest
from unittest.mock import patch

from walk_reminder import ReminderClock


class ReminderClockTests(unittest.TestCase):
    def setUp(self):
        patcher = patch("walk_reminder.time.monotonic", return_value=100.0)
        self.monotonic = patcher.start()
        self.addCleanup(patcher.stop)
        self.clock = ReminderClock(45 * 60)

    def advance(self, seconds):
        self.monotonic.return_value += seconds

    def test_defaults_to_45_minutes(self):
        self.assertEqual(self.clock.remaining_seconds, 2700)
        self.assertTrue(self.clock.running)

    def test_counts_down_elapsed_seconds(self):
        self.advance(59.9)
        self.assertFalse(self.clock.tick())
        self.assertEqual(self.clock.remaining_seconds, 2641)
        self.advance(0.1)
        self.assertFalse(self.clock.tick())
        self.assertEqual(self.clock.remaining_seconds, 2640)

    def test_reminds_once_at_zero(self):
        self.advance(2700)
        self.assertTrue(self.clock.tick())
        self.assertFalse(self.clock.running)
        self.advance(60)
        self.assertFalse(self.clock.tick())

    def test_pause_preserves_remaining_time(self):
        self.advance(30)
        self.clock.toggle()
        remaining = self.clock.remaining_seconds
        self.assertFalse(self.clock.running)
        self.advance(600)
        self.assertFalse(self.clock.tick())
        self.assertEqual(self.clock.remaining_seconds, remaining)
        self.clock.toggle()
        self.advance(1)
        self.clock.tick()
        self.assertEqual(self.clock.remaining_seconds, remaining - 1)

    def test_reset_restores_selected_interval(self):
        self.advance(60)
        self.clock.tick()
        self.clock.reset(30 * 60)
        self.assertEqual(self.clock.remaining_seconds, 1800)
        self.assertTrue(self.clock.running)
        self.advance(100)
        self.clock.tick()
        self.clock.reset()
        self.assertEqual(self.clock.remaining_seconds, 1800)

    def test_long_sleep_does_not_skip_reminder(self):
        self.advance(7200)
        self.assertTrue(self.clock.tick())
        self.assertEqual(self.clock.remaining_seconds, 0)

    def test_parse_args_rejects_arbitrary_intervals(self):
        from walk_reminder import parse_args
        with patch("sys.argv", ["walk_reminder.py", "--minutes", "1"]):
            with self.assertRaises(SystemExit):
                parse_args()


if __name__ == "__main__":
    unittest.main()
