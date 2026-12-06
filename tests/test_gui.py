"""
Test GUI Instantiation and Tab Switching
Safely skipped if running in a headless CI container without DISPLAY.
"""
import unittest
import os

class TestGUIInstantiation(unittest.TestCase):
    def test_gui_initialization_and_tabs(self):
        try:
            import tkinter as tk
            root = tk.Tk()
            root.withdraw()
        except Exception as e:
            raise unittest.SkipTest(f"Tkinter display not available: {e}")
        
        try:
            from tzero.tzero_v3 import AutoReadmeGUI
            from unittest.mock import patch
            with patch("tzero.tzero_growth.get_live_community_stats") as live_stats, \
                 patch("threading.Thread") as worker:
                app = AutoReadmeGUI(root)
                root.update()
                worker.assert_not_called()
                live_stats.assert_not_called()
            self.assertIsNotNone(app)
            self.assertIsNotNone(app.console_text)
            self.assertIn("Choose a workspace folder", app.tree_empty_lbl.cget("text"))
            self.assertEqual(app.header_search_entry.get(), "Search files...")
            self.assertTrue(root.bind("<Control-k>"))

            # Passive hints and notices stay inside the main Tk window.
            with patch("tkinter.Toplevel", side_effect=AssertionError("unexpected popup")):
                app.tab_buttons[1].event_generate("<Enter>")
                app._show_warning("Scan", "Choose a directory")
                app.show_toast("Working…")
                root.update()
                self.assertEqual(app.status_bar_lbl.cget("text"), "Working…")

            # Large file lists render in batches, allowing other UI events to run.
            files = [f"src/file_{index}.py" for index in range(450)]
            app.scanned_files = files
            app.rebuild_selector_tree()
            self.assertFalse(app.tree.exists(files[-1]))
            def finish_render():
                if app.tree.exists(files[-1]):
                    root.quit()
                else:
                    root.after(5, finish_render)
            timeout = root.after(2000, root.quit)
            root.after(5, finish_render)
            root.mainloop()
            root.after_cancel(timeout)
            self.assertTrue(app.tree.exists(files[-1]))

            app.scanned_files = ["src/app.py", "README.md"]
            app.file_sizes = {"src/app.py": 128, "README.md": 64}
            app.file_snippets = {"src/app.py": "def app(): pass", "README.md": "# App"}
            app.file_checked = {"src/app.py": True, "README.md": False}
            app.has_scanned = True
            app.header_search_entry.delete(0, "end")
            app.header_search_entry.insert(0, "app.py")
            app._submit_header_search()

            self.assertEqual(app.active_tab_index, 1)
            self.assertTrue(app.tree.exists("src/app.py"))
            self.assertFalse(app.tree.exists("README.md"))

            original_target = app.dir_entry.get()
            app._rebuild_layout_for_theme("Glass Dark")
            self.assertEqual(app.dir_entry.get(), original_target)
            self.assertEqual(app.search_entry.get(), "app.py")
            self.assertTrue(app.tree.exists("src/app.py"))
            self.assertFalse(app.tree.exists("README.md"))
            self.assertIn("1 / 2 selected", app.selector_stats_lbl.cget("text"))
            
            # Verify cycling through all tabs
            for i in range(len(app.tab_frames)):
                app.switch_tab(i)
                root.update()
                
            self.assertEqual(len(app.tab_frames), 7)
            self.assertEqual(app.web_console_btn.text, "🌐 WEB CONSOLE")
            self.assertEqual(app.sponsor_header_btn.text, "💖 SPONSOR")
            app.toggle_language()
            self.assertEqual(app.lang, "en")
            app.scanned_files = []
            app.file_checked = {}
            # Verify async_generate_payload resolves provider_name without NameError
            app.file_checked = {"src/app.py": True}
            app.file_snippets = {"src/app.py": "def test(): pass"}
            # Mock generator to avoid real network call during test
            from unittest.mock import patch, MagicMock
            with patch("tzero.tzero_v3.ContextGenerator.generate_readme", return_value="# Mock Result"):
                app.async_generate_payload("https://api.openai.com/v1", "test-key", ["src/app.py"])
                self.assertFalse(app.cancel_event.is_set())

            # Verify that an API 403 error triggers seamless offline AST fallback
            with patch("tzero.tzero_v3.ContextGenerator.generate_readme", side_effect=IOError("API Error code HTTP 403: Authorization failed")):
                app.async_generate_payload("https://integrate.api.nvidia.com/v1", "test-key", ["src/app.py"])
                root.update()
                preview = app.preview_text.get("1.0", "end").strip()
                self.assertIn("T-Zero Context Tree", preview)
                self.assertIn("src/app.py", preview)

                # The audit runs in a worker; process Tk events until its report arrives.
                import time
                with patch.object(app, "_collect_security_audit", return_value=([], 0, 0, 0, 0, 0, 0)):
                    app.run_quick_security_audit()
                    deadline = time.monotonic() + 3
                    def poll_audit():
                        if "Security Audit" in app.console_text.get("1.0", "end") or time.monotonic() >= deadline:
                            root.quit()
                        else:
                            root.after(10, poll_audit)
                    root.after(10, poll_audit)
                    root.mainloop()
                self.assertIn("Security Audit", app.console_text.get("1.0", "end"))

                # Verify on_scan_finish updates KPICard and gauge metrics without error
                app.on_scan_finish(["src/app.py", "README.md"], {"src/app.py": 128, "README.md": 64}, {"src/app.py": "code", "README.md": "doc"})
                root.update()
                self.assertTrue(app.has_scanned)
                if hasattr(app, "kpi_card") and hasattr(app.kpi_card, "lbl_prim"):
                    self.assertIn("2", app.kpi_card.lbl_prim.cget("text"))

                # Verify Graph Tab & NodeGraphCanvas
                app.switch_tab(5)
                root.update()
                self.assertIsNotNone(app.node_canvas)
                self.assertIn("root", app.node_canvas.nodes)
                self.assertGreater(len(app.node_canvas.nodes), 1)

                # Test affine transform inversion
                sx, sy = app.node_canvas.to_screen(50.0, 75.0)
                wx, wy = app.node_canvas.to_world(sx, sy)
                self.assertAlmostEqual(wx, 50.0, places=2)
                self.assertAlmostEqual(wy, 75.0, places=2)

                # Test zoom clamping
                initial_sf = app.node_canvas.scale_factor
                app.node_canvas.zoom(1.5)
                self.assertGreater(app.node_canvas.scale_factor, initial_sf)
                app.node_canvas.zoom(100.0)
                self.assertLessEqual(app.node_canvas.scale_factor, 5.0)
                app.node_canvas.zoom(0.001)
                self.assertGreaterEqual(app.node_canvas.scale_factor, 0.15)
                app.node_canvas.reset_view()

                # Test collision avoidance pass
                app.node_canvas.resolve_collisions()
                root.update()

                # Test full screen maximize toggle
                self.assertFalse(app.graph_maximized)
                app.toggle_graph_maximize()
                self.assertTrue(app.graph_maximized)
                self.assertTrue(app.node_canvas.is_fullscreen)
                app.toggle_graph_maximize()
                self.assertFalse(app.graph_maximized)
                self.assertFalse(app.node_canvas.is_fullscreen)
        finally:
            try:
                root.destroy()
            except Exception:
                pass
            app = None
            root = None
            import gc
            gc.collect()


