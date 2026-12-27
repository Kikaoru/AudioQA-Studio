"""Editable audio profiles and conversion to the existing scan specification."""
from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

from audioqa.spec import default_spec_dict, load_spec

PRESET_IDS = (
    "general",
    "unity",
    "unreal",
    "fmod",
    "wwise",
    "mobile",
    "pc",
    "custom",
)

PRESET_ALIASES = {
    "general": "general",
    "general-game-audio": "general",
    "unity": "unity",
    "unreal": "unreal",
    "unreal-engine": "unreal",
    "fmod": "fmod",
    "wwise": "wwise",
    "mobile": "mobile",
    "mobile-games": "mobile",
    "pc": "pc",
    "pc-games": "pc",
    "custom": "custom",
    "custom-profile": "custom",
}


def _base_profile(preset_id: str, name: str, description: str) -> dict[str, Any]:
    return {
        "id": preset_id,
        "name": name,
        "description": description,
        "kind": "recommended",
        "notes": {
            "recommended": "General production advice for game audio delivery. Not an engine hard requirement.",
            "engine_requirement": "Documented engine or middleware constraints when known. Empty if the engine does not enforce the value.",
        },
        "recommended": {
            "sample_rate": 48000,
            "bit_depth": 16,
            "codec": "wav",
            "channels": {"sfx": 1, "bgm": 2, "dialogue": 1, "ambience": 2, "ui": 1},
            "peak_dbfs": -1.0,
            "lufs_range": [-20.0, -12.0],
            "max_file_bytes": 15728640,
            "max_duration_s": 180.0,
            "silence_threshold_rms": 0.0015,
            "loop_seam_threshold": 0.08,
            "naming_pattern": "^[A-Za-z0-9][A-Za-z0-9_\\-\\.]*$",
        },
        "engine_requirements": {},
        "per_asset_type": {
            "BGM": {"channels": 2, "lufs_range": [-18.0, -12.0], "max_duration_s": 300.0},
            "SFX": {"channels": 1, "lufs_range": [-20.0, -12.0], "max_duration_s": 8.0},
            "Dialogue": {"channels": 1, "lufs_range": [-20.0, -14.0], "max_duration_s": 60.0},
            "Ambience": {"channels": 2, "lufs_range": [-24.0, -16.0], "max_duration_s": 180.0},
            "Foley": {"channels": 1, "lufs_range": [-22.0, -14.0], "max_duration_s": 8.0},
            "UI": {"channels": 1, "lufs_range": [-18.0, -10.0], "max_duration_s": 3.0},
            "Cinematic": {"channels": 2, "lufs_range": [-18.0, -12.0], "max_duration_s": 300.0},
        },
        "allowed_sample_rates": [48000],
        "allowed_bit_depths": [16],
        "allowed_formats": ["wav", "flac", "ogg"],
        "dc_offset_limit": 0.002,
        "true_peak_dbtp": -1.0,
        "phase_correlation_min": -0.2,
        "max_decoded_bytes": 31457280,
    }


