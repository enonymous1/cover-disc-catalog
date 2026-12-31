import json
from pathlib import Path

import pytest
from iso_fixture import make_iso

from disc_catalog.catalog import (
    CatalogError,
    build_catalog,
    issue_code_from_filename,
    merge_discs,
    scan_disc_folder,
    validate_catalog,
)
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
        ("DATA.PAK", "game-data"),
        ("GAME/DATA1.CAB", "archive"),
        ("GAME/_INST32I.EX_", "archive"),
        ("GAME/ENGINE.DLL", "library"),
        ("GAME/DRIVER.VXD", "library"),
        ("GAME/SETTINGS.INI", "config"),
        ("GAME/MOVIE.BIK", "video"),
        ("GAME/LEVEL.BSP", "game-data"),
        ("GAME/MYSTERY.XYZ", "other"),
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
    catalog = {"schema_version": 4, "discs": [{"id": "x", "date": "2001-13"}]}
    with pytest.raises(CatalogError, match="invalid date"):
        validate_catalog(catalog)


def test_schema_rejects_duplicate_ids() -> None:
    catalog = {"schema_version": 4, "discs": [{"id": "x"}, {"id": "x"}]}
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
    listings = tmp_path / "disc-files"
    assert (
        main(
            [
                "scan",
                str(iso_dir),
                "--metadata",
                str(metadata),
                "--out",
                str(out),
                "--listings-dir",
                str(listings),
            ]
        )
        == 0
    )
    printed = capsys.readouterr().out
    assert "[1/1] pcg71.iso" in printed
    catalog = json.loads(out.read_text(encoding="utf-8"))
    assert catalog["source"] == "indexer"
    assert len(catalog["discs"]) == 1
    disc = catalog["discs"][0]
    assert disc["title"] == "Hand typed title"
    assert disc["indexed"] is True
    assert disc["files"] == [], "catalog carries the summary, not the raw listing"
    assert disc["contents_summary"]["total_files"] > 0
    listing = json.loads((listings / f"{disc['id']}.json").read_text(encoding="utf-8"))
    assert any(item["path"] == "Demos/Game.exe" for item in listing["files"])
    assert main(["validate", str(out)]) == 0
    built_out = tmp_path / "built.json"
    assert main(["build", "--metadata", str(metadata), "--out", str(built_out)]) == 0
    assert json.loads(built_out.read_text(encoding="utf-8"))["source"] == "collection"


def test_schema_rejects_bad_status_and_approx_size() -> None:
    with pytest.raises(CatalogError, match="status"):
        validate_catalog({"schema_version": 4, "discs": [{"id": "x", "status": "lost"}]})
    with pytest.raises(CatalogError, match="approx_size_mb"):
        validate_catalog({"schema_version": 4, "discs": [{"id": "x", "approx_size_mb": 0}]})
    with pytest.raises(CatalogError, match="approx_size_mb"):
        validate_catalog({"schema_version": 4, "discs": [{"id": "x", "approx_size_mb": True}]})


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


def _wrap_bin(iso_path: Path, bin_path: Path, data_offset: int) -> Path:
    raw = iso_path.read_bytes()
    out = bytearray()
    for start in range(0, len(raw), 2048):
        sector = bytearray(2352)
        sector[data_offset : data_offset + 2048] = raw[start : start + 2048]
        out.extend(sector)
    bin_path.write_bytes(bytes(out))
    return bin_path


@pytest.mark.parametrize("data_offset", [16, 24])
def test_parse_bin_raw_sectors(tmp_path: Path, data_offset: int) -> None:
    iso = make_iso(tmp_path / "disc.iso")
    image = parse_iso(_wrap_bin(iso, tmp_path / "PCG7_1.BIN", data_offset))
    assert image.volume_label == "PCG_TEST_DISC"
    assert any(item.path == "SETUP.EXE" for item in image.files)


