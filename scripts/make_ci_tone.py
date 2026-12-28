"""Write a short clean WAV used by the CI validate step."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf


def main() -> int:
    root = Path("data/clean_ci")
    (root / "sfx").mkdir(parents=True, exist_ok=True)
    t = np.arange(int(48000 * 0.3)) / 48000
    sf.write(root / "sfx" / "ok.wav", 0.18 * np.sin(2 * np.pi * 440 * t), 48000)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