def _presets() -> dict[str, dict[str, Any]]:
    general = _base_profile(
        "general",
        "General Game Audio",
        "Recommended delivery defaults for mixed game audio libraries.",
    )
    unity = deepcopy(general)
    unity.update({
        "id": "unity",
        "name": "Unity",
        "description": "Unity project audio. Recommended values are separate from importer constraints.",
    })
    unity["engine_requirements"] = {
        "source": "Unity documentation: Audio Clip import supports WAV, MP3, OGG, AIFF, among others. Exact limits depend on platform and import settings.",
        "allowed_formats": ["wav", "mp3", "ogg", "aiff", "aif"],
        "notes": "Unity does not require a single sample rate or LUFS target. Those remain recommended settings.",
    }
    unity["allowed_formats"] = ["wav", "mp3", "ogg", "aiff", "flac"]

    unreal = deepcopy(general)
    unreal.update({
        "id": "unreal",
        "name": "Unreal Engine",
        "description": "Unreal project and source audio. .uasset packages are not decoded by this tool.",
    })
    unreal["engine_requirements"] = {
        "source": "Unreal Engine commonly imports WAV source audio. Cooked packages are engine-specific.",
        "allowed_formats": ["wav"],
        "notes": "Sample rate and loudness targets are project recommendations unless a platform certification requires otherwise.",
    }
    unreal["allowed_formats"] = ["wav", "flac", "ogg"]

    fmod = deepcopy(general)
    fmod.update({
        "id": "fmod",
        "name": "FMOD",
        "description": "FMOD Studio source audio assets.",
    })
    fmod["engine_requirements"] = {
        "source": "FMOD Studio reads common PCM and compressed source files from the project audio assets folder.",
        "allowed_formats": ["wav", "ogg", "mp3", "flac", "aiff"],
        "notes": "Bank files (.bank) are compiled output and are marked unsupported for measurement.",
    }
    fmod["allowed_formats"] = ["wav", "ogg", "mp3", "flac", "aiff"]

    wwise = deepcopy(general)
    wwise.update({
        "id": "wwise",
        "name": "Wwise",
        "description": "Wwise original WAV sources.",
    })
    wwise["engine_requirements"] = {
        "source": "Wwise Originals are typically WAV. Converted .wem files are proprietary and unsupported here.",
        "allowed_formats": ["wav"],
        "notes": "Loudness and peak values are project recommendations, not Wwise hard requirements.",
    }
    wwise["allowed_formats"] = ["wav"]

    mobile = deepcopy(general)
    mobile.update({
        "id": "mobile",
        "name": "Mobile Games",
        "description": "Recommended mobile delivery: smaller files, often mono effects.",
    })
    mobile["recommended"]["sample_rate"] = 44100
    mobile["recommended"]["max_file_bytes"] = 4 * 1024 * 1024
    mobile["recommended"]["max_duration_s"] = 90.0
    mobile["allowed_sample_rates"] = [22050, 44100, 48000]
    mobile["allowed_formats"] = ["wav", "ogg", "mp3"]
    mobile["max_decoded_bytes"] = 8 * 1024 * 1024

    pc = deepcopy(general)
    pc.update({
        "id": "pc",
        "name": "PC Games",
        "description": "Recommended PC delivery with 48 kHz sources.",
    })
    pc["allowed_bit_depths"] = [16, 24]
    pc["recommended"]["bit_depth"] = 24
    pc["allowed_formats"] = ["wav", "flac", "ogg"]

    custom = deepcopy(general)
    custom.update({
        "id": "custom",
        "name": "Custom Profile",
        "description": "Editable project profile. Starts from general recommended settings.",
        "kind": "custom",
    })
    return {
        "general": general,
        "unity": unity,
        "unreal": unreal,
        "fmod": fmod,
        "wwise": wwise,
        "mobile": mobile,
        "pc": pc,
        "custom": custom,
    }


def list_presets() -> list[dict[str, str]]:
    return [
        {"id": item["id"], "name": item["name"], "description": item["description"]}
        for item in _presets().values()
    ]


def resolve_preset_id(name: str | None) -> str:
    if not name:
        return "general"
    key = str(name).strip().lower().replace(" ", "-")
    if key not in PRESET_ALIASES:
        raise KeyError(f"Unknown profile: {name}")
    return PRESET_ALIASES[key]


def load_preset(name: str | None = None) -> dict[str, Any]:
    preset_id = resolve_preset_id(name)
    return deepcopy(_presets()[preset_id])


def import_profile(path: str | Path) -> dict[str, Any]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Profile JSON must be an object")
    if "recommended" not in data and "sample_rate" in data:
        return spec_to_profile(load_spec(path))
    base = load_preset(data.get("id") or "custom")
    return _merge(base, data)


