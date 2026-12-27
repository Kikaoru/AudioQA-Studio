from pathlib import Path

import numpy as np
import soundfile as sf

from audioqa.assets.classify import classify_asset, suggest_asset_type
from audioqa.assets.library import AssetLibrary
from audioqa.storage.db import ProjectStore
from tests.conftest import sine, write_wav


def test_suggest_asset_types_from_folder_and_name():
    assert suggest_asset_type("music/theme.wav")[0] == "BGM"
    assert suggest_asset_type("sfx/hit.wav")[0] == "SFX"
    assert suggest_asset_type("dialogue/intro.wav")[0] == "Dialogue"
    assert suggest_asset_type("ambience/wind_loop.wav")[0] == "Ambience"
    assert suggest_asset_type("foley/footstep.wav")[0] == "Foley"
    assert suggest_asset_type("ui/click.wav")[0] == "UI"
    assert suggest_asset_type("cinematic/open.wav")[0] == "Cinematic"
    info = classify_asset("misc/ui_confirm.wav")
    assert info["suggested_type"] == "UI"


def test_import_search_filter_and_manual_class(tmp_path: Path):
    root = tmp_path / "game"
    write_wav(root / "sfx" / "hit.wav", sine(48000, 0.2), 48000)
    write_wav(root / "music" / "theme.wav", sine(48000, 0.2, channels=2), 48000)
    store = ProjectStore(tmp_path / "project.sqlite")
    library = AssetLibrary(root, store)
    stats = library.import_path(root)
    assert stats.imported == 2
    assert library.query(text="theme")[0].relative_path.endswith("theme.wav")
    library.set_asset_type("sfx/hit.wav", "Foley")
    foley = library.query(asset_type="Foley")
    assert len(foley) == 1
    assert foley[0].manual
    store.close()


def test_change_detection_and_incremental_fingerprint(tmp_path: Path):
    root = tmp_path / "game"
    path = write_wav(root / "sfx" / "hit.wav", sine(48000, 0.2), 48000)
    library = AssetLibrary(root)
    first = library.import_path(root)
    assert first.added == 1
    second = library.import_path(root)
    assert second.unchanged == 1
    write_wav(path, sine(48000, 0.25, amp=0.3), 48000)
    third = library.import_path(root)
    assert third.changed == 1
    assert library.changed_files() == ["sfx/hit.wav"]


def test_import_single_file_and_mp3_or_flac(tmp_path: Path):
    wav = write_wav(tmp_path / "one.wav", sine(48000, 0.2), 48000)
    flac = tmp_path / "one.flac"
    sf.write(flac, sine(48000, 0.2), 48000)
    library = AssetLibrary(tmp_path)
    stats = library.import_path(wav)
    assert stats.imported == 1
    library_dir = AssetLibrary(tmp_path)
    stats_dir = library_dir.import_path(tmp_path)
    names = set(library_dir.records)
    assert "one.wav" in names
    assert "one.flac" in names
    mp3 = tmp_path / "tone.mp3"
    try:
        sf.write(mp3, sine(48000, 0.2), 48000)
        wrote_mp3 = mp3.exists()
    except Exception:
        wrote_mp3 = False
    if wrote_mp3:
        library_dir.import_path(tmp_path)
        assert "tone.mp3" in library_dir.records
        assert library_dir.records["tone.mp3"].sample_rate == 48000


def test_project_store_saves_scan(tmp_path: Path):
    store = ProjectStore(tmp_path / "p.sqlite")
    store.set_meta("profile", {"id": "unity"})
    scan_id = store.save_scan({"file_count": 2, "finding_count": 1, "files": []}, "unity")
    assert scan_id >= 1
    last = store.last_scan()
    assert last["file_count"] == 2
    assert store.get_meta("profile")["id"] == "unity"
    store.close()
