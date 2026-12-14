"""Offline tests for update-feed validation and installer verification."""
from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tracker.update_service import (
    PRODUCT_ID,
    ReleaseInfo,
    UpdateCancelled,
    UpdateError,
    download_setup,
    fetch_latest_release,
    parse_update_manifest,
    parse_version,
)


class FakeResponse:
    def __init__(self, body: bytes, url: str, headers: dict[str, str] | None = None):
        self.body = body
        self.url = url
        self.headers = headers or {"Content-Length": str(len(body))}
        self._offset = 0

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def geturl(self):
        return self.url

    def read(self, size: int = -1):
        if size < 0:
            size = len(self.body) - self._offset
        part = self.body[self._offset:self._offset + size]
        self._offset += len(part)
        return part


def manifest_bytes(**overrides) -> bytes:
    data = {
        "product": PRODUCT_ID,
        "channel": "stable",
        "platform": "windows-x64",
        "version": "1.4.1",
        "setup_url": "https://updates.example.test/Whatnot-Stream-Tracker-v1.4.1-Setup.exe",
        "sha256": "a" * 64,
        "release_notes": "Fehlerbehebungen",
    }
    data.update(overrides)
    return json.dumps(data).encode("utf-8")


class TestVersionAndManifest(unittest.TestCase):
    def test_strict_semver_parses_numeric_components(self):
        self.assertEqual(parse_version("1.4.12"), (1, 4, 12))
        for invalid in ("1.4", "v1.4.0", "1.4.0-beta", "01.4.0", "1.4.0 "):
            with self.subTest(invalid=invalid), self.assertRaises(UpdateError):
                parse_version(invalid)

    def test_only_newer_matching_stable_windows_release_is_returned(self):
        release = parse_update_manifest(manifest_bytes(), "1.4.0")
        self.assertEqual(release, ReleaseInfo(
            version="1.4.1",
            setup_url="https://updates.example.test/Whatnot-Stream-Tracker-v1.4.1-Setup.exe",
            sha256="a" * 64,
            release_notes="Fehlerbehebungen",
        ))
        self.assertIsNone(parse_update_manifest(manifest_bytes(), "1.4.1"))
        self.assertIsNone(parse_update_manifest(manifest_bytes(version="1.3.9"), "1.4.0"))

    def test_invalid_product_channel_platform_url_or_checksum_is_rejected(self):
        bad_values = (
            {"product": "another-app"},
            {"channel": "beta"},
            {"platform": "windows-x86"},
            {"setup_url": "http://updates.example.test/setup.exe"},
            {"setup_url": "https://user:pass@updates.example.test/setup.exe"},
            {"sha256": "not-a-hash"},
            {"version": "1.4.1-beta"},
        )
        for changes in bad_values:
            with self.subTest(changes=changes), self.assertRaises(UpdateError):
                parse_update_manifest(manifest_bytes(**changes), "1.4.0")

    def test_notes_are_bounded_and_parsed_as_plain_text_data(self):
        release = parse_update_manifest(manifest_bytes(release_notes="x" * 5000), "1.4.0")
        self.assertEqual(len(release.release_notes), 4000)

    def test_fetch_requires_https_and_accepts_a_valid_feed(self):
        with self.assertRaises(UpdateError):
            fetch_latest_release("http://updates.example.test/latest.json", "1.4.0")
        response = FakeResponse(
            manifest_bytes(),
            "https://updates.example.test/latest.json",
        )
        with patch("tracker.update_service.urllib.request.urlopen", return_value=response):
            release = fetch_latest_release("https://updates.example.test/latest.json", "1.4.0")
        self.assertIsNotNone(release)
        self.assertEqual(release.version, "1.4.1")

    def test_https_downgrade_redirect_is_rejected(self):
        response = FakeResponse(
            manifest_bytes(),
            "http://updates.example.test/latest.json",
        )
        with patch("tracker.update_service.urllib.request.urlopen", return_value=response):
            with self.assertRaises(UpdateError):
                fetch_latest_release("https://updates.example.test/latest.json", "1.4.0")


