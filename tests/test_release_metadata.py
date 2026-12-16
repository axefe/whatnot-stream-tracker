"""Catch release/version drift between app, installer, CI and updater files."""
from pathlib import Path
import json
import unittest

from tracker.update_config import UPDATE_CHANNEL, UPDATE_MANIFEST_URL

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_FEED_URL = (
    "https://github.com/axefe/whatnot-stream-tracker/releases/latest/download/latest.json"
)


class TestReleaseMetadata(unittest.TestCase):
    def test_application_installer_and_ci_use_the_same_version(self):
        versions = json.loads((ROOT / "installer" / "versions.json").read_text(encoding="utf-8"))
        version = versions["setup_version"]
        app_source = (ROOT / "tracker" / "gui" / "main_window.py").read_text(encoding="utf-8")
        inno_source = (ROOT / "installer" / "build-assets" / "desktop.iss").read_text(encoding="utf-8")
        build_source = (ROOT / "installer" / "build_desktop.ps1").read_text(encoding="utf-8")
        manifest_tool = (ROOT / "installer" / "create_update_manifest.ps1").read_text(encoding="utf-8")
        workflow_source = (ROOT / ".github" / "workflows" / "build-windows-setup.yml").read_text(encoding="utf-8")

        self.assertEqual(version, "1.4.4")
        self.assertIn(f'APP_VERSION = "{version}"', app_source)
        self.assertIn(f'#define ProductVersion "{version}"', inno_source)
        self.assertIn(f"$Version -ne '{version}'", build_source)
        self.assertIn('$BaseName = "Setup-v$Version"', build_source)
        self.assertIn('$ExpectedName = "Setup-v$Version.exe"', manifest_tool)
        self.assertIn('OutputBaseFilename=Setup-v{#ProductVersion}', inno_source)
        self.assertIn('name: Windows-Setup-v${{ steps.version.outputs.version }}', workflow_source)
        self.assertIn('path: dist/Setup-v${{ steps.version.outputs.version }}.exe', workflow_source)
        self.assertEqual(workflow_source.count('$setupName = "Setup-v$env:RELEASE_VERSION.exe"'), 3)
        self.assertIn('--title $tag --notes ""', workflow_source)
        self.assertIn("refs/tags/v", workflow_source)
        self.assertIn("gh release create", workflow_source)
        self.assertIn("Smoke-test update-manifest generation", workflow_source)
        self.assertNotIn("release-notes", workflow_source)
        self.assertNotIn("Whatnot Stream Tracker $tag", workflow_source)
        self.assertNotIn("--clobber", workflow_source)
        self.assertIn("Setup und Manifest werden nicht überschrieben", workflow_source)
        self.assertIn("latest.json", workflow_source)

    def test_user_guides_are_removed_and_legal_notices_are_preserved(self):
        self.assertFalse((ROOT / "README.md").exists())
        self.assertFalse((ROOT / "installer" / "README.md").exists())
        notes_dir = ROOT / "installer" / "release-notes"
        self.assertFalse(notes_dir.exists())
        self.assertTrue((ROOT / "installer" / "THIRD_PARTY_NOTICES.md").is_file())
        self.assertTrue((ROOT / "installer" / "THIRD_PARTY_NOTICES.txt").is_file())
        self.assertTrue((ROOT / "licenses" / "LGPL-3.0.txt").is_file())

    def test_v3_font_is_loaded_and_bundled_with_its_license(self):
        main_source = (ROOT / "tracker" / "gui" / "main_window.py").read_text(encoding="utf-8")
        spec_source = (ROOT / "installer" / "build-assets" / "desktop_app.spec").read_text(encoding="utf-8")
        self.assertIn('assets/fonts/Nunito-Variable.ttf', main_source)
        self.assertIn('"Nunito-Variable.ttf"', spec_source)
        self.assertIn('"OFL-Nunito.txt"', spec_source)

    def test_public_stable_feed_and_update_release_tooling_are_configured(self):
        main_source = (ROOT / "tracker" / "gui" / "main_window.py").read_text(encoding="utf-8")
        dialog_source = (ROOT / "tracker" / "gui" / "update_dialog.py").read_text(encoding="utf-8")
        manifest_tool = (ROOT / "installer" / "create_update_manifest.ps1").read_text(encoding="utf-8")
        launcher_source = (ROOT / "tracker" / "gui" / "update_launcher.py").read_text(encoding="utf-8")
        inno_source = (ROOT / "installer" / "build-assets" / "desktop.iss").read_text(encoding="utf-8")

        self.assertEqual(UPDATE_MANIFEST_URL, EXPECTED_FEED_URL)
        self.assertEqual(UPDATE_CHANNEL, "stable")
        self.assertIn("Nach Updates suchen", main_source)
        self.assertIn("Jetzt aktualisieren", dialog_source)
        self.assertIn("CreateNew", manifest_tool)
        self.assertIn("/SILENT", launcher_source)
        self.assertIn("AppId={{180597F2-40DE-4A36-A1A2-101C929B2964}", inno_source)
        self.assertIn("product = 'whatnot-stream-tracker'", manifest_tool)
        self.assertIn('setup_url = $DownloadUrl', manifest_tool)
        self.assertIn("release_notes = $ReleaseNotes", manifest_tool)


if __name__ == "__main__":
    unittest.main()
