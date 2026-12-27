"""音频文件发现、读取与写出。原始文件只读。"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf

from audioqa.dsp import bit_depth_of, ensure_2d, sha256_file, subtype_for_bit_depth

AUDIO_EXTENSIONS = {".wav", ".flac", ".ogg", ".aiff", ".aif", ".w64"}


def discover_audio(root: Path) -> list[Path]:
    root = root.resolve()
    if root.is_file():
        return [root] if root.suffix.lower() in AUDIO_EXTENSIONS else []
    files: list[Path] = []
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.suffix.lower() in AUDIO_EXTENSIONS:
            files.append(path)
    return files


def relative_to_root(path: Path, root: Path) -> str:
    try:
        return str(path.resolve().relative_to(root.resolve())).replace("\\", "/")
    except ValueError:
        return path.name


def probe(path: Path) -> dict:
    info = sf.info(str(path))
    bit_depth = bit_depth_of(info.subtype)
    bytes_per = (bit_depth or 16) / 8.0
    decoded = int(info.frames * info.channels * max(bytes_per, 2))
    return {
        "format": (info.format or path.suffix.lstrip(".")).lower(),
        "subtype": info.subtype,
        "sample_rate": int(info.samplerate),
        "bit_depth": bit_depth,
        "channels": int(info.channels),
        "frames": int(info.frames),
        "duration_s": float(info.duration),
        "file_bytes": int(path.stat().st_size),
        "decoded_bytes": decoded,
        "sha256": sha256_file(path),
    }


def load_audio(path: Path) -> tuple[np.ndarray, int, dict]:
    meta = probe(path)
    samples, rate = sf.read(str(path), dtype="float64", always_2d=True)
    if not np.isfinite(samples).all():
        raise ValueError("样本包含非有限值")
    return ensure_2d(samples), int(rate), meta


def write_audio(path: Path, samples: np.ndarray, rate: int, bit_depth: int = 16) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    audio = ensure_2d(samples)
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    if peak > 1.0:
        audio = audio / peak * 0.999
    subtype = subtype_for_bit_depth(bit_depth)
    tmp = path.with_suffix(path.suffix + ".tmp")
    sf.write(str(tmp), audio, rate, subtype=subtype, format="WAV")
    tmp.replace(path)


def assert_not_overwrite(source: Path, target: Path) -> None:
    if source.resolve() == target.resolve():
        raise RuntimeError("拒绝覆盖原始文件")


def ensure_separate_output(library: Path, output: Path) -> None:
    """拒绝把报告或修复结果写进源库，避免覆盖原始文件。"""
    from audioqa.errors import OutputPathError

    library = library.resolve()
    output = output.resolve()
    if output == library:
        raise OutputPathError("输出目录不能与源库相同")
    try:
        output.relative_to(library)
    except ValueError:
        pass
    else:
        raise OutputPathError("输出目录不能位于源库内部")
    try:
        library.relative_to(output)
    except ValueError:
        return
    raise OutputPathError("源库不能位于输出目录内部")
