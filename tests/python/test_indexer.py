import json
from pathlib import Path

import pytest
from iso_fixture import make_iso

from disc_catalog.catalog import CatalogError, build_catalog, merge_discs, validate_catalog
from disc_catalog.classify import classify
from disc_catalog.cli import main
from disc_catalog.iso9660 import IsoError, parse_iso


def test_parse_primary_descriptor(tmp_path: Path) -> None:
    image = parse_iso(make_iso(tmp_path / "disc.iso"))
    assert image.volume_label == "PCG_TEST_DISC"
    assert image.joliet is False
    paths = {item.path: item for item in image.files}
    assert paths["SETUP.EXE"].size_bytes == 12345
    assert paths["README.TXT"].modified == "2001-04-15T12:30:00"
    assert paths["DEMOS"].is_directory
    assert paths["DEMOS/GAME.EXE"].size_bytes == 4096
    assert paths["DEMOS/INTRO.AVI"].size_bytes == 8192
    assert paths["PATCHES/PATCH.EXE"].size_bytes == 1024


def test_parse_joliet_names_preferred(tmp_path: Path) -> None:
    image = parse_iso(make_iso(tmp_path / "disc.iso", joliet=True))
    assert image.joliet is True
    assert image.volume_label == "PCG Test Disc"
    paths = {item.path for item in image.files}
    assert "Setup.exe" in paths
    assert "Demos/Game.exe" in paths
    assert "ReadMe.txt" in paths


def test_multi_sector_directory(tmp_path: Path) -> None:
    image = parse_iso(make_iso(tmp_path / "disc.iso", filler_files=120))
    fillers = [item for item in image.files if item.path.startswith("FILLER")]
    assert len(fillers) == 120
    assert fillers[-1].path == "FILLER119.DAT"


def test_rejects_non_iso(tmp_path: Path) -> None:
    bogus = tmp_path / "bogus.iso"
    bogus.write_bytes(b"\x00" * (20 * 2048))
    with pytest.raises(IsoError):
        parse_iso(bogus)


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("SETUP.EXE", "installer"),
        ("AUTORUN.EXE", "installer"),
        ("DEMOS/GAME.EXE", "executable"),
        ("PATCHES/PATCH.EXE", "patch"),
        ("VIDEO/INTRO.AVI", "video"),
        ("SOUND/THEME.WAV", "audio"),
        ("README.TXT", "docs"),
        ("DATA.PAK", "other"),
        ("EXTRAS/TOOLS.ZIP", "archive"),
        ("ART/COVER.BMP", "image"),
    ],
)
def test_classify(path: str, expected: str) -> None:
    assert classify(path) == expected


def _hand_disc() -> dict:
    return {
        "id": "pcg-7-1",
        "issue": "7.1",
        "title": "Hand typed title",
        "date": "2001-04",
        "demos": ["Fallout Tactics"],
        "extras": [],
        "patches": ["Tropico"],
        "archive_url": "https://archive.org/details/pc-gamer-demo-disc-collection",
        "notes": "Hand typed note, keep me.",
        "source_filename": "pcg71.iso",
    }


def _scanned_disc() -> dict:
    return {
        "id": "pcg71",
        "title": "SCANNED_LABEL",
        "source_filename": "pcg71.iso",
        "sha256": "a" * 64,
        "size_bytes": 700_000_000,
        "volume_label": "SCANNED_LABEL",
        "indexed": True,
        "files": [
            {
                "path": "SETUP.EXE",
                "size_bytes": 1,
                "modified": None,
                "category": "installer",
                "is_directory": False,
            }
        ],
    }


def test_merge_preserves_hand_fields() -> None:
    merged = merge_discs([_hand_disc()], [_scanned_disc()])
    assert len(merged) == 1
    disc = merged[0]
    assert disc["title"] == "Hand typed title"
    assert disc["demos"] == ["Fallout Tactics"]
    assert disc["notes"] == "Hand typed note, keep me."
    assert disc["sha256"] == "a" * 64
    assert disc["size_bytes"] == 700_000_000
    assert disc["indexed"] is True
    assert len(disc["files"]) == 1
    # Re-running the merge must not drift hand fields either.
    again = merge_discs([disc], [_scanned_disc()])
    assert again[0]["title"] == "Hand typed title"
    assert again[0]["notes"] == "Hand typed note, keep me."


