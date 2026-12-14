"""Per-user paths and bundled OCR discovery for the desktop application."""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from .config import load_config, save_config

APP_FOLDER = "Whatnot Stream Tracker"


def app_directory() -> Path:
    """Return the directory containing the installed executable or source tree."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


def resource_path(relative_path: str | os.PathLike) -> Path:
    """Resolve a read-only resource in source mode or a PyInstaller bundle."""
    if getattr(sys, "frozen", False):
        root = Path(getattr(sys, "_MEIPASS", app_directory()))
    else:
        root = app_directory()
    return root / relative_path


def user_config_directory() -> Path:
    if os.name == "nt":
        root = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        root = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return root / APP_FOLDER


def user_data_directory() -> Path:
    if os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    else:
        root = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state"))
    return root / APP_FOLDER


def documents_directory() -> Path:
    if os.name == "nt":
        home = Path(os.environ.get("USERPROFILE", Path.home()))
        return home / "Documents" / APP_FOLDER
    configured = os.environ.get("XDG_DOCUMENTS_DIR")
    if configured:
        configured = configured.strip().strip('"').replace("$HOME", str(Path.home()))
        return Path(configured) / APP_FOLDER
    return Path.home() / "Documents" / APP_FOLDER


def default_output_paths(documents_dir: Path | None = None, data_dir: Path | None = None) -> dict:
    documents_dir = Path(documents_dir or documents_directory())
    data_dir = Path(data_dir or user_data_directory())
    return {
        "csv_path": str(documents_dir / "ergebnisse.csv"),
        "xlsx_path": str(documents_dir / "Ergebnisse" / "ergebnisse.xlsx"),
        "log_path": str(data_dir / "tracker.log"),
    }


def _absolute_legacy_outputs(config: dict, base_directory: Path) -> None:
    """Anchor relative paths from a migrated CLI config to its old working folder."""
    output = config.setdefault("output", {})
    for key in ("csv_path", "xlsx_path", "log_path"):
        value = output.get(key)
        if not value:
            continue
        candidate = Path(value).expanduser()
        if not candidate.is_absolute():
            output[key] = str((base_directory / candidate).resolve())


def initialize_user_config(
    config_directory: Path | None = None,
    source_directory: Path | None = None,
    documents_dir: Path | None = None,
    data_dir: Path | None = None,
) -> tuple[Path, dict]:
    """Create/read the desktop config, migrating a legacy in-folder config once.

    Existing configs and their output locations are kept. First run defaults to
    Documents for CSV/XLSX and the user's local app-data folder for logs.
    """
    config_directory = Path(config_directory or user_config_directory())
    source_directory = Path(source_directory or app_directory())
    config_directory.mkdir(parents=True, exist_ok=True)
    config_path = config_directory / "config.json"

    if config_path.exists():
        config = load_config(config_path)
        config.setdefault("ui", {})
        config["ui"].setdefault("theme", "dark")
        config["ui"].setdefault("reduce_motion", False)
        return config_path, config

    legacy_path = source_directory / "config.json"
    if legacy_path.is_file():
        config = load_config(legacy_path)
        _absolute_legacy_outputs(config, legacy_path.parent)
    else:
        config = load_config()
        config.setdefault("output", {}).update(default_output_paths(documents_dir, data_dir))

    config.setdefault("ui", {})
    config["ui"].setdefault("theme", "dark")
    config["ui"].setdefault("reduce_motion", False)
    save_config(config_path, config)
    return config_path, config


def persist_config(config_path: Path, config: dict) -> None:
    config_path = Path(config_path)
    config_path.parent.mkdir(parents=True, exist_ok=True)
    save_config(config_path, config)


def bundled_ocr_paths(base_directory: Path | None = None) -> tuple[str | None, str | None]:
    """Return bundled Tesseract executable and tessdata directory, if present."""
    base_directory = Path(base_directory or app_directory())
    executable_candidates = (
        base_directory / "runtime" / "tesseract" / "tesseract.exe",
        base_directory / "runtime" / "tesseract" / "tesseract",
        base_directory / "runtime" / "Tesseract-OCR" / "tesseract.exe",
        base_directory / "tesseract" / "tesseract.exe",
    )
    executable = next((candidate for candidate in executable_candidates if candidate.is_file()), None)

    data_candidates = (
        base_directory / "runtime" / "tesseract" / "tessdata",
        base_directory / "runtime" / "Tesseract-OCR" / "tessdata",
        base_directory / "runtime" / "tessdata",
        base_directory / "tesseract" / "tessdata",
    )
    tessdata = next(
        (candidate for candidate in data_candidates if candidate.is_dir()), None
    )

    if executable is None:
        system_executable = shutil.which("tesseract")
        if system_executable:
            executable = Path(system_executable)
            if tessdata is None:
                env_path = os.environ.get("TESSDATA_PREFIX")
                if env_path:
                    env_candidate = Path(env_path)
                    if (env_candidate / "tessdata").is_dir():
                        env_candidate = env_candidate / "tessdata"
                    if env_candidate.is_dir():
                        tessdata = env_candidate

    return (str(executable) if executable else None,
            str(tessdata) if tessdata else None)
