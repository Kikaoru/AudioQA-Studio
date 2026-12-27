"""从原 AudioQA 测量与修复算法整理出的 DSP 核心。

保留峰值、RMS、帧能量静音、50/60 Hz 工频候选、重采样、陷波、增益、
归一化、静音裁剪和削波软化等行为，并去掉面向短录音的时长与体积上限，
以便用于游戏音频库的批量扫描。
"""
from __future__ import annotations

import hashlib
import math
from pathlib import Path

import numpy as np
from scipy import signal

SILENCE_FRAME_S = 0.02
SILENCE_RMS = 0.0015
CLIP_LEVEL = 0.999


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def pcm_sha256(samples: np.ndarray, rate: int) -> str:
    quantized = np.clip(np.round(samples * 32767.0), -32768, 32767).astype(np.int16)
    digest = hashlib.sha256()
    digest.update(np.int32(rate).tobytes())
    digest.update(np.int32(samples.shape[1] if samples.ndim == 2 else 1).tobytes())
    digest.update(quantized.tobytes())
    return digest.hexdigest()


def ensure_2d(samples: np.ndarray) -> np.ndarray:
    audio = np.asarray(samples, dtype=np.float64)
    if audio.ndim == 1:
        return audio.reshape(-1, 1)
    return audio


def peak_rms(samples: np.ndarray) -> tuple[float, float]:
    audio = ensure_2d(samples)
    if audio.size == 0:
        return 0.0, 0.0
    peak = float(np.max(np.abs(audio)))
    rms = float(np.sqrt(np.mean(audio ** 2)))
    return peak, rms


def dbfs(value: float) -> float:
    return 20.0 * math.log10(max(value, 1e-12))


def clipped_fraction(samples: np.ndarray, threshold: float = CLIP_LEVEL) -> float:
    audio = ensure_2d(samples)
    if audio.size == 0:
        return 0.0
    return float(np.mean(np.abs(audio) >= threshold))


def flat_top_fraction(samples: np.ndarray, threshold: float = 0.98) -> float:
    """连续贴近满幅的平台比例，用于捕捉硬削波造成的失真。"""
    audio = ensure_2d(samples)
    if len(audio) < 3:
        return 0.0
    mag = np.max(np.abs(audio), axis=1)
    near = mag >= threshold
    run = near[1:] & near[:-1]
    return float(np.mean(run)) if len(run) else 0.0


def frame_rms(samples: np.ndarray, rate: int, frame_s: float = SILENCE_FRAME_S) -> np.ndarray:
    audio = ensure_2d(samples)
    mono = np.max(np.abs(audio), axis=1)
    frame = max(1, int(rate * frame_s))
    values = []
    for i in range(0, len(mono), frame):
        chunk = mono[i:i + frame]
        values.append(float(np.sqrt(np.mean(chunk ** 2))) if len(chunk) else 0.0)
    return np.asarray(values, dtype=np.float64)


def edge_silence(
    samples: np.ndarray,
    rate: int,
    threshold: float = SILENCE_RMS,
) -> tuple[float, float, float, float]:
    """返回前导、尾部、最长内部静音（秒）以及静音帧占比。"""
    rms_frames = frame_rms(samples, rate)
    if rms_frames.size == 0:
        return 0.0, 0.0, 0.0, 1.0
    quiet = rms_frames < threshold
    silent_fraction = float(np.mean(quiet))
    lead = 0
    while lead < len(quiet) and quiet[lead]:
        lead += 1
    trail = 0
    while trail < len(quiet) and quiet[-1 - trail]:
        trail += 1
    longest = 0
    run = 0
    for idx, flag in enumerate(quiet):
        if flag:
            run += 1
        else:
            if idx - run > 0:
                longest = max(longest, run)
            run = 0
    step = SILENCE_FRAME_S
    return lead * step, trail * step, longest * step, silent_fraction


def noise_floor_and_snr(samples: np.ndarray, rate: int) -> tuple[float, float]:
    rms_frames = frame_rms(samples, rate)
    if rms_frames.size == 0:
        return -240.0, 0.0
    ordered = np.sort(rms_frames)
    floor = float(ordered[max(0, int(0.1 * (len(ordered) - 1)))])
    signal_level = float(np.percentile(rms_frames, 90))
    floor_db = dbfs(floor)
    snr = dbfs(signal_level) - floor_db
    return floor_db, float(snr)


