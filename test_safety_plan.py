import unittest
from unittest.mock import Mock, patch
from pathlib import Path
from tempfile import TemporaryDirectory
from safety_plan import make_plan, execute_plan, RECOMMENDED, FULL_KEYS
from win11_optimizer_pro import OptimizationEngine

class SafetyTests(unittest.TestCase):
    def setUp(self):
        self.engine = Mock(spec=OptimizationEngine)
        self.engine.is_admin = True

    def test_preview_has_no_side_effect_and_names_risks(self):
        plan = make_plan(("temp", "dns"))
        self.assertIn("Preview only", plan.preview())
        self.assertIn("Irreversible", plan.preview())
        self.assertIn("Blocked by Safe Mode", plan.preview())
        self.assertFalse(self.engine.mock_calls)

    def test_confirmation_required_even_for_dns(self):
        self.assertFalse(execute_plan(self.engine, make_plan(RECOMMENDED)).ok)
        self.assertFalse(self.engine.mock_calls)

    def test_admin_required(self):
        self.engine.is_admin = False
        self.assertFalse(execute_plan(self.engine, make_plan(RECOMMENDED), confirmed=True).ok)
        self.assertFalse(self.engine.mock_calls)

    def test_safe_mode_blocks_entire_mixed_plan(self):
        self.assertFalse(execute_plan(self.engine, make_plan(("dns", "temp")), confirmed=True).ok)
        self.assertFalse(self.engine.mock_calls)

    def test_restore_failure_blocks_all_changes(self):
        self.engine.create_restore_point.return_value = False
        result = execute_plan(self.engine, make_plan(FULL_KEYS, False), confirmed=True)
        self.assertFalse(result.ok)
        self.engine._clean_temp.assert_not_called()
        self.engine._flush_dns.assert_not_called()

    def test_restore_before_reversible_action(self):
        self.engine.create_restore_point.return_value = True
        self.engine.disable_transparency.return_value = True
        result = execute_plan(self.engine, make_plan(("transparency",)), confirmed=True)
        self.assertTrue(result.ok)
        self.assertEqual([x[0] for x in self.engine.mock_calls], ["create_restore_point", "disable_transparency"])

    def test_dns_does_not_create_restore_point(self):
        self.engine._flush_dns.return_value = True
        self.assertTrue(execute_plan(self.engine, make_plan(RECOMMENDED), confirmed=True).ok)
        self.engine.create_restore_point.assert_not_called()

    def test_deduplicate_and_reject_unknown_key(self):
        self.assertEqual(len(make_plan(("dns", "dns")).actions), 1)
        with self.assertRaises(KeyError):
            make_plan(("arbitrary_command",))

    def test_partial_reports_completed_and_stops(self):
        self.engine.create_restore_point.return_value = True
        self.engine._flush_dns.return_value = True
        self.engine._clean_temp.return_value = False
        result = execute_plan(self.engine, make_plan(("dns", "temp", "power"), False), confirmed=True)
        self.assertEqual(result.completed, ("Flush DNS cache",))
        self.assertFalse(result.ok)
        self.engine.apply_power_plan.assert_not_called()

    def test_specific_app_only(self):
        self.engine.create_restore_point.return_value = True
        self.engine.remove_app.return_value = True
        result = execute_plan(self.engine, make_plan(("app:Microsoft.WindowsMaps",), False), confirmed=True)
        self.assertTrue(result.ok)
        self.engine.remove_app.assert_called_once_with("Microsoft.WindowsMaps")

    def test_disallowed_app_never_invokes_command(self):
        engine = OptimizationEngine.__new__(OptimizationEngine)
        engine.is_admin = True
        engine.run_elevated_command = Mock()
        self.assertFalse(engine.remove_app("*"))
        engine.run_elevated_command.assert_not_called()

    def test_symlink_root_is_rejected(self):
        with TemporaryDirectory() as root:
            target = Path(root) / "target"
            target.mkdir()
            link = Path(root) / "link"
            try:
                link.symlink_to(target, target_is_directory=True)
            except OSError:
                self.skipTest("Symlink creation unavailable")
            self.assertFalse(OptimizationEngine._validated_cleanup_root(link))

    def test_legacy_full_run_requires_confirmation(self):
        engine = OptimizationEngine.__new__(OptimizationEngine)
        engine.is_admin = True
        engine.logger = Mock()
        engine.run_elevated_command = Mock()
        self.assertFalse(engine.run_full_optimization())
        engine.run_elevated_command.assert_not_called()

    def test_restore_verification_command(self):
        engine = OptimizationEngine.__new__(OptimizationEngine)
        engine.logger = Mock()
        engine.run_elevated_command = Mock(return_value=(False, None))
        self.assertFalse(engine.create_restore_point())
        command = engine.run_elevated_command.call_args.args[0]
        self.assertIn("Get-ComputerRestorePoint", command[-1])
        self.assertIn("Checkpoint-Computer", command[-1])

    def test_power_capture_failure_does_not_change_plan(self):
        engine = OptimizationEngine.__new__(OptimizationEngine)
        engine.logger = Mock()
        engine.active_power_plan = Mock(return_value=None)
        engine.set_high_performance_power = Mock()
        self.assertFalse(engine.apply_power_plan())
        engine.set_high_performance_power.assert_not_called()

    def test_registry_snapshot_failure_prevents_write(self):
        import sys
        engine = OptimizationEngine.__new__(OptimizationEngine)
        engine.is_admin = True
        engine.logger = Mock()
        engine.undo_stack = []
        reg = Mock()
        reg.OpenKey.side_effect = PermissionError("cannot read original")
        with patch.dict(sys.modules, {"winreg": reg}):
            self.assertFalse(engine._set_user_value("key", "value", 1, 4, "test"))
        reg.CreateKeyEx.assert_not_called()
        self.assertEqual(engine.undo_stack, [])

    def test_undo_refuses_external_value_change(self):
        import sys
        engine = OptimizationEngine.__new__(OptimizationEngine)
        engine.is_admin = True
        engine.logger = Mock()
        engine.undo_stack = [{"action": "value", "subkey": "key", "name": "value",
                              "old": (0, 4), "applied": (1, 4), "description": "test"}]
        from unittest.mock import MagicMock
        reg = MagicMock()
        reg.QueryValueEx.return_value = (2, 4)
        with patch.dict(sys.modules, {"winreg": reg}):
            self.assertFalse(engine.undo_last())
        reg.SetValueEx.assert_not_called()
        self.assertEqual(len(engine.undo_stack), 1)

    def test_undo_restores_exact_registry_value(self):
        import sys
        from unittest.mock import MagicMock
        engine = OptimizationEngine.__new__(OptimizationEngine)
        engine.is_admin = True
        engine.logger = Mock()
        engine.undo_stack = [{"action": "value", "subkey": "key", "name": "value",
                              "old": (0, 4), "applied": (1, 4), "description": "test"}]
        reg = MagicMock()
        reg.QueryValueEx.return_value = (1, 4)
        with patch.dict(sys.modules, {"winreg": reg}):
            self.assertTrue(engine.undo_last())
        self.assertEqual(reg.SetValueEx.call_args.args[1:], ("value", 0, 4, 0))
        self.assertEqual(engine.undo_stack, [])
