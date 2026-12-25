import os
import unittest
from unittest.mock import MagicMock, patch

import walk_reminder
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


class AutoStartTests(unittest.TestCase):
    def setUp(self):
        self.registry = {}
        self.keys = {}
        winreg = MagicMock()
        winreg.HKEY_CURRENT_USER = "HKCU"
        winreg.REG_SZ = 1
        winreg.KEY_SET_VALUE = 2
        winreg.CreateKey.side_effect = self.create_key
        winreg.OpenKey.side_effect = self.open_key
        winreg.QueryValueEx.side_effect = self.query_value
        winreg.SetValueEx.side_effect = self.set_value
        winreg.DeleteValue.side_effect = self.delete_value
        patcher = patch.object(walk_reminder, "winreg", winreg)
        self.winreg = patcher.start()
        self.addCleanup(patcher.stop)

    def create_key(self, root, path):
        self.keys[path] = True
        return MagicMock()

    def open_key(self, root, path, reserved=0, access=0):
        if path not in self.keys:
            raise FileNotFoundError(path)
        return MagicMock()

    def query_value(self, key, name):
        if name not in self.registry:
            raise FileNotFoundError(name)
        return self.registry[name], self.winreg.REG_SZ

    def set_value(self, key, name, reserved, kind, value):
        self.registry[name] = value

    def delete_value(self, key, name):
        if name not in self.registry:
            raise FileNotFoundError(name)
        del self.registry[name]

    def test_no_startup_value_is_disabled(self):
        self.assertIsNone(walk_reminder.read_startup_command())

    def test_startup_state_refreshes_moved_program_path(self):
        self.keys[walk_reminder.RUN_KEY] = True
        self.registry[walk_reminder.STARTUP_VALUE_NAME] = '"C:\\旧位置\\提醒.exe"'
        with patch.object(walk_reminder, "startup_command",
                          return_value='"C:\\新位置\\提醒.exe"'):
            self.assertTrue(walk_reminder.auto_start_enabled())
        self.assertEqual(self.registry[walk_reminder.STARTUP_VALUE_NAME],
                         '"C:\\新位置\\提醒.exe"')

    def test_startup_read_failure_is_disabled_without_writing(self):
        self.winreg.OpenKey.side_effect = PermissionError("拒绝访问")
        self.assertFalse(walk_reminder.auto_start_enabled())
        self.winreg.SetValueEx.assert_not_called()

    def test_enable_writes_command_and_disable_removes_it(self):
        with patch.object(walk_reminder, "startup_command",
                          return_value='"C:\\我的工具\\pythonw.exe" "C:\\我的工具\\提醒.py"'):
            walk_reminder.set_auto_start(True)
        self.assertIn(walk_reminder.STARTUP_VALUE_NAME, self.registry)
        self.assertEqual(self.registry[walk_reminder.STARTUP_VALUE_NAME],
                         walk_reminder.read_startup_command())
        walk_reminder.set_auto_start(False)
        self.assertNotIn(walk_reminder.STARTUP_VALUE_NAME, self.registry)
        # 重复取消不应因注册表值不存在而报错。
        walk_reminder.set_auto_start(False)

    def test_disable_ignores_missing_run_key(self):
        walk_reminder.set_auto_start(False)
        self.assertIsNone(walk_reminder.read_startup_command())

    def test_packaged_command_uses_current_executable(self):
        with patch.object(walk_reminder.sys, "frozen", True, create=True), \
                patch.object(walk_reminder.sys, "executable", "C:\\工具\\起来走走.exe"):
            self.assertEqual(walk_reminder.startup_command(), '"C:\\工具\\起来走走.exe"')

    def test_source_command_uses_pythonw_and_absolute_script_path(self):
        with patch.object(walk_reminder.sys, "executable", "C:\\Python\\python.exe"), \
                patch.object(walk_reminder, "__file__", "walk_reminder.py"), \
                patch.object(walk_reminder.os.path, "isfile", return_value=True) as isfile:
            command = walk_reminder.startup_command()
        isfile.assert_called_once_with("C:\\Python\\pythonw.exe")
        self.assertEqual(command, '"C:\\Python\\pythonw.exe" "' +
                                  os.path.realpath(os.path.abspath("walk_reminder.py")) + '"')

    def test_failed_toggle_restores_checkbox_and_shows_error(self):
        app = MagicMock()
        app.auto_start_enabled.get.return_value = True
        with patch.object(walk_reminder, "set_auto_start",
                          side_effect=OSError("拒绝访问")), \
                patch.object(walk_reminder.messagebox, "showerror") as showerror:
            walk_reminder.WalkReminder._toggle_auto_start(app)
        app.auto_start_enabled.set.assert_called_once_with(False)
        showerror.assert_called_once()


if __name__ == "__main__":
    unittest.main()
