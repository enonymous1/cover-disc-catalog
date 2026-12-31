"""v0.4.0: multi-hash scan, cue layout, accounting, duplicates, export."""

from __future__ import annotations

import hashlib
import json
import zlib
from pathlib import Path

import pytest
from iso_fixture import make_iso

from disc_catalog.catalog import (
    build_catalog,
    find_duplicate_files,
    hash_file_multi,
    merge_discs,
    scan_disc_folder,
)
from disc_catalog.cue import CueError, parse_cue_text
from disc_catalog.export import dat_xml, export_sidecars, sidecar_record

CUE = """FILE "PCG7_1.BIN" BINARY
  TRACK 01 MODE2/2352
    INDEX 01 00:00:00
  TRACK 02 AUDIO
    PREGAP 00:02:00
    INDEX 00 10:00:00
    INDEX 01 10:02:00
"""


def test_hash_file_multi_matches_stdlib(tmp_path: Path) -> None:
    path = tmp_path / "image.bin"
    data = b"cover disc" * 1000
    path.write_bytes(data)
    hashes = hash_file_multi(path)
    assert hashes["sha256"] == hashlib.sha256(data).hexdigest()
    assert hashes["md5"] == hashlib.md5(data, usedforsecurity=False).hexdigest()
    assert hashes["sha1"] == hashlib.sha1(data, usedforsecurity=False).hexdigest()
    assert hashes["crc32"] == f"{zlib.crc32(data) & 0xFFFFFFFF:08X}"


def test_parse_cue_track_layout() -> None:
    layout = parse_cue_text(CUE, source="PCG7_1.CUE")
    assert layout["track_count"] == 2
    assert layout["data_tracks"] == 1
    assert layout["audio_tracks"] == 1
    audio = layout["files"][0]["tracks"][1]
    assert audio["kind"] == "audio"
    assert audio["pregap_frames"] == 150
    assert audio["index_frames"]["01"] == (10 * 60 + 2) * 75


@pytest.mark.parametrize(
    "text",
    [
        "TRACK 01 MODE2/2352\n",
        'FILE "X.BIN" BINARY\n  TRACK 01 WOBBLE\n',
        'FILE "X.BIN" BINARY\n  TRACK 01 AUDIO\n    INDEX 01 soon\n',
        "FILE X.BIN\n",
        "",
    ],
)
def test_parse_cue_malformed_fails_loud(text: str) -> None:
    with pytest.raises(CueError):
        parse_cue_text(text)


def _disc_folder(tmp_path: Path, name: str, cue_text: str | None = None) -> Path:
    folder = tmp_path / name
    folder.mkdir()
    make_iso(folder / "PCG9_9.ISO")
    if cue_text is not None:
        (folder / "PCG9_9.CUE").write_text(cue_text, encoding="ascii")
    return folder


def test_scan_folder_hashes_accounting_and_cue(tmp_path: Path) -> None:
    folder = _disc_folder(tmp_path, "PC Gamer Test 2001", CUE.replace("PCG7_1", "PCG9_9"))
    record = scan_disc_folder(folder, lambda message: None)
    assert record["indexed"] is True
    assert record["scan_errors"] == []
    assert record["track_layout"][0]["track_count"] == 2
    iso = next(item for item in record["image_files"] if item["filename"].endswith(".ISO"))
    assert iso["crc32"] and iso["md5"] and iso["sha1"] and iso["sha256"]
    accounting = iso["accounting"]
    assert accounting["image_bytes"] == iso["size_bytes"]
    assert accounting["sector_size"] == 2048
    assert accounting["sector_count"] == iso["size_bytes"] // 2048
    assert accounting["file_bytes_on_disc"] > 0
    assert (
        accounting["padding_bytes"] == accounting["image_bytes"] - accounting["file_bytes_on_disc"]
    )


def test_scan_folder_malformed_cue_recorded_not_fatal(tmp_path: Path) -> None:
    folder = _disc_folder(tmp_path, "PC Gamer Broken 2001", "FILE X.BIN\n")
    record = scan_disc_folder(folder, lambda message: None)
    assert record["indexed"] is True
    assert record["track_layout"] is None
    assert len(record["scan_errors"]) == 1
    assert "PCG9_9.CUE" in record["scan_errors"][0]


