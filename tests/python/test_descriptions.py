"""Content descriptions, on-disc text extraction, issue derivation."""

import json
from pathlib import Path

import pytest
from iso_fixture import make_iso

from disc_catalog.catalog import (
    CatalogError,
    derive_issue_code,
    extract_description_text,
    scan_iso,
    summarize_contents,
    validate_catalog,
)
from disc_catalog.descriptions import (
    DescriptionError,
    apply_descriptions,
    describe,
    description_coverage,
    load_descriptions,
)

ENTRY = {
    "pattern": "BCRACERS",
    "title": "BC Racers demo",
    "kind": "demo",
    "confidence": "confirmed",
    "basis": "BCRACERS.EXE inside",
}


def test_load_descriptions_validates(tmp_path: Path) -> None:
    good = tmp_path / "descriptions.json"
    good.write_text(json.dumps({"entries": [ENTRY]}), encoding="utf-8")
    entries = load_descriptions(good)
    assert entries[0]["pattern"] == "BCRACERS"
    assert load_descriptions(tmp_path / "missing.json") == []

    for bad_entry in (
        {**ENTRY, "kind": "game"},
        {**ENTRY, "confidence": "sure"},
        {**ENTRY, "basis": ""},
        {**ENTRY, "title": " "},
        {**ENTRY, "match": "glob"},
        {**ENTRY, "match": "regex", "pattern": "([bad"},
    ):
        bad = tmp_path / "bad.json"
        bad.write_text(json.dumps({"entries": [bad_entry]}), encoding="utf-8")
        with pytest.raises(DescriptionError):
            load_descriptions(bad)

    duplicate = tmp_path / "duplicate.json"
    duplicate.write_text(json.dumps({"entries": [ENTRY, ENTRY]}), encoding="utf-8")
    with pytest.raises(DescriptionError, match="duplicate"):
        load_descriptions(duplicate)


def test_describe_exact_before_regex_and_stem_template() -> None:
    entries = [
        {
            "pattern": "^.+DEMO$",
            "match": "regex",
            "title": "{stem} demo (unidentified)",
            "kind": "demo",
            "confidence": "unknown",
            "basis": "Folder name ends in DEMO; game not identified",
        },
        {**ENTRY, "match": "exact"},
        {
            "pattern": "BCRACERS",
            "match": "regex",
            "title": "Wrong regex title",
            "kind": "other",
            "confidence": "unknown",
            "basis": "Must lose to the exact entry",
        },
    ]
    assert describe("bcracers", entries)["title"] == "BC Racers demo"
    generic = describe("XYZDEMO", entries)
    assert generic["title"] == "XYZ demo (unidentified)"
    assert generic["confidence"] == "unknown"
    assert describe("NOPE", entries) is None


def _summary() -> dict:
    return summarize_contents(
        [
            {
                "path": "BCRACERS/BCRACERS.EXE",
                "size_bytes": 100,
                "is_directory": False,
                "category": "executable",
                "source_image": "DISC.ISO",
                "description_text": None,
            },
            {
                "path": "MYSTERY/DATA.BIN",
                "size_bytes": 50,
                "is_directory": False,
                "category": "game-data",
                "source_image": "DISC.ISO",
                "description_text": "On-disc readme line",
            },
        ]
    )


def test_apply_descriptions_and_coverage() -> None:
    summary = _summary()
    apply_descriptions(summary, [{**ENTRY, "match": "exact"}], authoritative=True)
    rows = {row["name"]: row for row in summary["top_level"]}
    assert rows["BCRACERS"]["description"]["title"] == "BC Racers demo"
    # Unidentified stays null; on-disc text is kept in its own field.
    assert rows["MYSTERY"]["description"] is None
    assert rows["MYSTERY"]["on_disc_text"] == "On-disc readme line"
    coverage = description_coverage([{"contents_summary": summary}])
    assert coverage["total_rows"] == 2
    assert coverage["total_bytes"] == 150
    assert coverage["by_confidence"]["confirmed"] == {"rows": 1, "bytes": 100}
    assert coverage["by_confidence"]["unidentified"] == {"rows": 1, "bytes": 50}


def test_mapping_edit_and_removal_win_on_rebuild() -> None:
    summary = _summary()
    apply_descriptions(summary, [{**ENTRY, "match": "exact"}], authoritative=True)
    edited = {**ENTRY, "match": "exact", "title": "BC Racers (edited)"}
    apply_descriptions(summary, [edited], authoritative=True)
    row = next(r for r in summary["top_level"] if r["name"] == "BCRACERS")
    assert row["description"]["title"] == "BC Racers (edited)"
    apply_descriptions(summary, [], authoritative=True)
    assert row["description"] is None


