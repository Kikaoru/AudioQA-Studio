"""检测结果、资产规格与修复计划的数据结构。"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


SEVERITY_ERROR = "error"
SEVERITY_WARNING = "warning"
SEVERITY_INFO = "info"
SEVERITY_PASS = "pass"

SEVERITY_RANK = {
    SEVERITY_PASS: 0,
    SEVERITY_INFO: 1,
    SEVERITY_WARNING: 2,
    SEVERITY_ERROR: 3,
}


@dataclass
class Finding:
    code: str
    severity: str
    message: str
    file: str | None = None
    metrics: dict[str, Any] = field(default_factory=dict)
    repairable: bool = False
    repair: str | None = None
    metric: str | None = None
    measured: Any = None
    threshold: Any = None
    location: str | None = None
    suggested_repair: str | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        if data.get("suggested_repair") is None:
            data["suggested_repair"] = self.repair
        return data


@dataclass
class FileMetrics:
    path: str
    relative_path: str
    readable: bool
    error: str | None = None
    format: str | None = None
    subtype: str | None = None
    sample_rate: int | None = None
    bit_depth: int | None = None
    channels: int | None = None
    frames: int | None = None
    duration_s: float | None = None
    file_bytes: int | None = None
    decoded_bytes: int | None = None
    peak: float | None = None
    rms: float | None = None
    rms_dbfs: float | None = None
    loudness_lufs: float | None = None
    clipped_fraction: float | None = None
    flat_top_fraction: float | None = None
    silent_frame_fraction: float | None = None
    leading_silence_s: float | None = None
    trailing_silence_s: float | None = None
    longest_internal_silence_s: float | None = None
    noise_floor_dbfs: float | None = None
    snr_db: float | None = None
    spectral_flatness: float | None = None
    spectral_floor_db: float | None = None
    hum_hz: list[int] = field(default_factory=list)
    hum_ratios: dict[str, float] = field(default_factory=dict)
    loop_candidate: bool = False
    loop_seam_jump: float | None = None
    loop_seam_corr: float | None = None
    channel_rms: list[float] = field(default_factory=list)
    sha256: str | None = None
    pcm_sha256: str | None = None
    category: str | None = None
    asset_type: str | None = None
    dc_offset: float | None = None
    dc_offset_dbfs: float | None = None
    true_peak: float | None = None
    true_peak_dbtp: float | None = None
    phase_correlation: float | None = None
    mtime_ns: int | None = None
    unsupported: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class FileResult:
    metrics: FileMetrics
    findings: list[Finding] = field(default_factory=list)
    checks: list[Finding] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "metrics": self.metrics.to_dict(),
            "findings": [item.to_dict() for item in self.findings],
            "checks": [item.to_dict() for item in self.checks],
        }


@dataclass
class RepairAction:
    file: str
    operation: str
    params: dict[str, Any] = field(default_factory=dict)
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class RepairResult:
    file: str
    source: str
    output: str | None
    actions: list[RepairAction]
    written: bool
    skipped_reason: str | None = None
    source_sha256: str | None = None
    output_sha256: str | None = None
    before: dict[str, Any] = field(default_factory=dict)
    after: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "file": self.file,
            "source": self.source,
            "output": self.output,
            "actions": [item.to_dict() for item in self.actions],
            "written": self.written,
            "skipped_reason": self.skipped_reason,
            "source_sha256": self.source_sha256,
            "output_sha256": self.output_sha256,
            "before": self.before,
            "after": self.after,
        }
