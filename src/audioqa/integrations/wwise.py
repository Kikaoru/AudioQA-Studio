"""Wwise original WAV discovery. Converted banks are unsupported."""
from __future__ import annotations

from pathlib import Path

from audioqa.integrations.base import registry
from audioqa.integrations.discover import collect_audio, existing_dirs, unsupported_record
from audioqa.io import is_unsupported_engine_path


class WwiseIntegration:
    name = "wwise"

    def discover_assets(self, project_root: Path) -> list[Path]:
        root = Path(project_root)
        search = existing_dirs(root, ["Originals", "Originals/SFX", "Originals/Voices"])
        if not search:
            search = [root]
        files = collect_audio(search, include_unsupported=True)
        generated = root / ".cache"
        return [path for path in files if generated not in path.parents]

    def read_import_settings(self, asset: Path) -> dict:
        asset = Path(asset)
        if is_unsupported_engine_path(asset) or asset.suffix.lower() in {".wem", ".bnk", ".pck"}:
            return unsupported_record(asset)
        return {"supported": True, "path": str(asset), "source": "originals"}

    def apply_import_settings(self, asset: Path, settings: dict) -> None:
        raise NotImplementedError(
            "WAAPI write-back is reserved for a later adapter. Original audio is not modified."
        )

    def editor_plugin_interface(self) -> dict:
        return {
            "name": "waapi",
            "status": "reserved",
            "operations": ["discover_assets", "read_import_settings", "apply_import_settings"],
        }


registry.register(WwiseIntegration())