def test_extract_description_text() -> None:
    raw = b"\r\n====\r\n  Terminal Velocity demo  \r\n| Requires VGA |\r\nx\r\n"
    assert extract_description_text(raw) == "Terminal Velocity demo Requires VGA"
    assert extract_description_text(b"\x00\x01\x02") is None
    assert extract_description_text(b"<html><body>Demo readme here</body></html>") == (
        "Demo readme here"
    )
    long_text = extract_description_text(("word " * 200).encode("ascii"))
    assert long_text is not None and len(long_text) <= 240


def test_scan_extracts_on_disc_text(tmp_path: Path) -> None:
    image = make_iso(
        tmp_path / "disc.iso",
        readme_text=b"PC Gamer test disc readme\nSecond line here\n",
        demo_text=b"FILE_ID.DIZ\nGame demo description line\n",
    )
    record = scan_iso(image, lambda message: None)
    by_path = {item["path"]: item for item in record["files"]}
    assert by_path["README.TXT"]["description_text"].startswith("PC Gamer test disc")
    assert "Game demo description" in by_path["DEMOS/FILE_ID.DIZ"]["description_text"]
    summary = summarize_contents(record["files"])
    rows = {row["name"]: row for row in summary["top_level"]}
    assert "Game demo description" in rows["DEMOS"]["on_disc_text"]
    assert summary["total_entries"] == summary["total_files"] + summary["total_directories"]


def test_derive_issue_code_from_archive_org() -> None:
    disc = {
        "issue_code": None,
        "archive_org_status": {"their_filename": "1995-07_Disc_8.iso", "images": []},
    }
    derive_issue_code(disc)
    assert disc["issue_code"] == "Disc 8"
    assert disc["issue_code_source"] == "archive-org"

    issue = {
        "issue_code": None,
        "archive_org_status": {"their_filename": "PCG_Issue_145.iso", "images": []},
    }
    derive_issue_code(issue)
    assert issue["issue_code"] == "Issue 145"

    filename = {"issue_code": "PCG7_1", "archive_org_status": {}}
    derive_issue_code(filename)
    assert filename["issue_code"] == "PCG7_1"
    assert filename["issue_code_source"] == "filename"

    unknown = {"issue_code": None, "archive_org_status": {"their_filename": "disc.iso"}}
    derive_issue_code(unknown)
    assert unknown["issue_code"] is None
    assert unknown["issue_code_source"] is None


def test_validation_rejects_unreconciled_counts() -> None:
    summary = _summary()
    summary["total_entries"] += 1
    catalog = {
        "schema_version": 4,
        "discs": [
            {"id": "x", "files_indexed": summary["total_entries"], "contents_summary": summary}
        ],
    }
    with pytest.raises(CatalogError, match="files plus directories"):
        validate_catalog(catalog)


def test_curated_link_validation() -> None:
    from disc_catalog.descriptions import validate_description

    linked = {
        **ENTRY,
        "link": {"url": "https://www.mobygames.com/game/1/bc-racers/", "source": "MobyGames"},
    }
    assert validate_description(linked, "x")["link"]["source"] == "MobyGames"
    for bad in (
        {**linked, "confidence": "likely"},
        {**ENTRY, "link": {"url": "https://example.com/x", "source": "MobyGames"}},
        {**ENTRY, "link": {"url": "https://www.mobygames.com/game/1/", "source": "IGN"}},
        {**ENTRY, "link": {"url": "http://www.mobygames.com/game/1/", "source": "MobyGames"}},
    ):
        with pytest.raises(DescriptionError):
            validate_description(bad, "x")


def test_derive_contents_sections_and_coverage() -> None:
    from disc_catalog.descriptions import derive_contents

    def row(name: str, kind: str, confidence: str) -> dict:
        return {
            "name": name,
            "description": {
                "title": f"{name} title",
                "kind": kind,
                "confidence": confidence,
                "basis": "evidence",
            },
        }

    summary = {
        "top_level": [
            row("GAME", "demo", "confirmed"),
            row("MAYBE", "demo", "likely"),
            row("UNK", "demo", "unknown"),
            row("ADDON", "other", "confirmed"),
            row("MOVIE", "video", "likely"),
            row("PATCHES", "patch", "confirmed"),
            row("ELINK", "interface", "confirmed"),
            row("DX", "redistributable", "confirmed"),
            row("README.TXT", "docs", "confirmed"),
            {"name": "MYSTERY", "description": None},
        ]
    }
    derived = derive_contents(summary)
    assert [i["name"] for i in derived["demos"]] == ["GAME", "MAYBE"]
    assert [i["name"] for i in derived["extras"]] == ["ADDON", "MOVIE"]
    assert [i["name"] for i in derived["patches"]] == ["PATCHES"]
    assert derived["identified"] == 8
    assert derived["top_level_total"] == 10
    assert derive_contents(None) is None
