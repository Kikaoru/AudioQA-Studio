"""Asset type suggestions from folder and file names."""
from __future__ import annotations

from pathlib import Path

ASSET_TYPES = ("BGM", "SFX", "Dialogue", "Ambience", "Foley", "UI", "Cinematic")

_FOLDER_MAP = {
    "bgm": "BGM",
    "music": "BGM",
    "ost": "BGM",
    "sfx": "SFX",
    "fx": "SFX",
    "sound": "SFX",
    "sounds": "SFX",
    "dialogue": "Dialogue",
    "dialog": "Dialogue",
    "vo": "Dialogue",
    "voice": "Dialogue",
    "speech": "Dialogue",
    "ambience": "Ambience",
    "ambient": "Ambience",
    "amb": "Ambience",
    "atmos": "Ambience",
    "foley": "Foley",
    "ui": "UI",
    "gui": "UI",
    "hud": "UI",
    "cinematic": "Cinematic",
    "cinematics": "Cinematic",
    "cutscene": "Cinematic",
    "cs": "Cinematic",
}

_NAME_TOKENS = (
    ("cinematic", "Cinematic"),
    ("cutscene", "Cinematic"),
    ("foley", "Foley"),
    ("ambience", "Ambience"),
    ("ambient", "Ambience"),
    ("dialogue", "Dialogue"),
    ("dialog", "Dialogue"),
    ("voice", "Dialogue"),
    ("bgm", "BGM"),
    ("music", "BGM"),
    ("_ui_", "UI"),
    ("ui_", "UI"),
    ("sfx", "SFX"),
)


def suggest_asset_type(relative_path: str) -> tuple[str, str]:
    """Return (asset_type, reason). Reason is folder, filename, or default."""
    path = Path(relative_path)
    folders = [part.lower() for part in path.parts[:-1]]
    for folder in folders:
        if folder in _FOLDER_MAP:
            return _FOLDER_MAP[folder], f"folder:{folder}"
    stem = path.stem.lower()
    padded = f"_{stem}_"
    for token, asset_type in _NAME_TOKENS:
        if token in stem or token in padded:
            return asset_type, f"filename:{token.strip('_')}"
    return "SFX", "default"


def classify_asset(relative_path: str, manual: str | None = None) -> dict:
    suggested, reason = suggest_asset_type(relative_path)
    chosen = manual if manual in ASSET_TYPES else suggested
    return {
        "asset_type": chosen,
        "suggested_type": suggested,
        "suggestion_reason": reason,
        "manual": bool(manual in ASSET_TYPES),
    }


def folder_category(asset_type: str) -> str:
    mapping = {
        "BGM": "music",
        "SFX": "sfx",
        "Dialogue": "dialogue",
        "Ambience": "ambience",
        "Foley": "sfx",
        "UI": "ui",
        "Cinematic": "music",
    }
    return mapping.get(asset_type, "default")