class TestInstallerDownload(unittest.TestCase):
    def setUp(self):
        self.payload = b"MZ" + b"test-installer" * 8
        self.release = ReleaseInfo(
            version="1.4.1",
            setup_url="https://updates.example.test/Whatnot-Stream-Tracker-v1.4.1-Setup.exe",
            sha256=hashlib.sha256(self.payload).hexdigest(),
            release_notes="Test",
        )

    def test_download_writes_only_after_size_signature_and_hash_match(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "update.exe"
            response = FakeResponse(self.payload, self.release.setup_url)
            progress = []
            with patch("tracker.update_service.urllib.request.urlopen", return_value=response):
                result = download_setup(self.release, target, progress.append)
            self.assertEqual(result, target)
            self.assertEqual(target.read_bytes(), self.payload)
            self.assertEqual(progress[-1], 100)
            self.assertFalse(target.with_name(target.name + ".part").exists())

    def test_hash_mismatch_discards_partial_file(self):
        release = ReleaseInfo(
            self.release.version,
            self.release.setup_url,
            "0" * 64,
            self.release.release_notes,
        )
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "update.exe"
            response = FakeResponse(self.payload, release.setup_url)
            with patch("tracker.update_service.urllib.request.urlopen", return_value=response):
                with self.assertRaisesRegex(UpdateError, "SHA-256"):
                    download_setup(release, target)
            self.assertFalse(target.exists())
            self.assertFalse(target.with_name(target.name + ".part").exists())

    def test_non_executable_payload_is_rejected(self):
        payload = b"not an exe"
        release = ReleaseInfo(
            self.release.version,
            self.release.setup_url,
            hashlib.sha256(payload).hexdigest(),
        )
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "update.exe"
            response = FakeResponse(payload, release.setup_url)
            with patch("tracker.update_service.urllib.request.urlopen", return_value=response):
                with self.assertRaisesRegex(UpdateError, "Windows-Programm"):
                    download_setup(release, target)
            self.assertFalse(target.exists())

    def test_user_cancellation_discards_partial_file(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "update.exe"
            response = FakeResponse(self.payload, self.release.setup_url)
            with patch("tracker.update_service.urllib.request.urlopen", return_value=response):
                with self.assertRaises(UpdateCancelled):
                    download_setup(self.release, target, cancel_requested=lambda: True)
            self.assertFalse(target.exists())
            self.assertFalse(target.with_name(target.name + ".part").exists())

    def test_cancel_before_network_request_does_not_open_url(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "update.exe"
            with patch("tracker.update_service.urllib.request.urlopen") as open_url:
                with self.assertRaises(UpdateCancelled):
                    download_setup(self.release, target, cancel_requested=lambda: True)
            open_url.assert_not_called()
            self.assertFalse(target.exists())

    def test_existing_destination_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "update.exe"
            target.write_bytes(b"keep")
            with self.assertRaises(UpdateError):
                download_setup(self.release, target)
            self.assertEqual(target.read_bytes(), b"keep")

    def test_existing_partial_file_is_never_removed(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "update.exe"
            partial = target.with_name(target.name + ".part")
            partial.write_bytes(b"preserve")
            with self.assertRaises(UpdateError):
                download_setup(self.release, target)
            self.assertEqual(partial.read_bytes(), b"preserve")

    def test_incomplete_content_length_discards_partial_file(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "update.exe"
            response = FakeResponse(
                self.payload,
                self.release.setup_url,
                headers={"Content-Length": str(len(self.payload) + 1)},
            )
            with patch("tracker.update_service.urllib.request.urlopen", return_value=response):
                with self.assertRaisesRegex(UpdateError, "unvollständig"):
                    download_setup(self.release, target)
            self.assertFalse(target.exists())
            self.assertFalse(target.with_name(target.name + ".part").exists())

    def test_non_exe_target_is_rejected_before_network_access(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "update.zip"
            with self.assertRaisesRegex(UpdateError, r"\.exe"):
                download_setup(self.release, target)
            self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
