"""Unity project audio discovery. Editor plugin hooks are reserved."""
from __future__ import annotations

from pathlib import Path

from audioqa.integrations.base import registry
from audioqa.integrations.discover import collect_audio, existing_dirs, unsupported_record
from audioqa.io import is_unsupported_engine_path


class UnityIntegration:
    name = "unity"

    def discover_assets(self, project_root: Path) -> list[Path]:
        root = Path(project_root)
        search = existing_dirs(root, ["Assets"]) or [root]
        files = collect_audio(search, include_unsupported=True)
        return [path for path in files if "Library" not in path.parts]

    def read_import_settings(self, asset: Path) -> dict:
        asset = Path(asset)
        if is_unsupported_engine_path(asset):
            return unsupported_record(asset)
        meta = Path(str(asset) + ".meta")
        settings = {"supported": True, "path": str(asset), "meta": None}
        if meta.exists():
            text = meta.read_text(encoding="utf-8", errors="replace")
            settings["meta"] = str(meta)
            settings["force_to_mono"] = "forceToMono: 1" in text
            settings["raw_meta_present"] = True
        return settings

    def apply_import_settings(self, asset: Path, settings: dict) -> None:
        raise NotImplementedError(
            "Unity Editor plugin write-back is reserved for a later adapter. "
            "Source audio is not modified."
        )

    def editor_plugin_interface(self) -> dict:
        return {
            "name": "unity-editor-plugin",
            "status": "reserved",
            "operations": ["discover_assets", "read_import_settings", "apply_import_settings"],
        }


registry.register(UnityIntegration())
