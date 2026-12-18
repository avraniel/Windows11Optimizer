import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from win11_optimizer_pro import OptimizationEngine


class OptimizerTests(unittest.TestCase):
    def setUp(self):
        self.engine = OptimizationEngine.__new__(OptimizationEngine)
        self.engine.logger = Mock()
        self.engine.is_admin = True
        self.run_cmd = self.engine.run_elevated_command = Mock(return_value=(False, None))
        self.engine._windows_directory = Mock(return_value=Path("C:/Windows"))

    def test_skip_cache_when_stop_fails(self):
        with patch.object(self.engine, "clean_directory") as clean:
            self.assertFalse(self.engine._clean_update_cache())
            clean.assert_not_called()
        self.run_cmd.assert_called_once_with(["net", "stop", "wuauserv"])

    def test_restart_after_exception(self):
        self.run_cmd.return_value = True, None
        with patch.object(self.engine, "clean_directory", side_effect=OSError):
            with self.assertRaises(OSError):
                self.engine._clean_update_cache()
        self.run_cmd.assert_called_with(["net", "start", "wuauserv"])

    def test_restart_failure(self):
        self.run_cmd.side_effect = [(True, None), (False, None)]
        with patch.object(self.engine, "clean_directory", return_value=(2, 0)):
            self.assertFalse(self.engine._clean_update_cache())

    def test_service_disabled_already_stopped(self):
        self.run_cmd.side_effect = [(True, None), (False, Mock(returncode=1062))]
        self.assertTrue(self.engine._disable_sysmain())
        self.assertEqual(self.run_cmd.call_args_list[0].args[0],
                         ["sc.exe", "config", "SysMain", "start=", "disabled"])

    def test_partial_run(self):
        self.engine.create_restore_point = Mock(return_value=True)
        self.engine._clean_temp = Mock(return_value=True)
        self.engine._flush_dns = Mock(return_value=False)
        self.engine._clean_update_cache = Mock()
        self.assertFalse(self.engine.run_full_optimization(confirmed=True, safe_mode=False))
        self.engine._clean_update_cache.assert_not_called()
        self.assertIn("Flush DNS cache", self.engine.logger.info.call_args.args[0])

    def test_non_admin(self):
        self.engine.is_admin = False
        with patch.object(self.engine, "clean_directory") as clean:
            self.assertFalse(self.engine.run_full_optimization())
            clean.assert_not_called()
        self.run_cmd.assert_not_called()

    def test_duplicate_and_reuse_power_plan(self):
        self.run_cmd.side_effect = [(True, Mock(stdout="")), (True, None), (True, None)]
        self.assertTrue(self.engine.set_high_performance_power())
        destination = self.run_cmd.call_args_list[1].args[0][-1]
        self.run_cmd.assert_called_with(["powercfg", "/setactive", destination])
        self.run_cmd.reset_mock()
        self.run_cmd.side_effect = [(True, Mock(stdout=destination.upper())), (True, None)]
        self.assertTrue(self.engine.set_high_performance_power())
        self.run_cmd.assert_called_with(["powercfg", "/setactive", destination])

    def test_locked_folder_is_not_counted(self):
        with TemporaryDirectory() as folder:
            (Path(folder) / "locked").mkdir()
            (Path(folder) / "file").touch()
            with patch("shutil.rmtree", side_effect=PermissionError):
                self.assertEqual(self.engine.clean_directory(folder), (1, 1))
            self.assertEqual(self.engine.clean_directory(folder), (1, 0))

