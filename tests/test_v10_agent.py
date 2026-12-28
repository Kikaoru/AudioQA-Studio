import hashlib
from pathlib import Path

import numpy as np
import soundfile as sf

from audioqa.agent.loop import AgentLoop
from audioqa.agent.memory import add_knowledge, delete_memory, edit_memory, load_memory
from audioqa.agent.registry import call_tool, list_tools
from audioqa.agent.safety import reject_blocked


def _write(path: Path, data, rate=48000):
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, data, rate)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_registry_has_v10_tools():
    names = {item["name"] for item in list_tools()}
    required = {
        "scan_library",
        "measure_loudness",
        "analyze_loop",
        "trim_silence",
        "repair_file",
        "validate_profile",
        "inspect_audio",
        "repair_hum",
        "list_audio_devices",
        "generate_session_report",
        "preview_repair",
        "repair_batch",
    }
    assert required <= names
    for item in list_tools():
        assert item["input_schema"]["type"] == "object"


def test_blocked_tools_are_rejected():
    try:
        reject_blocked("shell")
        raised = False
    except ValueError:
        raised = True
    assert raised
    try:
        call_tool("shell", {})
        raised = False
    except (ValueError, KeyError):
        raised = True
    assert raised


def test_high_risk_requires_approval(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("AUDIOQA_HOME", str(tmp_path / "home"))
    rate = 48000
    t = np.arange(rate // 2) / rate
    source = tmp_path / "hum.wav"
    _write(source, 0.2 * np.sin(2 * np.pi * 50 * t) + 0.05 * np.sin(2 * np.pi * 440 * t), rate)
    before = _sha(source)
    loop = AgentLoop()
    waiting = loop.start("repair 50 Hz hum", str(source), str(tmp_path / "out"), approve=False)
    assert waiting["status"] == "awaiting_approval"
    assert _sha(source) == before
    done = loop.approve()
    assert done["status"] == "completed"
    assert _sha(source) == before
    assert (tmp_path / "out" / "hum_repaired.wav").exists()
    assert done["diagnosis"]["measured"]["readable"] is True
    assert done["verified"] is not None
    assert done["preview"] is not None


def test_bad_parameters_fail_without_overwrite(tmp_path: Path):
    source = tmp_path / "tone.wav"
    t = np.arange(4800) / 48000
    _write(source, 0.1 * np.sin(2 * np.pi * 440 * t))
    before = _sha(source)
    try:
        call_tool("resample_audio", {"path": str(source), "output": str(source), "target_rate": 44100, "confirm": True})
        raised = False
    except ValueError:
        raised = True
    assert raised
    assert _sha(source) == before


def test_memory_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv("AUDIOQA_HOME", str(tmp_path))
    add_knowledge("hum", "notch 50 Hz", "docs/known-limits.md")
    data = load_memory()
    assert data["knowledge"][0]["source"] == "docs/known-limits.md"
    delete_memory("knowledge")
    assert load_memory()["knowledge"] == []
    edit_memory("preferred_parameters", {"target_lufs": -16})
    assert load_memory()["preferred_parameters"]["target_lufs"] == -16


def test_approve_true_sets_confirm(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("AUDIOQA_HOME", str(tmp_path / "home"))
    source = tmp_path / "rate.wav"
    t = np.arange(4410) / 44100
    _write(source, 0.1 * np.sin(2 * np.pi * 440 * t), 44100)
    before = _sha(source)
    loop = AgentLoop()
    done = loop.start("unify sample rate", str(source), str(tmp_path / "out"), approve=True)
    assert done["status"] == "completed"
    assert (tmp_path / "out" / "resampled.wav").exists()
    assert _sha(source) == before


def test_path_escape_is_rejected(tmp_path: Path):
    source = tmp_path / "tone.wav"
    t = np.arange(4800) / 48000
    _write(source, 0.1 * np.sin(2 * np.pi * 440 * t))
    before = _sha(source)
    try:
        call_tool(
            "resample_audio",
            {"path": str(source), "output": str(tmp_path / "out" / ".." / "tone.wav"), "target_rate": 48000, "confirm": True},
        )
        raised = False
    except ValueError:
        raised = True
    assert raised
    assert _sha(source) == before
