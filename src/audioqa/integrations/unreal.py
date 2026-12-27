"""Unreal project and external source audio discovery."""
from __future__ import annotations

from pathlib import Path

from audioqa.integrations.base import registry
from audioqa.integrations.discover import collect_audio, existing_dirs, unsupported_record
from audioqa.io import is_unsupported_engine_path


class UnrealIntegration:
    name = "unreal"

    def discover_assets(self, project_root: Path) -> list[Path]:
        root = Path(project_root)
        search = existing_dirs(root, ["Content", "SourceAudio", "Audio", "Source"])
        if not search:
            search = [root]
        return collect_audio(search, include_unsupported=True)

    def read_import_settings(self, asset: Path) -> dict:
        asset = Path(asset)
        if is_unsupported_engine_path(asset) or asset.suffix.lower() == ".uasset":
            return unsupported_record(asset)
        return {
            "supported": True,
            "path": str(asset),
            "notes": "External source WAV/FLAC/OGG can be measured. Cooked .uasset packages are unsupported.",
        }

    def apply_import_settings(self, asset: Path, settings: dict) -> None:
        raise NotImplementedError(
            "Unreal plugin write-back is reserved for a later adapter. Source audio is not modified."
        )

    def editor_plugin_interface(self) -> dict:
        return {
            "name": "unreal-plugin",
            "status": "reserved",
            "operations": ["discover_assets", "read_import_settings", "apply_import_settings"],
        }


registry.register(UnrealIntegration())
