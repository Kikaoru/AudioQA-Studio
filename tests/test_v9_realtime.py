import time
from pathlib import Path

import numpy as np
import pytest

native = pytest.importorskip("audioqa.dsp._native")

from audioqa.realtime.engine import MonitorSession, list_audio_devices, probe_audio_device
from audioqa.realtime.game import connector_interface, live_game_report, start_game_monitor


def test_lockfree_ring_roundtrip():
    data = [0.1, -0.2, 0.3, 0.0]
    assert native.lockfree_ring_roundtrip(data) == pytest.approx(data)


def test_device_list_does_not_invent_hardware():
    devices = list_audio_devices()
    assert devices["backend"] == "miniaudio"
    assert "loopback_supported" in devices
    for item in devices["inputs"] + devices["outputs"]:
        assert "Discard all samples" not in item["name"]
    if not devices["hardware_present"]:
        session = MonitorSession()
        error = session.start(synthetic=False)
        assert error
        session.stop()
        probe = probe_audio_device()
        assert probe["ok"] is False
        assert probe["error"]


def test_synthetic_stream_meters_and_chain():
    session = MonitorSession()
    assert session.start(synthetic=True, sample_rate=48000, channels=1, buffer_frames=256) == ""
    session.set_chain([{"type": "gain", "p0": -6.0, "enabled": True}])
    time.sleep(0.25)
    status = session.status()
    assert status["state"] == "running"
    assert status["meters"]["peak"] > 0.01
    assert status["meters"]["state"] in {"collecting", "measuring"}
    if status["meters"]["window_s"] < 0.4:
        assert status["meters"]["momentary_ready"] is False
        assert "momentary_lufs" not in status["meters"]
    session.engine.pause()
    assert session.engine.stats().state == "paused"
    session.engine.resume()
    session.stop()
    assert session.engine.stats().state == "stopped"


def test_offline_block_matches_gain():
    engine = native.RealtimeEngine()
    slot = native.ProcessorSlot()
    slot.type = "gain"
    slot.p0 = 0.0
    engine.set_chain([slot])
    block = np.full(256, 0.25, dtype=np.float32)
    out = np.asarray(engine.process_offline_block(block))
    assert out.shape == block.shape
    assert float(np.max(np.abs(out))) == pytest.approx(0.25, abs=0.05)


def test_chain_reorder_and_bypass():
    engine = native.RealtimeEngine()
    first = native.ProcessorSlot()
    first.type = "gain"
    first.p0 = -6.0
    second = native.ProcessorSlot()
    second.type = "dc"
    engine.set_chain([first, second])
    engine.set_chain([second, first])
    names = [slot.type for slot in engine.chain()]
    assert names == ["dc", "gain"]
    engine.set_chain_bypass(True)
    block = np.full(128, 0.2, dtype=np.float32)
    out = np.asarray(engine.process_offline_block(block))
    assert float(np.max(np.abs(out))) == pytest.approx(0.2, abs=0.02)


def test_recording_and_session(tmp_path: Path):
    session = MonitorSession()
    session.start(synthetic=True, channels=1, buffer_frames=128)
    wav = tmp_path / "session.wav"
    session.start_recording(wav)
    time.sleep(0.25)
    session.stop_recording()
    session.save_session(tmp_path / "session.json")
    session.export_alerts(tmp_path / "alerts.json")
    session.stop()
    assert wav.exists()
    assert wav.stat().st_size > 44
    assert (tmp_path / "session.json").exists()
    assert session.record_error == ""
    assert session.record_frames > 0


def test_game_monitor_and_reserved_connectors():
    session = MonitorSession()
    result = start_game_monitor(session, "synthetic")
    assert result["error"] == ""
    assert "cannot separate" in result["note"]
    report = live_game_report(session, {"peak_limit": 0.99})
    assert "profile_comparison" in report
    session.stop()
    reserved = connector_interface("unity")
    assert reserved["connected"] is False
    devices = list_audio_devices()
    if not devices["loopback_supported"]:
        loop = start_game_monitor(MonitorSession(), "loopback")
        assert loop["error"]


def test_repeated_start_stop():
    session = MonitorSession()
    for _ in range(5):
        assert session.start(synthetic=True, buffer_frames=128) == ""
        time.sleep(0.05)
        session.stop()
        assert session.engine.stats().state == "stopped"
