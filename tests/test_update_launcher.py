"""Tests that paths are safely quoted in the updater helper."""
from __future__ import annotations

import unittest

from tracker.gui.update_launcher import build_update_script


class TestUpdateLauncher(unittest.TestCase):
    def test_windows_paths_are_single_quoted_and_install_is_explicit(self):
        script = build_update_script(
            r"C:\Users\O'Connor\AppData\Local\Temp\update.exe",
            r"C:\Program Files\Whatnot Stream Tracker\WhatnotStreamTracker.exe",
        )
        self.assertIn("O''Connor", script)
        self.assertIn("/SILENT", script)
        self.assertIn("Start-Process -FilePath $app", script)
        self.assertIn("Start-Sleep -Milliseconds 1200", script)
        self.assertIn("if ($installed)", script)
        self.assertIn("[Environment]::NewLine", script)
        self.assertIn("[System.Windows.Forms.MessageBoxButtons]::OK", script)
        self.assertIn("[System.Windows.Forms.MessageBoxIcon]::Error", script)
        self.assertNotIn("Invoke-Expression", script)
        self.assertNotIn("ExecutionPolicy Bypass'", script)


if __name__ == "__main__":
    unittest.main()
