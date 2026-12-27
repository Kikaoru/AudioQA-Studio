"""生成可复现的演示音频库，覆盖主要检测项。"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf

SEED = 20261227


def _tone(rate: int, duration: float, freq: float, amp: float = 0.2) -> np.ndarray:
    t = np.arange(int(rate * duration)) / rate
    return (amp * np.sin(2 * np.pi * freq * t)).astype(np.float64)


def _write(path: Path, audio: np.ndarray, rate: int, subtype: str = "PCM_16") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, audio, rate, subtype=subtype)


def write_demo_library(root: Path) -> Path:
    rng = np.random.default_rng(SEED)
    root.mkdir(parents=True, exist_ok=True)

    clean = _tone(48000, 0.6, 440, 0.18)
    _write(root / "sfx" / "clean_hit.wav", clean, 48000)

    quiet = _tone(48000, 0.6, 440, 0.01)
    _write(root / "sfx" / "quiet_hit.wav", quiet, 48000)

    clipped = np.clip(_tone(48000, 0.6, 330, 0.9) * 3.0, -1.0, 1.0)
    _write(root / "sfx" / "clipped_hit.wav", clipped, 48000)

    rate_mismatch = _tone(22050, 0.6, 440, 0.18)
    _write(root / "sfx" / "rate_22050.wav", rate_mismatch, 22050)

    _write(root / "sfx" / "depth_24.wav", clean, 48000, subtype="PCM_24")

    stereo = np.column_stack([clean, clean * 0.9])
    _write(root / "sfx" / "stereo_sfx.wav", stereo, 48000)

    hum = clean + 0.12 * np.sin(2 * np.pi * 50 * np.arange(len(clean)) / 48000)
    _write(root / "sfx" / "hum_50.wav", hum, 48000)

    noise = clean + rng.normal(0.0, 0.05, size=clean.shape)
    _write(root / "sfx" / "noisy_hit.wav", noise, 48000)

    _write(root / "sfx" / "bad name.wav", clean, 48000)

    silence = np.concatenate([np.zeros(int(0.4 * 48000)), clean, np.zeros(int(0.4 * 48000))])
    _write(root / "sfx" / "padded_hit.wav", silence, 48000)

    loop_ok_t = np.arange(int(48000 * 1.0)) / 48000
    # 440 Hz 在 1 秒内正好 440 个周期，首尾连续。
    loop_ok = 0.18 * np.sin(2 * np.pi * 440 * loop_ok_t)
    stereo_loop = np.column_stack([loop_ok, loop_ok])
    _write(root / "music" / "loop_ok.wav", stereo_loop, 48000)

    loop_bad = stereo_loop.copy()
    loop_bad[-1] = 0.9
    loop_bad[0] = -0.9
    _write(root / "music" / "loop_bad.wav", loop_bad, 48000)

    _write(root / "sfx" / "dup_a.wav", clean, 48000)
    _write(root / "sfx" / "dup_b.wav", clean, 48000)

    long_tone = _tone(48000, 2.5, 220, 0.18)
    _write(root / "sfx" / "long_sfx.wav", long_tone, 48000)
    return root
