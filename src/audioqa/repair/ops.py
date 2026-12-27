"""单步修复操作。输入输出都是内存中的样本。"""
from __future__ import annotations

import numpy as np

from audioqa.dsp import (
    convert_channels,
    fade_in_out,
    fix_loop_seam,
    normalize_loudness,
    normalize_peak,
    notch_hum,
    reduce_noise,
    remove_dc,
    resample,
    soften_clipped,
    trim_silence,
)


def apply_operation(
    samples: np.ndarray,
    rate: int,
    operation: str,
    params: dict,
) -> tuple[np.ndarray, int]:
    audio = samples
    out_rate = rate
    if operation == "convert_channels":
        audio = convert_channels(audio, int(params["channels"]))
    elif operation == "resample":
        target = int(params["target_rate"])
        audio = resample(audio, rate, target)
        out_rate = target
    elif operation == "convert_bit_depth":
        # 位深在写出阶段落实，样本保持浮点。
        audio = audio
    elif operation == "convert_container":
        audio = audio
    elif operation == "trim_silence":
        audio = trim_silence(audio, rate, internal=bool(params.get("internal")))
    elif operation == "notch_hum":
        audio = notch_hum(audio, rate, float(params.get("hz", 50)))
    elif operation == "reduce_noise":
        audio = reduce_noise(audio, rate, float(params.get("strength", 0.55)))
    elif operation == "declip":
        audio = soften_clipped(audio)
    elif operation == "normalize_loudness":
        audio = normalize_loudness(
            audio,
            rate,
            float(params.get("target_lufs", -16.0)),
            float(params.get("peak_dbfs", -1.0)),
        )
    elif operation == "normalize_peak":
        audio = normalize_peak(audio, float(params.get("target_peak", 0.89)))
    elif operation == "remove_dc":
        audio = remove_dc(audio)
    elif operation == "fade":
        audio = fade_in_out(
            audio,
            rate,
            float(params.get("fade_in_ms", 8.0)),
            float(params.get("fade_out_ms", 12.0)),
        )
    elif operation == "fix_loop_seam":
        audio = fix_loop_seam(audio, rate, float(params.get("crossfade_ms", 30)))
    elif operation == "reduce_footprint":
        target = int(params.get("target_rate", rate))
        if target != rate:
            audio = resample(audio, rate, target)
            out_rate = target
    else:
        raise ValueError(f"未知修复操作: {operation}")
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    if peak > 1.0:
        audio = audio * (0.999 / peak)
    return audio, out_rate