def export_profile(profile: dict[str, Any], path: str | Path) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(profile, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target


def spec_to_profile(spec: dict[str, Any]) -> dict[str, Any]:
    profile = load_preset("custom")
    profile["name"] = spec.get("name") or profile["name"]
    profile["description"] = spec.get("description") or profile["description"]
    rec = profile["recommended"]
    rec["sample_rate"] = int(spec.get("sample_rate") or rec["sample_rate"])
    rec["bit_depth"] = int(spec.get("bit_depth") or rec["bit_depth"])
    rec["peak_dbfs"] = float(spec.get("loudness", {}).get("peak_dbfs", rec["peak_dbfs"]))
    target = float(spec.get("loudness", {}).get("target_lufs", -16.0))
    tolerance = float(spec.get("loudness", {}).get("tolerance_lu", 4.0))
    rec["lufs_range"] = [target - tolerance, target + tolerance]
    rec["max_file_bytes"] = int(spec.get("size", {}).get("max_file_bytes", rec["max_file_bytes"]))
    rec["max_duration_s"] = float(spec.get("size", {}).get("max_duration_s", rec["max_duration_s"]))
    rec["silence_threshold_rms"] = float(spec.get("silence", {}).get("threshold_rms", rec["silence_threshold_rms"]))
    rec["loop_seam_threshold"] = float(spec.get("loops", {}).get("max_seam_jump", rec["loop_seam_threshold"]))
    rec["naming_pattern"] = spec.get("naming", {}).get("pattern") or rec["naming_pattern"]
    profile["allowed_sample_rates"] = list(spec.get("allowed_sample_rates") or [rec["sample_rate"]])
    profile["allowed_bit_depths"] = list(spec.get("allowed_bit_depths") or [rec["bit_depth"]])
    profile["allowed_formats"] = list(spec.get("allowed_formats") or profile["allowed_formats"])
    profile["max_decoded_bytes"] = int(spec.get("size", {}).get("max_decoded_bytes", profile["max_decoded_bytes"]))
    profile["source_spec"] = spec
    return profile


def profile_to_spec(profile: dict[str, Any]) -> dict[str, Any]:
    spec = default_spec_dict()
    rec = profile.get("recommended", {})
    spec["name"] = profile.get("name") or spec.get("name")
    spec["description"] = profile.get("description") or spec.get("description")
    spec["sample_rate"] = int(rec.get("sample_rate") or spec["sample_rate"])
    spec["bit_depth"] = int(rec.get("bit_depth") or spec["bit_depth"])
    spec["allowed_sample_rates"] = list(profile.get("allowed_sample_rates") or [spec["sample_rate"]])
    spec["allowed_bit_depths"] = list(profile.get("allowed_bit_depths") or [spec["bit_depth"]])
    spec["allowed_formats"] = list(profile.get("allowed_formats") or spec["allowed_formats"])
    lufs_range = rec.get("lufs_range") or [-20.0, -12.0]
    low, high = float(lufs_range[0]), float(lufs_range[1])
    spec["loudness"]["target_lufs"] = (low + high) / 2.0
    spec["loudness"]["tolerance_lu"] = max(0.5, (high - low) / 2.0)
    spec["loudness"]["peak_dbfs"] = float(rec.get("peak_dbfs", spec["loudness"]["peak_dbfs"]))
    spec["silence"]["threshold_rms"] = float(rec.get("silence_threshold_rms", spec["silence"]["threshold_rms"]))
    spec["loops"]["max_seam_jump"] = float(rec.get("loop_seam_threshold", spec["loops"]["max_seam_jump"]))
    spec["size"]["max_file_bytes"] = int(rec.get("max_file_bytes", spec["size"]["max_file_bytes"]))
    spec["size"]["max_duration_s"] = float(rec.get("max_duration_s", spec["size"]["max_duration_s"]))
    spec["size"]["max_decoded_bytes"] = int(profile.get("max_decoded_bytes", spec["size"]["max_decoded_bytes"]))
    if rec.get("naming_pattern"):
        spec["naming"]["pattern"] = rec["naming_pattern"]
    spec["dc_offset"] = {"max_abs": float(profile.get("dc_offset_limit", 0.002))}
    spec["true_peak"] = {"max_dbtp": float(profile.get("true_peak_dbtp", rec.get("peak_dbfs", -1.0)))}
    spec["phase"] = {"min_correlation": float(profile.get("phase_correlation_min", -0.2))}
    spec["profile_id"] = profile.get("id")
    spec["per_asset_type"] = deepcopy(profile.get("per_asset_type") or {})
    channels = rec.get("channels") or {}
    by_folder = spec["channels"]["by_folder"]
    mapping = {
        "sfx": "sfx",
        "bgm": "bgm",
        "dialogue": "dialogue",
        "ambience": "ambience",
        "ui": "ui",
        "foley": "sfx",
        "cinematic": "music",
    }
    for key, folder in mapping.items():
        if key in channels:
            by_folder[folder] = int(channels[key])
    if profile.get("source_spec"):
        overlay = profile["source_spec"]
        spec = _merge(spec, overlay)
    return spec


def load_profile_or_spec(path: str | Path | None = None, preset: str | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    if preset:
        profile = load_preset(preset)
        return profile, profile_to_spec(profile)
    if path:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        if isinstance(raw, dict) and "recommended" in raw:
            profile = import_profile(path)
            return profile, profile_to_spec(profile)
        spec = load_spec(path)
        return spec_to_profile(spec), spec
    profile = load_preset("general")
    return profile, profile_to_spec(profile)


def _merge(base: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    merged = deepcopy(base)
    for key, value in overlay.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _merge(merged[key], value)
        else:
            merged[key] = value
    return merged