def test_duplicate_files_across_discs(tmp_path: Path) -> None:
    first = scan_disc_folder(_disc_folder(tmp_path, "Disc One"), lambda message: None)
    second = scan_disc_folder(_disc_folder(tmp_path, "Disc Two"), lambda message: None)
    duplicates, method = find_duplicate_files([first, second], lambda message: None)
    assert duplicates, "identical fixture files on two discs must be flagged"
    assert all(len({o["disc_id"] for o in dup["occurrences"]}) == 2 for dup in duplicates)
    assert method["files_hashed"] > 0
    assert "same-size" in method["rule"]


def test_merge_fills_image_hashes_and_preserves_archive() -> None:
    hand = [
        {
            "id": "pcg-test",
            "title": "PC Gamer Test",
            "date": "2001-01",
            "status": "owned",
            "image_files": [
                {"filename": "PCG9_9.ISO", "size_bytes": 10, "crc32": "DA110687", "sha256": None}
            ],
            "archive": {
                "archive_bytes": 5,
                "ratio_pct": 50.0,
                "sha256": "a" * 64,
                "test_result": "pass",
            },
            "archive_file": "PC Gamer Test.7z",
        }
    ]
    scanned = [
        {
            "id": "pc-gamer-test",
            "title": "PC Gamer Test",
            "source_filename": "PCG9_9.ISO",
            "image_files": [
                {
                    "filename": "PCG9_9.ISO",
                    "size_bytes": 10,
                    "crc32": "FFFFFFFF",
                    "sha256": "b" * 64,
                    "md5": "c" * 32,
                    "sha1": "d" * 40,
                    "accounting": {"image_bytes": 10},
                }
            ],
            "track_layout": [{"track_count": 1}],
            "indexed": True,
            "files": [],
        }
    ]
    merged = merge_discs(hand, scanned)
    disc = merged[0]
    assert disc["archive"]["sha256"] == "a" * 64
    assert disc["archive_file"] == "PC Gamer Test.7z"
    item = disc["image_files"][0]
    assert item["crc32"] == "DA110687", "recorded CRC is never overwritten"
    assert item["sha256"] == "b" * 64
    assert item["md5"] == "c" * 32
    assert disc["track_layout"] == [{"track_count": 1}]
    assert disc["archive_org_status"]["status"] == "unknown"


def _catalog() -> dict:
    hand = [
        {
            "id": "pcg-test",
            "title": "PC Gamer Test 2001",
            "date": "2001-01",
            "status": "owned",
            "format": "iso",
            "size_bytes": 10,
            "archive_file": "PC Gamer Test 2001.7z",
            "image_files": [
                {"filename": "PCG9_9.ISO", "size_bytes": 10, "crc32": "DA110687", "sha256": None}
            ],
            "archive": {
                "archive_bytes": 5,
                "ratio_pct": 50.0,
                "sha256": "a" * 64,
                "test_result": "pass",
            },
        },
        {"id": "pcg-missing", "title": "PC Gamer Gone", "date": "2001-02", "status": "missing"},
    ]
    catalog, _ = build_catalog(hand, [], source="test")
    return catalog


def test_export_sidecars_deterministic_and_honest(tmp_path: Path) -> None:
    catalog = _catalog()
    first = tmp_path / "one"
    second = tmp_path / "two"
    counts = export_sidecars(catalog, first)
    export_sidecars(catalog, second)
    assert counts == {"sidecars": 1, "manifest_rows": 2}
    for path in sorted(first.iterdir()):
        assert path.read_bytes() == (second / path.name).read_bytes(), path.name
    sidecar = json.loads((first / "PC Gamer Test 2001.json").read_text(encoding="utf-8"))
    assert sidecar["archive_file"] == "PC Gamer Test 2001.7z"
    assert sidecar["archive_org_status"]["status"] == "unknown"
    assert sidecar["image_files"][0]["sha256"] is None
    dat = (first / "cover-discs.dat").read_text(encoding="utf-8")
    assert 'crc="da110687"' in dat
    assert "md5=" not in dat and "sha1=" not in dat, "unknown hashes are omitted, not fabricated"
    assert "PC Gamer Gone" not in dat


def test_dat_includes_known_hashes() -> None:
    catalog = _catalog()
    catalog["discs"][0]["image_files"][0]["md5"] = "c" * 32
    catalog["discs"][0]["image_files"][0]["sha1"] = "d" * 40
    dat = dat_xml(catalog["discs"])
    assert f'md5="{"c" * 32}"' in dat
    assert f'sha1="{"d" * 40}"' in dat


