"""In-memory and on-disk asset library with search, sort, filter, and change detection."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable

from audioqa.assets.classify import ASSET_TYPES, classify_asset
from audioqa.io import discover_audio, is_unsupported_engine_path, probe, relative_to_root
from audioqa.storage.db import ProjectStore


@dataclass
class AssetRecord:
    relative_path: str
    abs_path: str
    size: int | None = None
    mtime_ns: int | None = None
    sha256: str | None = None
    asset_type: str = "SFX"
    suggested_type: str = "SFX"
    suggestion_reason: str = "default"
    manual: bool = False
    format: str | None = None
    sample_rate: int | None = None
    bit_depth: int | None = None
    channels: int | None = None
    duration_s: float | None = None
    loudness_lufs: float | None = None
    peak: float | None = None
    status: str = "pending"
    changed: bool = False
    unsupported: bool = False
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ImportStats:
    imported: int = 0
    unchanged: int = 0
    changed: int = 0
    added: int = 0
    removed: int = 0
    unsupported: int = 0
    failed: int = 0
    files: list[str] = field(default_factory=list)


class AssetLibrary:
    def __init__(self, root: Path, store: ProjectStore | None = None) -> None:
        self.root = Path(root).resolve()
        self.store = store
        self.records: dict[str, AssetRecord] = {}

    def import_path(self, path: Path | None = None, *, recursive: bool = True) -> ImportStats:
        target = Path(path).resolve() if path is not None else self.root
        if target.is_file():
            files = [target]
            root = target.parent
        else:
            files = discover_audio(target, include_unsupported=True) if recursive else [
                item for item in sorted(target.iterdir())
                if item.is_file()
            ]
            root = target
        previous = dict(self.records)
        if self.store:
            for row in self.store.list_assets():
                previous.setdefault(row["relative_path"], _record_from_row(row))
        stats = ImportStats()
        seen: set[str] = set()
        for file_path in files:
            relative = relative_to_root(file_path, root if root.is_dir() else file_path.parent)
            seen.add(relative)
            record = self._build_record(file_path, relative, previous.get(relative))
            self.records[relative] = record
            stats.files.append(relative)
            stats.imported += 1
            if record.unsupported:
                stats.unsupported += 1
            elif record.error:
                stats.failed += 1
            elif relative not in previous:
                stats.added += 1
            elif record.changed:
                stats.changed += 1
            else:
                stats.unchanged += 1
            if self.store:
                self.store.upsert_asset(_row_from_record(record))
        if self.store:
            stats.removed = self.store.delete_missing(seen)
        for missing in set(self.records) - seen:
            self.records.pop(missing, None)
            stats.removed += 1
        return stats

    def fingerprint_changed(self, relative_path: str) -> bool:
        record = self.records.get(relative_path)
        if record is None:
            return True
        path = Path(record.abs_path)
        if not path.exists():
            return True
        stat = path.stat()
        return stat.st_size != record.size or int(stat.st_mtime_ns) != record.mtime_ns

    def changed_files(self) -> list[str]:
        pending = [path for path, record in self.records.items() if record.changed]
        live = [path for path in self.records if self.fingerprint_changed(path)]
        return sorted(set(pending) | set(live))

    def set_asset_type(self, relative_path: str, asset_type: str) -> AssetRecord:
        if asset_type not in ASSET_TYPES:
            raise ValueError(f"Unknown asset type: {asset_type}")
        record = self.records[relative_path]
        record.asset_type = asset_type
        record.manual = True
        if self.store:
            self.store.upsert_asset(_row_from_record(record))
        return record

    def apply_suggestions(self, overwrite_manual: bool = False) -> int:
        changed = 0
        for record in self.records.values():
            if record.manual and not overwrite_manual:
                continue
            info = classify_asset(record.relative_path)
            if record.asset_type != info["asset_type"] or not record.manual:
                record.asset_type = info["asset_type"]
                record.suggested_type = info["suggested_type"]
                record.suggestion_reason = info["suggestion_reason"]
                record.manual = False
                changed += 1
                if self.store:
                    self.store.upsert_asset(_row_from_record(record))
        return changed

    def query(
        self,
        *,
        text: str = "",
        asset_type: str | None = None,
        status: str | None = None,
        sort_by: str = "relative_path",
        descending: bool = False,
    ) -> list[AssetRecord]:
        items = list(self.records.values())
        needle = text.lower().strip()
        if needle:
            items = [
                item for item in items
                if needle in item.relative_path.lower()
                or needle in (item.asset_type or "").lower()
                or needle in (item.format or "").lower()
            ]
        if asset_type:
            items = [item for item in items if item.asset_type == asset_type]
        if status:
            items = [item for item in items if item.status == status]
        key = sort_by if sort_by in AssetRecord.__dataclass_fields__ else "relative_path"
        items.sort(key=lambda item: (_sort_value(getattr(item, key)), item.relative_path), reverse=descending)
        return items

    def update_from_metrics(self, relative_path: str, metrics: dict[str, Any], status: str) -> None:
        record = self.records.get(relative_path)
        if record is None:
            return
        record.format = metrics.get("format") or record.format
        record.sample_rate = metrics.get("sample_rate")
        record.bit_depth = metrics.get("bit_depth")
        record.channels = metrics.get("channels")
        record.duration_s = metrics.get("duration_s")
        record.loudness_lufs = metrics.get("loudness_lufs")
        record.peak = metrics.get("peak")
        record.sha256 = metrics.get("sha256") or record.sha256
        record.status = status
        record.changed = False
        if metrics.get("asset_type") and not record.manual:
            record.asset_type = metrics["asset_type"]
        if self.store:
            self.store.upsert_asset(_row_from_record(record))

    def save_project(self, extra: dict[str, Any] | None = None) -> None:
        if not self.store:
            return
        self.store.set_meta("library_root", str(self.root))
        if extra:
            for key, value in extra.items():
                self.store.set_meta(key, value)

    def _build_record(
        self,
        path: Path,
        relative: str,
        previous: AssetRecord | None,
    ) -> AssetRecord:
        stat = path.stat()
        info = classify_asset(relative, previous.asset_type if previous and previous.manual else None)
        record = AssetRecord(
            relative_path=relative,
            abs_path=str(path.resolve()),
            size=int(stat.st_size),
            mtime_ns=int(stat.st_mtime_ns),
            asset_type=info["asset_type"] if not (previous and previous.manual) else previous.asset_type,
            suggested_type=info["suggested_type"],
            suggestion_reason=info["suggestion_reason"],
            manual=bool(previous.manual) if previous else False,
        )
        if previous and previous.manual:
            record.asset_type = previous.asset_type
        if is_unsupported_engine_path(path):
            record.unsupported = True
            record.status = "unsupported"
            record.error = f"Unsupported engine format: {path.suffix}"
            return record
        unchanged = (
            previous is not None
            and previous.size == record.size
            and previous.mtime_ns == record.mtime_ns
        )
        if unchanged and previous is not None:
            record.sha256 = previous.sha256
            record.format = previous.format
            record.sample_rate = previous.sample_rate
            record.bit_depth = previous.bit_depth
            record.channels = previous.channels
            record.duration_s = previous.duration_s
            record.loudness_lufs = previous.loudness_lufs
            record.peak = previous.peak
            record.status = previous.status
            record.changed = False
            return record
        record.changed = previous is not None
        try:
            meta = probe(path)
            record.sha256 = meta.get("sha256")
            record.format = meta.get("format")
            record.sample_rate = meta.get("sample_rate")
            record.bit_depth = meta.get("bit_depth")
            record.channels = meta.get("channels")
            record.duration_s = meta.get("duration_s")
            record.status = previous.status if previous and previous.status != "pending" else "pending"
        except Exception as error:
            record.status = "unreadable"
            record.error = str(error)
        return record


def open_project(root: Path, store_path: Path | None = None) -> AssetLibrary:
    root = Path(root).resolve()
    db_path = store_path or (root.parent / f".audioqa_{root.name}.sqlite")
    store = ProjectStore(db_path)
    library = AssetLibrary(root, store)
    library.import_path(root)
    library.save_project()
    return library


def _sort_value(value: Any) -> tuple[int, Any]:
    if value is None:
        return (1, "")
    if isinstance(value, str):
        return (0, value.lower())
    return (0, value)


def _record_from_row(row: dict[str, Any]) -> AssetRecord:
    return AssetRecord(
        relative_path=row["relative_path"],
        abs_path=row["abs_path"],
        size=row.get("size"),
        mtime_ns=row.get("mtime_ns"),
        sha256=row.get("sha256"),
        asset_type=row.get("asset_type") or "SFX",
        suggested_type=row.get("suggested_type") or "SFX",
        suggestion_reason=row.get("suggestion_reason") or "default",
        manual=bool(row.get("manual")),
        format=row.get("format"),
        sample_rate=row.get("sample_rate"),
        bit_depth=row.get("bit_depth"),
        channels=row.get("channels"),
        duration_s=row.get("duration_s"),
        loudness_lufs=row.get("loudness_lufs"),
        peak=row.get("peak"),
        status=row.get("status") or "pending",
    )


def _row_from_record(record: AssetRecord) -> dict[str, Any]:
    data = record.to_dict()
    data["manual"] = 1 if record.manual else 0
    return data
