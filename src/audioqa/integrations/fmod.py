"""FMOD Studio source audio discovery. Banks are unsupported."""
from __future__ import annotations

from pathlib import Path

from audioqa.integrations.base import registry
from audioqa.integrations.discover import collect_audio, existing_dirs, unsupported_record
from audioqa.io import is_unsupported_engine_path


class FmodIntegration:
    name = "fmod"

    def discover_assets(self, project_root: Path) -> list[Path]:
        root = Path(project_root)
        search = existing_dirs(root, ["Assets", "audio", "Audio"])
        if (root / "Metadata").is_dir() and (root / "Assets").is_dir():
            search = [root / "Assets"]
        if not search:
            search = [root]
        return collect_audio(search, include_unsupported=True)

    def read_import_settings(self, asset: Path) -> dict:
        asset = Path(asset)
        if is_unsupported_engine_path(asset) or asset.suffix.lower() in {".bank", ".fsb", ".fev"}:
            return unsupported_record(asset)
        return {"supported": True, "path": str(asset)}

    def apply_import_settings(self, asset: Path, settings: dict) -> None:
        raise NotImplementedError(
            "FMOD Studio API write-back is reserved for a later adapter. Source audio is not modified."
        )

    def editor_plugin_interface(self) -> dict:
        return {
            "name": "fmod-studio-api",
            "status": "reserved",
            "operations": ["discover_assets", "read_import_settings", "apply_import_settings"],
        }


registry.register(FmodIntegration())