def test_sidecar_record_contents_summary() -> None:
    record = sidecar_record(_catalog()["discs"][0])
    assert record["contents"]["files_indexed"] is None
    assert record["generated_from"]


def test_validator_rejects_bad_archive_org_status() -> None:
    from disc_catalog.catalog import CatalogError, validate_catalog

    catalog = _catalog()
    catalog["discs"][0]["archive_org_status"] = {
        "status": "exact-match",
        "identifier": "some-item",
        "url": "https://archive.org/details/other-item",
        "checked": "2026-12-31",
        "images": [],
    }
    with pytest.raises(CatalogError, match="details page"):
        validate_catalog(catalog)
    catalog["discs"][0]["archive_org_status"]["status"] = "probably-there"
    catalog["discs"][0]["archive_org_status"]["url"] = "https://archive.org/details/some-item"
    with pytest.raises(CatalogError, match="archive_org_status.status"):
        validate_catalog(catalog)


def test_merge_preserves_archive_org_status() -> None:
    hand = [
        {
            "id": "pcg-test",
            "title": "PC Gamer Test",
            "date": "2001-01",
            "status": "owned",
            "archive_org_status": {
                "status": "exact-match",
                "identifier": "pcgamer-coverdisc-2001-01",
                "url": "https://archive.org/details/pcgamer-coverdisc-2001-01",
                "checked": "2026-12-31",
                "images": [],
            },
            "image_files": [{"filename": "PCG9_9.ISO", "size_bytes": 10, "crc32": "DA110687"}],
        }
    ]
    scanned = [
        {
            "id": "pc-gamer-test",
            "title": "PC Gamer Test",
            "source_filename": "PCG9_9.ISO",
            "image_files": [
                {
                    "filename": "PCG9_9.ISO",
                    "size_bytes": 10,
                    "crc32": "DA110687",
                    "sha256": "b" * 64,
                }
            ],
            "indexed": True,
            "files": [],
        }
    ]
    merged = merge_discs(hand, scanned)
    assert merged[0]["archive_org_status"]["status"] == "exact-match"
    assert merged[0]["archive_org_status"]["identifier"] == "pcgamer-coverdisc-2001-01"


def test_scan_finds_disc_folders_under_wrapper(tmp_path: Path) -> None:
    from disc_catalog.catalog import find_scan_targets
    from disc_catalog.cli import main

    wrapper = tmp_path / "extracted" / "PC Gamer"
    wrapper.mkdir(parents=True)
    _disc_folder(wrapper, "PC Gamer July 1995")
    _disc_folder(wrapper, "PC Gamer Oct 1995")
    (wrapper / "PC Gamer Jan 1998").mkdir()  # empty placeholder, skipped
    folders, loose = find_scan_targets(tmp_path / "extracted")
    assert [folder.name for folder in folders] == [
        "PC Gamer July 1995",
        "PC Gamer Oct 1995",
    ]
    assert loose == []
    out = tmp_path / "catalog.json"
    assert (
        main(
            [
                "scan",
                str(tmp_path / "extracted"),
                "--out",
                str(out),
                "--listings-dir",
                str(tmp_path / "disc-files"),
            ]
        )
        == 0
    )
    catalog = json.loads(out.read_text(encoding="utf-8"))
    assert len(catalog["discs"]) == 2
    assert all(disc["indexed"] for disc in catalog["discs"])


def test_empty_scan_fails_loud_and_writes_nothing(tmp_path: Path, capsys) -> None:
    from disc_catalog.cli import main

    empty = tmp_path / "extracted" / "PC Gamer"
    empty.mkdir(parents=True)
    (empty / "PC Gamer Jan 1998").mkdir()
    out = tmp_path / "catalog.json"
    assert main(["scan", str(tmp_path / "extracted"), "--out", str(out)]) == 2
    assert not out.exists()
    err = capsys.readouterr().err
    assert "no disc folders or disc images found" in err
    assert str(tmp_path / "extracted") in err


