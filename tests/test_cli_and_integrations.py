from pathlib import Path

from audioqa.cli import main
from audioqa.demo import write_demo_library
from audioqa.integrations.base import registry


def test_demo_scan_cli(tmp_path: Path):
    library = tmp_path / "demo"
    output = tmp_path / "out"
    assert main(["demo", "--output", str(library)]) == 0
    assert (library / "sfx" / "clean_hit.wav").exists()
    assert main(["scan", str(library), "--output", str(output), "--workers", "1"]) == 0
    assert (output / "report.json").exists()
    text = (output / "report.json").read_text(encoding="utf-8")
    assert "clipping" in text
    assert "duplicate" in text


def test_integrations_are_registered_but_not_implemented():
    assert set(registry.names()) == {"unity", "unreal", "wwise", "fmod"}
    unity = registry.get("unity")
    try:
        unity.discover_assets(Path("."))
        raised = False
    except NotImplementedError:
        raised = True
    assert raised


def test_write_demo_library_has_expected_layout(tmp_path: Path):
    root = write_demo_library(tmp_path / "lib")
    assert (root / "music" / "loop_bad.wav").exists()
    assert (root / "sfx" / "dup_a.wav").exists()