def test_scan_disc_folder_bin_cue_and_multi_iso(tmp_path: Path) -> None:
    folder = tmp_path / "PC Gamer April 2001"
    folder.mkdir()
    iso = make_iso(tmp_path / "src.iso")
    _wrap_bin(iso, folder / "PCG7_1.BIN", 16)
    (folder / "PCG7_1.CUE").write_text('FILE "PCG7_1.BIN" BINARY\n', encoding="ascii")
    record = scan_disc_folder(folder, lambda message: None)
    assert record["format"] == "bin-cue"
    assert record["issue_code"] == "PCG7_1"
    assert record["multi_image"] is False
    assert record["indexed"] is True
    assert [item["filename"] for item in record["image_files"]] == ["PCG7_1.BIN", "PCG7_1.CUE"]
    assert record["size_bytes"] == sum(item["size_bytes"] for item in record["image_files"])

    multi = tmp_path / "PC Gamer October 1998"
    multi.mkdir()
    make_iso(multi / "PCGAMER4_4.ISO")
    make_iso(multi / "PCGAMER4_4B.ISO")
    record = scan_disc_folder(multi, lambda message: None)
    assert record["format"] == "iso"
    assert record["multi_image"] is True
    assert record["sha256"] is None
    assert record["issue_code"] == "PCGAMER4_4"


@pytest.mark.parametrize(
    ("filename", "expected"),
    [
        ("PCG5_7.BIN", "PCG5_7"),
        ("PCGAMER3_12.ISO", "PCGAMER3_12"),
        ("PCGAMER4_1A.ISO", "PCGAMER4_1A"),
        ("PCG3_9_1.BIN", "PCG3_9_1"),
        ("RBSII1.BIN", None),
        ("Image.iso", None),
        ("SENT14D.ISO", None),
    ],
)
def test_issue_code_from_filename(filename: str, expected: str | None) -> None:
    assert issue_code_from_filename(filename) == expected


def test_schema_rejects_bad_crc_and_archive_hash() -> None:
    bad_crc = {
        "schema_version": 4,
        "discs": [
            {
                "id": "x",
                "image_files": [{"filename": "A.ISO", "size_bytes": 1, "crc32": "XYZ"}],
            }
        ],
    }
    with pytest.raises(CatalogError, match="crc32"):
        validate_catalog(bad_crc)
    bad_hash = {
        "schema_version": 4,
        "discs": [{"id": "x", "archive": {"archive_bytes": 1, "sha256": "A" * 64}}],
    }
    with pytest.raises(CatalogError, match="archive sha256"):
        validate_catalog(bad_hash)
    bad_format = {"schema_version": 4, "discs": [{"id": "x", "format": "dvd"}]}
    with pytest.raises(CatalogError, match="format"):
        validate_catalog(bad_format)


def test_merge_by_image_filename_preserves_exact_archive() -> None:
    hand = _hand_disc()
    hand["title"] = "PC Gamer April 2001"
    hand["source_filename"] = "PCG7_1.BIN"
    hand["size_bytes"] = 780_487_752
    hand["format"] = "bin-cue"
    hand["issue_code"] = "PCG7_1"
    hand["image_files"] = [
        {"filename": "PCG7_1.BIN", "size_bytes": 780_487_680, "crc32": "DCEC3D26"}
    ]
    hand["archive"] = {
        "archive_bytes": 757_000_000,
        "ratio_pct": 97.1,
        "sha256": "b" * 64,
        "test_result": "pass",
    }
    scanned = _scanned_disc()
    scanned["title"] = "PC Gamer April 2001"
    scanned["source_filename"] = "PCG7_1.BIN"
    merged = merge_discs([hand], [scanned])
    assert len(merged) == 1
    assert merged[0]["archive"]["sha256"] == "b" * 64
    assert merged[0]["image_files"][0]["crc32"] == "DCEC3D26"
    assert merged[0]["size_bytes"] == 780_487_752
