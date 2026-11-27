"""Remember the user's settings between runs (a small JSON file).

Only the values you change with the keyboard are stored (speed, wind, snow,
fire, fireflies and the four toggles) - never the pause or help state.

Location:
    Windows  %APPDATA%\\Winterfall\\settings.json
    macOS    ~/Library/Application Support/Winterfall/settings.json
    Linux    $XDG_CONFIG_HOME/winterfall/settings.json (or ~/.config/...)
The environment variable WINTERFALL_CONFIG_DIR overrides the folder.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from config import LIMITS, Settings

STORED = ("speed", "wind", "snow", "fire", "flies", "snow_on", "fire_on", "glow_on", "moon_on")


def config_dir() -> Path:
    override = os.environ.get("WINTERFALL_CONFIG_DIR")
    if override:
        return Path(override)
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
        return base / "Winterfall"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Winterfall"
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "winterfall"


def settings_path() -> Path:
    return config_dir() / "settings.json"


def load(settings: Settings, path: Path | None = None) -> bool:
    """Apply stored values to ``settings``. Returns True if a file was read.

    Unknown keys, wrong types and out-of-range numbers are ignored, so a
    damaged or hand-edited file can never break start-up.
    """
    path = path or settings_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if not isinstance(data, dict):
        return False
    for name in STORED:
        value = data.get(name)
        current = getattr(settings, name)
        if isinstance(current, bool):
            if isinstance(value, bool):
                setattr(settings, name, value)
        elif isinstance(value, (int, float)) and not isinstance(value, bool):
            lo, hi, _ = LIMITS[name]
            setattr(settings, name, round(min(hi, max(lo, float(value))), 2))
    return True


def save(settings: Settings, path: Path | None = None) -> bool:
    """Write the stored values. Failures (read-only disk ...) are silent."""
    path = path or settings_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {name: getattr(settings, name) for name in STORED}
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        return True
    except OSError:
        return False
