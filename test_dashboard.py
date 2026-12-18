"""Non-destructive widget smoke tests (skipped on hosts without a display)."""
import tkinter as tk
import unittest
from unittest.mock import Mock, patch
from optimizer_dashboard import Win11OptimizerPro, NAV
from safety_plan import DASHBOARD_KEYS

class DashboardTests(unittest.TestCase):
    def setUp(self):
        logger = Mock()
        engine = Mock()
        engine.is_admin = True
        self.engine = engine
        try:
            self.app = Win11OptimizerPro(lambda: logger, lambda _: engine)
        except tk.TclError as exc:
            self.skipTest(f"No Tk display: {exc}")
        self.addCleanup(self.app.destroy)

    def test_all_navigation_pages(self):
        for name, _ in NAV:
            self.app.show_page(name)
            self.app.update_idletasks()
            self.assertEqual(self.app.page, name)
        self.engine.create_restore_point.assert_not_called()

    def test_safe_selection_excludes_advanced(self):
        self.assertTrue(self.app.safe.get())
        self.app.select_keys(DASHBOARD_KEYS, "All")
        self.assertNotIn("temp", self.app.chosen(DASHBOARD_KEYS))
        self.assertNotIn("telemetry", self.app.chosen(DASHBOARD_KEYS))

    def test_preview_is_read_only(self):
        self.app.preview(("dns",), readonly=True)
        self.app.update_idletasks()
        self.engine._flush_dns.assert_not_called()
        for child in self.app.winfo_children():
            if isinstance(child, tk.Toplevel):
                child.destroy()