def hum_candidates(
    samples: np.ndarray,
    rate: int,
    band_fraction: float = 0.12,
) -> tuple[list[int], dict[str, float]]:
    """沿用原项目的 Welch 功率比，检测 50/60 Hz 工频候选。"""
    audio = ensure_2d(samples)
    if len(audio) < 64:
        return [], {"50": 0.0, "60": 0.0}
    nperseg = min(len(audio), max(256, rate * 2))
    freq, power = signal.welch(audio, fs=rate, nperseg=nperseg, axis=0)
    power = np.mean(power, axis=1)
    band = (freq >= 20) & (freq <= min(4000, rate / 2))
    total = max(float(np.sum(power[band])), 1e-20)
    hums: list[int] = []
    ratios: dict[str, float] = {}
    for hz in (50, 60):
        if hz >= rate / 2:
            ratios[str(hz)] = 0.0
            continue
        ratio = float(np.sum(power[np.abs(freq - hz) <= 1.5]) / total)
        ratios[str(hz)] = ratio
        if ratio >= band_fraction:
            hums.append(hz)
    return hums, ratios


def k_weight_approx(samples: np.ndarray, rate: int) -> np.ndarray:
    """简化的 K 计权：高通 + 高频搁架，用于相对响度比较。"""
    audio = ensure_2d(samples)
    if len(audio) < 16 or rate < 1000:
        return audio
    hp_b, hp_a = signal.butter(2, 60.0 / (rate / 2), btype="highpass")
    shelf_hz = min(1500.0, rate / 2 * 0.45)
    shelf_b, shelf_a = signal.butter(1, shelf_hz / (rate / 2), btype="highpass")
    filtered = signal.lfilter(hp_b, hp_a, audio, axis=0)
    high = signal.lfilter(shelf_b, shelf_a, filtered, axis=0)
    return filtered + 0.5 * high


def integrated_loudness_lufs(samples: np.ndarray, rate: int) -> float:
    weighted = k_weight_approx(samples, rate)
    mean_square = float(np.mean(weighted ** 2))
    return -0.691 + 10.0 * math.log10(max(mean_square, 1e-12))


