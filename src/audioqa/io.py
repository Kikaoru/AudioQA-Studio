"""音频文件发现、读取与写出。原始文件只读。"""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

from audioqa.dsp import bit_depth_of, ensure_2d, sha256_file, subtype_for_bit_depth

AUDIO_EXTENSIONS = {
    ".wav", ".flac", ".ogg", ".oga", ".aiff", ".aif", ".w64",
    ".mp3", ".opus", ".caf", ".au", ".snd",
}
FFMPEG_EXTENSIONS = {".mp3", ".m4a", ".aac", ".wma", ".opus", ".mp4", ".webm"}
UNSUPPORTED_ENGINE_EXTENSIONS = {
    ".uasset", ".umap", ".bnk", ".pck", ".wem", ".bank", ".fsb", ".fev",
    ".assets", ".resource",
}


def ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None


def is_audio_path(path: Path) -> bool:
    suffix = path.suffix.lower()
    return suffix in AUDIO_EXTENSIONS or suffix in FFMPEG_EXTENSIONS


def is_unsupported_engine_path(path: Path) -> bool:
    return path.suffix.lower() in UNSUPPORTED_ENGINE_EXTENSIONS


def discover_audio(root: Path, *, include_unsupported: bool = False) -> list[Path]:
    root = root.resolve()
    if root.is_file():
        if is_audio_path(root) or (include_unsupported and is_unsupported_engine_path(root)):
            return [root]
        return []
    files: list[Path] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if is_audio_path(path) or (include_unsupported and is_unsupported_engine_path(path)):
            files.append(path)
    return files


def _decode_with_ffmpeg(path: Path) -> tuple[np.ndarray, int, dict]:
    if not ffmpeg_available():
        raise RuntimeError("需要 FFmpeg 才能解码该格式")
    with tempfile.TemporaryDirectory(prefix="audioqa-ff-") as tmp:
        wav = Path(tmp) / "decoded.wav"
        cmd = [
            "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
            "-i", str(path), "-acodec", "pcm_f32le", str(wav),
        ]
        completed = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if completed.returncode != 0 or not wav.exists():
            detail = (completed.stderr or completed.stdout or "ffmpeg decode failed").strip()
            raise RuntimeError(detail)
        samples, rate = sf.read(str(wav), dtype="float64", always_2d=True)
        info = sf.info(str(wav))
        meta = {
            "format": path.suffix.lstrip(".").lower(),
            "subtype": "decoded",
            "sample_rate": int(rate),
            "bit_depth": 32,
            "channels": int(info.channels),
            "frames": int(info.frames),
            "duration_s": float(info.duration),
            "file_bytes": int(path.stat().st_size),
            "decoded_bytes": int(info.frames * info.channels * 4),
            "sha256": sha256_file(path),
        }
        return ensure_2d(samples), int(rate), meta


def relative_to_root(path: Path, root: Path) -> str:
    try:
        return str(path.resolve().relative_to(root.resolve())).replace("\\", "/")
    except ValueError:
        return path.name


def probe(path: Path) -> dict:
    try:
        info = sf.info(str(path))
    except Exception:
        if path.suffix.lower() in FFMPEG_EXTENSIONS or path.suffix.lower() in AUDIO_EXTENSIONS:
            _samples, _rate, meta = _decode_with_ffmpeg(path)
            return meta
        raise
    bit_depth = bit_depth_of(info.subtype)
    bytes_per = (bit_depth or 16) / 8.0
    decoded = int(info.frames * info.channels * max(bytes_per, 2))
    fmt = (info.format or path.suffix.lstrip(".")).lower()
    if path.suffix.lower() == ".mp3":
        fmt = "mp3"
    return {
        "format": fmt,
        "subtype": info.subtype,
        "sample_rate": int(info.samplerate),
        "bit_depth": bit_depth,
        "channels": int(info.channels),
        "frames": int(info.frames),
        "duration_s": float(info.duration),
        "file_bytes": int(path.stat().st_size),
        "decoded_bytes": decoded,
        "sha256": sha256_file(path),
        "mtime_ns": int(path.stat().st_mtime_ns),
    }


def load_audio(path: Path) -> tuple[np.ndarray, int, dict]:
    try:
        meta = probe(path)
        samples, rate = sf.read(str(path), dtype="float64", always_2d=True)
    except Exception:
        samples, rate, meta = _decode_with_ffmpeg(path)
    if not np.isfinite(samples).all():
        raise ValueError("样本包含非有限值")
    return ensure_2d(samples), int(rate), meta


def iter_audio_chunks(path: Path, chunk_frames: int = 65536):
    """按块读取音频，供大文件测量使用。"""
    try:
        with sf.SoundFile(str(path)) as handle:
            rate = int(handle.samplerate)
            while True:
                block = handle.read(chunk_frames, dtype="float64", always_2d=True)
                if block.size == 0:
                    break
                yield ensure_2d(block), rate
        return
    except Exception:
        samples, rate, _meta = load_audio(path)
        for start in range(0, len(samples), chunk_frames):
            yield samples[start:start + chunk_frames], rate


def write_audio(
    path: Path,
    samples: np.ndarray,
    rate: int,
    bit_depth: int = 16,
    fmt: str | None = None,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    audio = ensure_2d(samples)
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    if peak > 1.0:
        audio = audio / peak * 0.999
    subtype = subtype_for_bit_depth(bit_depth)
    suffix = path.suffix.lower()
    container = (fmt or suffix.lstrip(".") or "wav").lower()
    format_map = {
        "wav": "WAV",
        "flac": "FLAC",
        "ogg": "OGG",
        "aiff": "AIFF",
        "aif": "AIFF",
    }
    sf_format = format_map.get(container, "WAV")
    if sf_format == "OGG":
        subtype = "VORBIS"
    elif sf_format == "FLAC":
        subtype = "PCM_24" if bit_depth >= 24 else "PCM_16"
    tmp = path.with_suffix(path.suffix + ".tmp")
    sf.write(str(tmp), audio, rate, subtype=subtype, format=sf_format)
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
