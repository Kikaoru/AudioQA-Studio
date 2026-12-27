from pathlib import Path

from audioqa.cli import main
from audioqa.demo import write_demo_library
from audioqa.integrations.base import registry
from tests.conftest import sine, write_wav


def test_demo_scan_cli(tmp_path: Path):
    library = tmp_path / "demo"
    output = tmp_path / "out"
    assert main(["demo", "--output", str(library)]) == 0
    assert (library / "sfx" / "clean_hit.wav").exists()
    assert main(["scan", str(library), "--output", str(output), "--workers", "1"]) == 0
    assert (output / "report.json").exists()
    assert (output / "report.csv").exists()
    text = (output / "report.json").read_text(encoding="utf-8")
    assert "clipping" in text
    assert "duplicate" in text


def test_integrations_discover_project_audio(tmp_path: Path):
    assert set(registry.names()) == {"unity", "unreal", "wwise", "fmod"}
    unity_root = tmp_path / "UnityGame"
    write_wav(unity_root / "Assets" / "Audio" / "sfx" / "hit.wav", sine(48000, 0.2), 48000)
    (unity_root / "Assets" / "Audio" / "packed.uasset").write_bytes(b"not-a-real-uasset")
    unity = registry.get("unity")
    found = unity.discover_assets(unity_root)
    names = {path.name for path in found}
    assert "hit.wav" in names
    assert "packed.uasset" in names
    settings = unity.read_import_settings(unity_root / "Assets" / "Audio" / "packed.uasset")
    assert settings["supported"] is False
    reserved = unity.editor_plugin_interface()
    assert reserved["status"] == "reserved"
    try:
        unity.apply_import_settings(found[0], {})
        raised = False
    except NotImplementedError:
        raised = True
    assert raised


def test_write_demo_library_has_expected_layout(tmp_path: Path):
    root = write_demo_library(tmp_path / "lib")
    assert (root / "music" / "loop_bad.wav").exists()
    assert (root / "sfx" / "dup_a.wav").exists()


def test_validate_and_fail_on(tmp_path: Path):
    library = tmp_path / "lib"
    write_wav(library / "sfx" / "rate.wav", sine(22050, 0.3, amp=0.18), 22050)
    report = tmp_path / "report.json"
    code = main([
        "validate", str(library),
        "--output", str(tmp_path / "val"),
        "--report", str(report),
        "--workers", "1",
        "--fail-on", "error",
    ])
    assert report.exists()
    assert code == 1
    clean = tmp_path / "clean"
    write_wav(clean / "sfx" / "ok.wav", sine(48000, 0.3, amp=0.18), 48000)
    code_ok = main([
        "scan", str(clean),
        "--profile", "unity",
        "--output", str(tmp_path / "clean_out"),
        "--workers", "1",
        "--fail-on", "error",
    ])
    assert code_ok == 0
