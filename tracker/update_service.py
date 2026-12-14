"""HTTPS update-feed parsing and verified Windows-installer downloads.

The app downloads only a versioned Windows x64 installer whose SHA-256 matches
the HTTPS manifest. No installer is launched by this module; the GUI asks the
user first and starts the verified file only after explicit confirmation.
"""
from __future__ import annotations

import hashlib
import hmac
import http.client
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

PRODUCT_ID = "whatnot-stream-tracker"
EXPECTED_PLATFORM = "windows-x64"
MAX_MANIFEST_BYTES = 64 * 1024
MAX_INSTALLER_BYTES = 512 * 1024 * 1024
DOWNLOAD_CHUNK_BYTES = 512 * 1024
_VERSION_RE = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
_SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")


class UpdateError(RuntimeError):
    """An update feed or installer could not be safely used."""


class UpdateCancelled(UpdateError):
    """The user cancelled the update download."""


@dataclass(frozen=True)
class ReleaseInfo:
    version: str
    setup_url: str
    sha256: str
    release_notes: str = ""


def parse_version(value: str) -> tuple[int, int, int]:
    """Parse the app's intentionally simple X.Y.Z release version."""
    if not isinstance(value, str) or len(value) > 32 or not _VERSION_RE.fullmatch(value):
        raise UpdateError("Das Update-Manifest enthält keine gültige Versionsnummer.")
    try:
        return tuple(int(part) for part in value.split("."))  # type: ignore[return-value]
    except ValueError as exc:
        raise UpdateError("Das Update-Manifest enthält keine gültige Versionsnummer.") from exc


def validate_https_url(value: str) -> str:
    """Return a safe HTTPS URL or fail closed."""
    if not isinstance(value, str) or not value or len(value) > 2048:
        raise UpdateError("Im Update-Manifest fehlt eine gültige HTTPS-Adresse.")
    try:
        parsed = urllib.parse.urlsplit(value)
        # Accessing .port also rejects malformed port values.
        _ = parsed.port
    except ValueError as exc:
        raise UpdateError("Die HTTPS-Adresse im Update-Manifest ist ungültig.") from exc
    if (
        parsed.scheme.lower() != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.fragment
    ):
        raise UpdateError("Update-Manifest und Setup müssen über HTTPS erreichbar sein.")
    return value


def parse_update_manifest(
    payload: bytes,
    current_version: str,
    expected_channel: str = "stable",
) -> ReleaseInfo | None:
    """Validate a feed payload; return None if it is not newer than the app."""
    if not isinstance(payload, bytes) or len(payload) > MAX_MANIFEST_BYTES:
        raise UpdateError("Das Update-Manifest ist ungültig oder zu groß.")
    try:
        document = json.loads(payload.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise UpdateError("Das Update-Manifest konnte nicht gelesen werden.") from exc
    if not isinstance(document, dict):
        raise UpdateError("Das Update-Manifest hat ein ungültiges Format.")
    if document.get("product") != PRODUCT_ID:
        raise UpdateError("Das Update-Manifest gehört nicht zum Whatnot Stream Tracker.")
    if document.get("channel") != expected_channel:
        raise UpdateError("Das Update-Manifest gehört nicht zum stabilen Release-Kanal.")
    if document.get("platform") != EXPECTED_PLATFORM:
        raise UpdateError("Das Update-Manifest ist nicht für Windows x64 bestimmt.")

    latest_version = document.get("version")
    latest_parts = parse_version(latest_version)
    current_parts = parse_version(current_version)
    if latest_parts <= current_parts:
        return None

    setup_url = validate_https_url(document.get("setup_url"))
    checksum = document.get("sha256")
    if not isinstance(checksum, str) or not _SHA256_RE.fullmatch(checksum):
        raise UpdateError("Das Update-Manifest enthält keine gültige SHA-256-Prüfsumme.")
    release_notes = document.get("release_notes", "")
    if not isinstance(release_notes, str):
        raise UpdateError("Die Versionshinweise im Update-Manifest sind ungültig.")
    # Keep dialogs responsive and treat all notes as plain text in the UI.
    release_notes = release_notes[:4000]
    return ReleaseInfo(
        version=latest_version,
        setup_url=setup_url,
        sha256=checksum.lower(),
        release_notes=release_notes,
    )


def fetch_latest_release(
    manifest_url: str,
    current_version: str,
    expected_channel: str = "stable",
    timeout: float = 8.0,
) -> ReleaseInfo | None:
    """Fetch and validate the small public latest.json over HTTPS."""
    url = validate_https_url(manifest_url)
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": f"WhatnotStreamTracker/{current_version}",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            # urllib follows redirects automatically, so validate the final URL too.
            validate_https_url(response.geturl())
            payload = response.read(MAX_MANIFEST_BYTES + 1)
    except UpdateError:
        raise
    except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException) as exc:
        raise UpdateError("Der Update-Server ist momentan nicht erreichbar.") from exc
    if len(payload) > MAX_MANIFEST_BYTES:
        raise UpdateError("Das Update-Manifest ist größer als zulässig.")
    return parse_update_manifest(payload, current_version, expected_channel)