def test_merge_fills_blanks_only() -> None:
    hand = _hand_disc()
    hand["title"] = None
    merged = merge_discs([hand], [_scanned_disc()])
    assert merged[0]["title"] == "SCANNED_LABEL"


def test_merge_keeps_unmatched_both_sides() -> None:
    scanned = _scanned_disc()
    scanned["source_filename"] = "other.iso"
    scanned["id"] = "other"
    merged = merge_discs([_hand_disc()], [scanned])
    assert {disc["id"] for disc in merged} == {"pcg-7-1", "other"}


def test_duplicate_hash_flagged_not_merged() -> None:
    first = _scanned_disc()
    second = _scanned_disc()
    second["id"] = "pcg71-copy"
    second["source_filename"] = "pcg71-copy.iso"
    catalog, warnings = build_catalog([], [first, second], source="indexer")
    assert len(catalog["discs"]) == 2
    assert warnings and "duplicate hash" in warnings[0]
    flagged = [disc for disc in catalog["discs"] if disc.get("duplicate_hash")]
    assert len(flagged) == 1


def test_schema_rejects_bad_date() -> None:
    catalog = {"schema_version": 2, "discs": [{"id": "x", "date": "2001-13"}]}
    with pytest.raises(CatalogError, match="invalid date"):
        validate_catalog(catalog)


def test_schema_rejects_duplicate_ids() -> None:
    catalog = {"schema_version": 2, "discs": [{"id": "x"}, {"id": "x"}]}
    with pytest.raises(CatalogError, match="duplicate disc id"):
        validate_catalog(catalog)


def test_schema_rejects_wrong_version() -> None:
    with pytest.raises(CatalogError, match="schema_version"):
        validate_catalog({"schema_version": 99, "discs": []})


def test_cli_scan_build_validate(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    iso_dir = tmp_path / "isos"
    iso_dir.mkdir()
    make_iso(iso_dir / "pcg71.iso", joliet=True)
    metadata = tmp_path / "discs.json"
    metadata.write_text(json.dumps({"discs": [_hand_disc()]}), encoding="utf-8")
    out = tmp_path / "catalog.json"
    assert main(["scan", str(iso_dir), "--metadata", str(metadata), "--out", str(out)]) == 0
    printed = capsys.readouterr().out
    assert "[1/1] pcg71.iso" in printed
    catalog = json.loads(out.read_text(encoding="utf-8"))
    assert catalog["source"] == "indexer"
    assert len(catalog["discs"]) == 1
    disc = catalog["discs"][0]
    assert disc["title"] == "Hand typed title"
    assert disc["indexed"] is True
    assert any(item["path"] == "Demos/Game.exe" for item in disc["files"])
    assert main(["validate", str(out)]) == 0
    built_out = tmp_path / "built.json"
    assert main(["build", "--metadata", str(metadata), "--out", str(built_out)]) == 0
    assert json.loads(built_out.read_text(encoding="utf-8"))["source"] == "collection"


def test_schema_rejects_bad_status_and_approx_size() -> None:
    with pytest.raises(CatalogError, match="status"):
        validate_catalog({"schema_version": 2, "discs": [{"id": "x", "status": "lost"}]})
    with pytest.raises(CatalogError, match="approx_size_mb"):
        validate_catalog({"schema_version": 2, "discs": [{"id": "x", "approx_size_mb": 0}]})
    with pytest.raises(CatalogError, match="approx_size_mb"):
        validate_catalog({"schema_version": 2, "discs": [{"id": "x", "approx_size_mb": True}]})


def test_merge_upgrades_approx_size_to_exact_and_keeps_status() -> None:
    hand = _hand_disc()
    hand["status"] = "owned"
    hand["approx_size_mb"] = 700.0
    merged = merge_discs([hand], [_scanned_disc()])
    assert merged[0]["status"] == "owned"
    assert merged[0]["approx_size_mb"] == 700.0
    assert merged[0]["size_bytes"] == 700_000_000


def test_missing_status_survives_merge_without_scan() -> None:
    hand = _hand_disc()
    hand["status"] = "missing"
    hand["approx_size_mb"] = None
    merged = merge_discs([hand], [])
    assert merged[0]["status"] == "missing"
    assert merged[0]["indexed"] is False