def test_merge_generic_image_names_match_by_identity_not_filename() -> None:
    """Regression: the 2026-12-31 scan produced 52 discs from 45 folders.

    Generic image names (PC_GAMER.ISO, Image.iso) repeat across discs.
    Matching by filename attached the December scan to July, consumed
    it, and left the real July scan as a duplicate entry. Identity
    (CRC32 plus size) and folder title date must decide instead.
    """
    hand = [
        {
            "id": f"pcg-1995-{month:02d}",
            "title": title,
            "date": f"1995-{month:02d}",
            "status": "owned",
            "image_files": [{"filename": "PC_GAMER.ISO", "size_bytes": size, "crc32": crc}],
        }
        for month, title, size, crc in [
            (7, "PC Gamer July 1995", 300, "AAAA0001"),
            (10, "PC Gamer October 1995", 200, "AAAA0002"),
            (12, "PC Gamer December 1995", 100, "AAAA0003"),
        ]
    ]
    # Scanned in alphabetical folder order, as the real scan was.
    scanned = [
        {
            "id": slug,
            "title": folder,
            "source_filename": "PC_GAMER.ISO",
            "volume_label": f"VOL_{month}",
            "image_files": [
                {
                    "filename": "PC_GAMER.ISO",
                    "size_bytes": size,
                    "crc32": crc,
                    "sha256": f"{month:064d}",
                    "accounting": {"image_bytes": size},
                }
            ],
            "indexed": True,
            "files": [
                {
                    "path": f"DISC{month}/FILE.EXE",
                    "size_bytes": 10,
                    "category": "executable",
                    "is_directory": False,
                    "source_image": "PC_GAMER.ISO",
                }
            ],
        }
        for slug, folder, month, size, crc in [
            ("pc-gamer-dec-1995", "PC Gamer Dec 1995", 12, 100, "AAAA0003"),
            ("pc-gamer-july-1995", "PC Gamer July 1995", 7, 300, "AAAA0001"),
            ("pc-gamer-oct-1995", "PC Gamer Oct 1995", 10, 200, "AAAA0002"),
        ]
    ]
    merged = merge_discs(hand, scanned)
    assert len(merged) == 3, "no duplicate entries from generic image names"
    by_id = {disc["id"]: disc for disc in merged}
    for month in (7, 10, 12):
        disc = by_id[f"pcg-1995-{month:02d}"]
        assert disc["volume_label"] == f"VOL_{month}"
        assert disc["image_files"][0]["sha256"] == f"{month:064d}"
        assert (
            disc["image_files"][0]["accounting"]["image_bytes"]
            == disc["image_files"][0]["size_bytes"]
        )
        assert disc["files"][0]["path"] == f"DISC{month}/FILE.EXE"


def test_build_compacts_files_into_contents_summary() -> None:
    hand = [
        {
            "id": "pcg-test",
            "title": "PC Gamer Test",
            "date": "2001-01",
            "status": "owned",
            "image_files": [{"filename": "PCG9_9.ISO", "size_bytes": 10, "crc32": "DA110687"}],
        }
    ]
    scanned = [
        {
            "id": "pc-gamer-test",
            "title": "PC Gamer Test",
            "source_filename": "PCG9_9.ISO",
            "image_files": [
                {
                    "filename": "PCG9_9.ISO",
                    "size_bytes": 10,
                    "crc32": "DA110687",
                    "sha256": "b" * 64,
                }
            ],
            "indexed": True,
            "files": [
                {
                    "path": "DEMOS",
                    "size_bytes": 2048,
                    "category": "other",
                    "is_directory": True,
                    "source_image": "PCG9_9.ISO",
                },
                {
                    "path": "DEMOS/GAME.EXE",
                    "size_bytes": 100,
                    "category": "executable",
                    "is_directory": False,
                    "source_image": "PCG9_9.ISO",
                },
                {
                    "path": "README.TXT",
                    "size_bytes": 5,
                    "category": "docs",
                    "is_directory": False,
                    "source_image": "PCG9_9.ISO",
                },
            ],
        }
    ]
    catalog, _ = build_catalog(hand, scanned, source="test")
    disc = catalog["discs"][0]
    assert disc["files"] == [], "raw listing does not ship in the catalog bundle"
    assert disc["files_indexed"] == 3
    assert disc["listing_file"] == "disc-files/pcg-test.json"
    summary = disc["contents_summary"]
    assert summary["granularity"] == "top-level"
    assert summary["total_files"] == 2
    assert summary["total_directories"] == 1
    top = {entry["name"]: entry for entry in summary["top_level"]}
    assert top["DEMOS"]["kind"] == "folder" and top["DEMOS"]["files"] == 1
    assert top["README.TXT"]["kind"] == "file"