def spectral_floor_db(samples: np.ndarray, rate: int) -> float:
    audio = ensure_2d(samples)
    if len(audio) < 64:
        return -240.0
    nperseg = min(len(audio), max(256, rate // 2))
    _freq, power = signal.welch(np.mean(audio, axis=1), fs=rate, nperseg=nperseg)
    db = 10.0 * np.log10(np.maximum(power, 1e-20))
    return float(np.percentile(db, 25))


def spectral_flatness(samples: np.ndarray, rate: int) -> float:
    audio = ensure_2d(samples)
    if len(audio) < 64:
        return 0.0
    nperseg = min(len(audio), max(256, rate // 2))
    _freq, power = signal.welch(np.mean(audio, axis=1), fs=rate, nperseg=nperseg)
    power = np.maximum(power, 1e-20)
    geo = float(np.exp(np.mean(np.log(power))))
    arith = float(np.mean(power))
    return geo / max(arith, 1e-20)


def loop_seam_metrics(samples: np.ndarray, rate: int, window_ms: float = 40.0) -> tuple[float, float]:
    """循环接缝：首尾样本跳变，以及斜率连续性（1 为连续）。"""
    audio = ensure_2d(samples)
    if len(audio) < 8:
        return 0.0, 1.0
    jump = float(np.max(np.abs(audio[0] - audio[-1])))
    slope_end = audio[-1] - audio[-2]
    slope_start = audio[1] - audio[0]
    slope_jump = float(np.max(np.abs(slope_start - slope_end)))
    continuity = 1.0 / (1.0 + jump * 8.0 + slope_jump * 4.0)
    return jump, float(continuity)


def dc_offset(samples: np.ndarray) -> tuple[float, float]:
    """返回各声道直流偏移绝对值的最大值，以及对应的 dBFS。"""
    audio = ensure_2d(samples)
    if audio.size == 0:
        return 0.0, -240.0
    offsets = [abs(float(np.mean(audio[:, ch]))) for ch in range(audio.shape[1])]
    value = max(offsets) if offsets else 0.0
    return value, dbfs(value)


def remove_dc(samples: np.ndarray) -> np.ndarray:
    audio = np.array(ensure_2d(samples), dtype=np.float64, copy=True)
    if audio.size == 0:
        return audio
    audio -= np.mean(audio, axis=0, keepdims=True)
    return audio


def true_peak(samples: np.ndarray, oversample: int = 4) -> float:
    """4 倍过采样后的真峰值，用于估计采样点之间的峰值。"""
    audio = ensure_2d(samples)
    if audio.size == 0:
        return 0.0
    if len(audio) < 8:
        return float(np.max(np.abs(audio)))
    up = signal.resample_poly(audio, oversample, 1, axis=0)
    return float(np.max(np.abs(up)))


def phase_correlation(samples: np.ndarray) -> float | None:
    """立体声相位相关。单声道返回 None。1 为同相，-1 为反相。"""
    audio = ensure_2d(samples)
    if audio.shape[1] < 2 or len(audio) < 8:
        return None
    left = audio[:, 0]
    right = audio[:, 1]
    if float(np.std(left)) < 1e-12 or float(np.std(right)) < 1e-12:
        return 0.0
    value = float(np.corrcoef(left, right)[0, 1])
    if not math.isfinite(value):
        return 0.0
    return value


def fade_in_out(samples: np.ndarray, rate: int, fade_in_ms: float = 8.0, fade_out_ms: float = 12.0) -> np.ndarray:
    audio = np.array(ensure_2d(samples), dtype=np.float64, copy=True)
    n = len(audio)
    if n < 4:
        return audio
    fade_in = min(n // 3, max(1, int(rate * fade_in_ms / 1000.0)))
    fade_out = min(n // 3, max(1, int(rate * fade_out_ms / 1000.0)))
    if fade_in > 1:
        audio[:fade_in] *= np.linspace(0.0, 1.0, fade_in)[:, None]
    if fade_out > 1:
        audio[-fade_out:] *= np.linspace(1.0, 0.0, fade_out)[:, None]
    return audio


def spectrum_magnitude(samples: np.ndarray, rate: int, n_fft: int = 2048) -> tuple[np.ndarray, np.ndarray]:
    audio = ensure_2d(samples)
    mono = np.mean(audio, axis=1) if audio.size else np.zeros(0)
    if mono.size == 0:
        return np.zeros(0), np.zeros(0)
    n_fft = min(n_fft, max(64, int(2 ** math.floor(math.log2(max(64, mono.size))))))
    window = np.hanning(min(n_fft, mono.size))
    frame = mono[: len(window)] * window
    spec = np.fft.rfft(frame, n=n_fft)
    freq = np.fft.rfftfreq(n_fft, 1.0 / rate)
    mag = np.abs(spec)
    return freq, mag


def channel_rms(samples: np.ndarray) -> list[float]:
    audio = ensure_2d(samples)
    return [float(np.sqrt(np.mean(audio[:, ch] ** 2))) for ch in range(audio.shape[1])]


def resample(samples: np.ndarray, source_rate: int, target_rate: int) -> np.ndarray:
    audio = ensure_2d(samples)
    if source_rate == target_rate:
        return audio
    divisor = math.gcd(source_rate, target_rate)
    return signal.resample_poly(audio, target_rate // divisor, source_rate // divisor, axis=0)


def apply_gain(samples: np.ndarray, gain_db: float, peak_ceiling: float = 0.99) -> np.ndarray:
    audio = ensure_2d(samples) * (10 ** (gain_db / 20.0))
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    if peak > peak_ceiling:
        audio = audio * (peak_ceiling / peak)
    return audio


def normalize_peak(samples: np.ndarray, target_peak: float) -> np.ndarray:
    audio = ensure_2d(samples)
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    if peak < 1e-6:
        raise ValueError("无法对接近静音的音频做峰值归一化")
    return audio * (target_peak / peak)


def normalize_loudness(
    samples: np.ndarray,
    rate: int,
    target_lufs: float,
    peak_dbfs: float = -1.0,
) -> np.ndarray:
    audio = ensure_2d(samples)
    current = integrated_loudness_lufs(audio, rate)
    gain_db = target_lufs - current
    audio = audio * (10 ** (gain_db / 20.0))
    ceiling = 10 ** (peak_dbfs / 20.0)
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    if peak > ceiling:
        audio = audio * (ceiling / peak)
    return audio


def notch_hum(samples: np.ndarray, rate: int, hz: float) -> np.ndarray:
    audio = ensure_2d(samples)
    if hz not in (50.0, 60.0) and int(hz) not in (50, 60):
        raise ValueError("仅支持 50/60 Hz 陷波")
    if len(audio) < 64:
        raise ValueError("样本过少，无法做陷波")
    b, a = signal.iirnotch(float(hz), Q=30, fs=rate)
    return signal.filtfilt(b, a, audio, axis=0)


def reduce_noise(samples: np.ndarray, rate: int, strength: float = 0.6) -> np.ndarray:
    """用最安静帧估计噪声谱，做保守的谱门限衰减。"""
    audio = ensure_2d(samples)
    if len(audio) < rate // 10:
        return audio
    n_fft = 1024 if rate >= 22050 else 512
    hop = n_fft // 4
    window = np.hanning(n_fft)
    mono = np.mean(audio, axis=1)
    frames = []
    energies = []
    for start in range(0, max(1, len(mono) - n_fft), hop):
        frame = mono[start:start + n_fft]
        if len(frame) < n_fft:
            break
        spec = np.fft.rfft(frame * window)
        frames.append(spec)
        energies.append(float(np.mean(np.abs(frame) ** 2)))
    if len(frames) < 4:
        return audio
    energies_arr = np.asarray(energies)
    quiet_idx = np.argsort(energies_arr)[: max(1, len(energies_arr) // 8)]
    noise_mag = np.median(np.abs(np.stack([frames[i] for i in quiet_idx], axis=0)), axis=0)
    out = np.zeros_like(audio)
    weight = np.zeros(len(audio))
    for ch in range(audio.shape[1]):
        for start in range(0, max(1, len(audio) - n_fft), hop):
            frame = audio[start:start + n_fft, ch]
            if len(frame) < n_fft:
                break
            spec = np.fft.rfft(frame * window)
            mag = np.abs(spec)
            gain = np.clip(1.0 - strength * (noise_mag / np.maximum(mag, 1e-12)), 0.15, 1.0)
            restored = np.fft.irfft(spec * gain, n=n_fft)
            out[start:start + n_fft, ch] += restored * window
            if ch == 0:
                weight[start:start + n_fft] += window ** 2
    weight = np.maximum(weight, 1e-8)
    out = out / weight[:, None]
    # 保留未被覆盖的边缘样本
    uncovered = weight < 1e-6
    out[uncovered] = audio[uncovered]
    peak = float(np.max(np.abs(out))) if out.size else 0.0
    if peak > 0.99:
        out *= 0.99 / peak
    return out


def trim_silence(samples: np.ndarray, rate: int, *, internal: bool, threshold: float = SILENCE_RMS) -> np.ndarray:
    audio = ensure_2d(samples)
    mono = np.max(np.abs(audio), axis=1)
    frame = max(1, int(rate * SILENCE_FRAME_S))
    quiet = []
    for i in range(0, len(mono), frame):
        chunk = mono[i:i + frame]
        quiet.append(float(np.sqrt(np.mean(chunk ** 2))) < threshold)
    if not quiet or all(quiet):
        raise ValueError("没有可裁剪的静音：整段接近静音或没有安静边缘")
    pad = max(1, int(0.05 * rate))
    lead = 0
    while lead < len(quiet) and quiet[lead]:
        lead += 1
    trail = 0
    while trail < len(quiet) and quiet[-1 - trail]:
        trail += 1
    start = max(0, lead * frame - pad)
    end = len(audio) - max(0, trail * frame - pad)
    if end <= start:
        raise ValueError("静音裁剪会删掉整段音频")
    kept = audio[start:end]
    if internal:
        mono_k = np.max(np.abs(kept), axis=1)
        quiet_k = []
        for i in range(0, len(mono_k), frame):
            chunk = mono_k[i:i + frame]
            quiet_k.append(float(np.sqrt(np.mean(chunk ** 2))) < threshold)
        min_run = max(1, int(0.45 / SILENCE_FRAME_S))
        keep_frames = max(1, int(0.12 / SILENCE_FRAME_S))
        pieces = []
        i = 0
        n = len(quiet_k)
        while i < n:
            if not quiet_k[i]:
                j = i + 1
                while j < n and not quiet_k[j]:
                    j += 1
                pieces.append(kept[i * frame:min(len(kept), j * frame)])
                i = j
                continue
            j = i + 1
            while j < n and quiet_k[j]:
                j += 1
            run = j - i
            span = kept[i * frame:min(len(kept), j * frame)]
            if run >= min_run and len(span) > keep_frames * frame:
                pieces.append(span[: keep_frames * frame])
            else:
                pieces.append(span)
            i = j
        if pieces:
            kept = np.concatenate(pieces, axis=0)
    removed = len(audio) - len(kept)
    if removed < int(0.04 * rate):
        raise ValueError("没有足够的前导、尾部或内部静音可裁剪")
    if len(kept) < 1:
        raise ValueError("静音裁剪结果为空")
    return kept


def soften_clipped(samples: np.ndarray) -> np.ndarray:
    """圆滑削波平台。无法还原原始峰值。"""
    out = np.array(ensure_2d(samples), dtype=np.float64, copy=True)
    changed = False
    for ch in range(out.shape[1]):
        x = out[:, ch]
        clipped = np.abs(x) >= 0.98
        if not np.any(clipped):
            continue
        changed = True
        i = 0
        n = len(x)
        while i < n:
            if not clipped[i]:
                i += 1
                continue
            j = i + 1
            while j < n and clipped[j]:
                j += 1
            left = x[i - 1] if i > 0 else 0.0
            right = x[j] if j < n else 0.0
            width = j - i
            sign = 1.0 if x[i] >= 0 else -1.0
            for k in range(width):
                t = (k + 1) / (width + 1)
                ease = 0.5 - 0.5 * math.cos(math.pi * t)
                neighbor = left if k < width / 2 else right
                shaped = sign * (0.92 + 0.06 * math.sin(math.pi * t))
                x[i + k] = 0.65 * shaped + 0.35 * (neighbor * (1 - ease) + shaped * ease)
            i = j
        peak = float(np.max(np.abs(x)))
        if peak > 0.98:
            x *= 0.98 / peak
        out[:, ch] = x
    if not changed:
        raise ValueError("没有可软化的削波样本")
    return out


def convert_channels(samples: np.ndarray, target_channels: int) -> np.ndarray:
    audio = ensure_2d(samples)
    current = audio.shape[1]
    if current == target_channels:
        return audio
    if target_channels == 1:
        return np.mean(audio, axis=1, keepdims=True)
    if current == 1 and target_channels == 2:
        return np.repeat(audio, 2, axis=1)
    if current > target_channels:
        return audio[:, :target_channels]
    pad = np.repeat(audio[:, -1:], target_channels - current, axis=1)
    return np.concatenate([audio, pad], axis=1)


def fix_loop_seam(samples: np.ndarray, rate: int, crossfade_ms: float = 30.0) -> np.ndarray:
    """把尾部叠入开头并缩短一个交叉淡化长度，使循环接点连续。"""
    audio = ensure_2d(samples)
    fade = max(4, int(rate * crossfade_ms / 1000.0))
    if len(audio) <= fade * 3:
        raise ValueError("音频过短，无法做循环接缝交叉淡化")
    fade_in = np.linspace(0.0, 1.0, fade)[:, None]
    fade_out = 1.0 - fade_in
    head = audio[:fade]
    tail = audio[-fade:]
    out = audio[:-fade].copy()
    out[:fade] = tail * fade_out + head * fade_in
    return out


def bit_depth_of(subtype: str | None) -> int | None:
    if not subtype:
        return None
    mapping = {
        "PCM_S8": 8,
        "PCM_U8": 8,
        "PCM_16": 16,
        "PCM_24": 24,
        "PCM_32": 32,
        "FLOAT": 32,
        "DOUBLE": 64,
        "ULAW": 8,
        "ALAW": 8,
        "MPEG_LAYER_III": 16,
        "VORBIS": 16,
        "OPUS": 16,
    }
    if subtype in mapping:
        return mapping[subtype]
    if subtype.startswith("PCM_"):
        digits = "".join(ch for ch in subtype if ch.isdigit())
        return int(digits) if digits else None
    return None


def subtype_for_bit_depth(bit_depth: int) -> str:
    if bit_depth <= 16:
        return "PCM_16"
    if bit_depth <= 24:
        return "PCM_24"
    return "PCM_32"
