"""Catch release/version drift between app, installer, CI and updater files."""
from pathlib import Path
import json
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class TestReleaseMetadata(unittest.TestCase):
    def test_application_installer_and_ci_use_the_same_version(self):
        versions = json.loads((ROOT / "installer" / "versions.json").read_text(encoding="utf-8"))
        version = versions["setup_version"]
        app_source = (ROOT / "tracker" / "gui" / "main_window.py").read_text(encoding="utf-8")
        inno_source = (ROOT / "installer" / "build-assets" / "desktop.iss").read_text(encoding="utf-8")
        build_source = (ROOT / "installer" / "build_desktop.ps1").read_text(encoding="utf-8")
        workflow_source = (ROOT / ".github" / "workflows" / "build-windows-setup.yml").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")

        self.assertIn(f'APP_VERSION = "{version}"', app_source)
        self.assertIn(f'#define ProductVersion "{version}"', inno_source)
        self.assertIn(f"$Version -ne '{version}'", build_source)
        setup_name = f"Whatnot-Stream-Tracker-v{version}-Setup"
        self.assertEqual(workflow_source.count(setup_name), 2)
        self.assertIn(f"dist\\{setup_name}.exe", readme)

    def test_v3_font_is_loaded_and_bundled_with_its_license(self):
        main_source = (ROOT / "tracker" / "gui" / "main_window.py").read_text(encoding="utf-8")
        spec_source = (ROOT / "installer" / "build-assets" / "desktop_app.spec").read_text(encoding="utf-8")
        self.assertIn('assets/fonts/Nunito-Variable.ttf', main_source)
        self.assertIn('"Nunito-Variable.ttf"', spec_source)
        self.assertIn('"OFL-Nunito.txt"', spec_source)
        self.assertIn('APP_VERSION = "1.4.0"', main_source)

    def test_update_controls_and_manifest_tool_are_in_the_release_source(self):
        main_source = (ROOT / "tracker" / "gui" / "main_window.py").read_text(encoding="utf-8")
        update_config = (ROOT / "tracker" / "update_config.py").read_text(encoding="utf-8")
        dialog_source = (ROOT / "tracker" / "gui" / "update_dialog.py").read_text(encoding="utf-8")
        manifest_tool = (ROOT / "installer" / "create_update_manifest.ps1").read_text(encoding="utf-8")
        launcher_source = (ROOT / "tracker" / "gui" / "update_launcher.py").read_text(encoding="utf-8")
        inno_source = (ROOT / "installer" / "build-assets" / "desktop.iss").read_text(encoding="utf-8")

        self.assertIn("Nach Updates suchen", main_source)
        self.assertIn("Jetzt aktualisieren", dialog_source)
        self.assertIn('UPDATE_MANIFEST_URL = ""', update_config)
        self.assertIn("CreateNew", manifest_tool)
        self.assertIn("/SILENT", launcher_source)
        self.assertIn("AppId={{180597F2-40DE-4A36-A1A2-101C929B2964}", inno_source)


if __name__ == "__main__":
    unittest.main()