class TestStartupPopupCadence(unittest.TestCase):
    def test_star_only_first_and_every_tenth_and_sponsor_every_fifth_or_weekly(self):
        from tzero.tzero_v3 import decide_startup_popup, SPONSOR_WEEKLY_INTERVAL_SECONDS

        profile = {}
        t0 = 1_700_000_000.0
        # 1st launch -> star
        self.assertEqual(decide_startup_popup(profile, now_ts=t0), "star")
        # Launches 2..4 same day -> none (not shown on every launch!)
        for _ in range(3):
            self.assertEqual(decide_startup_popup(profile, now_ts=t0 + 60), "none")
        # 5th launch -> sponsor
        self.assertEqual(decide_startup_popup(profile, now_ts=t0 + 120), "sponsor")
        # Launches 6..9 same day -> none
        for _ in range(4):
            self.assertEqual(decide_startup_popup(profile, now_ts=t0 + 180), "none")
        # 10th launch -> star
        self.assertEqual(decide_startup_popup(profile, now_ts=t0 + 240), "star")
        # Launch 11 after 7+ days -> weekly sponsor trigger
        self.assertEqual(
            decide_startup_popup(profile, now_ts=t0 + 120 + SPONSOR_WEEKLY_INTERVAL_SECONDS + 10),
            "sponsor",
        )
        # Subsequent launch right after -> none
        self.assertEqual(
            decide_startup_popup(profile, now_ts=t0 + 120 + SPONSOR_WEEKLY_INTERVAL_SECONDS + 20),
            "none",
        )

    def test_dismissed_flags_respected(self):
        from tzero.tzero_v3 import decide_startup_popup

        profile = {
            "gui_launch_count": 9,
            "last_sponsor_popup_ts": 1_700_000_000.0,
            "star_popup_dismissed_v12": True,
            "sponsor_popup_dismissed_v12": True,
        }
        self.assertEqual(decide_startup_popup(profile, now_ts=1_705_000_000.0), "none")


if __name__ == "__main__":
    unittest.main()