def download_setup(
    release: ReleaseInfo,
    destination: str | Path,
    progress_callback: Callable[[int], None] | None = None,
    cancel_requested: Callable[[], bool] | None = None,
    timeout: float = 12.0,
) -> Path:
    """Download a setup to a new path and verify size, PE signature and SHA-256."""
    if not isinstance(release, ReleaseInfo):
        raise UpdateError("Für den Download liegen keine gültigen Update-Daten vor.")
    url = validate_https_url(release.setup_url)
    if not isinstance(release.sha256, str) or not _SHA256_RE.fullmatch(release.sha256):
        raise UpdateError("Die SHA-256-Prüfsumme des Setups ist ungültig.")
    target = Path(destination)
    if target.suffix.lower() != ".exe":
        raise UpdateError("Das Update-Ziel muss eine Windows-Setup-Datei (.exe) sein.")
    if target.exists():
        raise UpdateError("Die temporäre Update-Datei existiert bereits; sie wurde nicht überschrieben.")
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")
    if partial.exists():
        raise UpdateError("Eine temporäre Update-Datei ist bereits vorhanden.")

    request = urllib.request.Request(
        url,
        headers={"Accept": "application/octet-stream", "User-Agent": f"WhatnotStreamTracker/{release.version}"},
        method="GET",
    )
    if cancel_requested and cancel_requested():
        raise UpdateCancelled("Der Update-Download wurde abgebrochen.")

    succeeded = False
    partial_created = False
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            validate_https_url(response.geturl())
            raw_length = response.headers.get("Content-Length")
            total = None
            if raw_length:
                try:
                    total = int(raw_length)
                except (TypeError, ValueError) as exc:
                    raise UpdateError("Der Update-Server hat eine ungültige Dateigröße gemeldet.") from exc
                if total < 1 or total > MAX_INSTALLER_BYTES:
                    raise UpdateError("Die Setup-Datei hat eine unzulässige Größe.")

            digest = hashlib.sha256()
            received = 0
            output_stream = partial.open("xb")
            partial_created = True
            with output_stream as output:
                while True:
                    if cancel_requested and cancel_requested():
                        raise UpdateCancelled("Der Update-Download wurde abgebrochen.")
                    block = response.read(DOWNLOAD_CHUNK_BYTES)
                    if not block:
                        break
                    received += len(block)
                    if received > MAX_INSTALLER_BYTES or (total is not None and received > total):
                        raise UpdateError("Die geladene Setup-Datei ist größer als angekündigt.")
                    output.write(block)
                    digest.update(block)
                    if progress_callback:
                        progress_callback(min(99, int(received * 100 / total)) if total else -1)

            if received == 0:
                raise UpdateError("Der Update-Server hat eine leere Setup-Datei geliefert.")
            if total is not None and received != total:
                raise UpdateError("Der Download wurde unvollständig übertragen.")
            if not hmac.compare_digest(digest.hexdigest().lower(), release.sha256.lower()):
                raise UpdateError("Die SHA-256-Prüfung des Setups ist fehlgeschlagen; die Datei wurde verworfen.")
            with partial.open("rb") as downloaded:
                if downloaded.read(2) != b"MZ":
                    raise UpdateError("Die geladene Datei ist kein Windows-Programm; sie wurde verworfen.")
            if cancel_requested and cancel_requested():
                raise UpdateCancelled("Der Update-Download wurde abgebrochen.")

            # Hard-linking is atomic and refuses to replace an existing target.
            # Both paths share a directory, so they are on the same filesystem.
            os.link(partial, target)
            succeeded = True
            try:
                partial.unlink()
            except OSError:
                pass
            if progress_callback:
                progress_callback(100)
            return target
    except (UpdateError, UpdateCancelled):
        raise
    except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException) as exc:
        raise UpdateError("Das Setup konnte nicht vollständig geladen werden.") from exc
    finally:
        if partial_created and not succeeded:
            try:
                partial.unlink(missing_ok=True)
            except OSError:
                pass
