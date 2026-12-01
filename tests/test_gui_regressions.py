import threading
import unittest
from unittest.mock import MagicMock, patch
from urllib.request import urlopen

from tzero.tzero_v3 import AutoReadmeGUI, WideSplineChartCard


class GuiRegressionTests(unittest.TestCase):
    def test_dashboard_serves_requests_and_reuses_server(self):
        app = object.__new__(AutoReadmeGUI)
        app.root = MagicMock()
        app.show_toast = MagicMock()
        app.log = MagicMock()
        with patch('tzero.tzero_v3.play_sfx'), patch('tzero.tzero_v3.webbrowser.open', return_value=True) as browser, patch('tzero.tzero_dashboard.DASHBOARD_PORT', 0):
            try:
                app.open_web_console()
                server = app._web_server
                self.assertEqual(server.server_address[0], '127.0.0.1')
                with urlopen(browser.call_args.args[0], timeout=3) as response:
                    self.assertEqual(response.status, 200)
                    self.assertIn(b'T-Zero', response.read())
                app.open_web_console()
                self.assertIs(app._web_server, server)
                self.assertEqual(browser.call_count, 2)
            finally:
                if getattr(app, '_web_server', None):
                    app._web_server.shutdown()
                    app._web_server.server_close()

    def test_dashboard_reports_bind_failure_without_opening_browser(self):
        app = object.__new__(AutoReadmeGUI)
        app.root = MagicMock()
        app.show_toast = MagicMock()
        app.log = MagicMock()
        with patch('tzero.tzero_v3.play_sfx'), patch('tzero.tzero_v3.webbrowser.open') as browser, patch('tzero.tzero_dashboard.start_dashboard_server', side_effect=OSError('port in use')):
            app.open_web_console()
            browser.assert_not_called()
            self.assertIn('port in use', app.show_toast.call_args.args[0])

    def test_chart_does_not_add_legends_during_animation(self):
        import tkinter as tk
        try:
            root = tk.Tk()
            root.withdraw()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        try:
            chart = WideSplineChartCard(root)
            before = len(chart.inner.winfo_children())
            for _ in range(20):
                chart._animate()
            self.assertEqual(len(chart.inner.winfo_children()), before)
            self.assertEqual(before, 3)
        finally:
            root.destroy()

    def test_security_audit_runs_off_ui_thread(self):
        app = object.__new__(AutoReadmeGUI)
        app.dir_entry = MagicMock()
        app.dir_entry.get.return_value = '.'
        app.show_toast = MagicMock()
        started = threading.Event()
        release = threading.Event()
        finished = threading.Event()

        def collect(target):
            started.set()
            release.wait(3)
            return ([], 0, 0, 0, 0, 0, 0)

        app._collect_security_audit = collect
        app.safe_after = lambda *args: finished.set()
        with patch('tzero.tzero_v3.play_sfx'):
            app.open_security_audit_dialog()
            self.assertTrue(started.wait(2))
            self.assertFalse(finished.is_set())
            release.set()
            self.assertTrue(finished.wait(2))

    def test_loading_credentials_does_not_schedule_automatic_scan(self):
        app = object.__new__(AutoReadmeGUI)
        app.dir_entry = MagicMock()
        app.dir_entry.get.return_value = '.'
        app.on_provider_select = MagicMock()
        app.safe_after = MagicMock()
        app.load_saved_credentials()
        app.safe_after.assert_not_called()
