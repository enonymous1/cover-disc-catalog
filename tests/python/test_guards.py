"""Repo guard tests: standing rules encoded so they cannot drift."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKIP_DIRS = {".git", "node_modules", "dist", "screenshots", "__pycache__", ".venv"}
TEXT_SUFFIXES = {
    ".md",
    ".py",
    ".ts",
    ".tsx",
    ".js",
    ".mjs",
    ".json",
    ".yml",
    ".yaml",
    ".toml",
    ".html",
    ".css",
    ".txt",
    ".gitignore",
}
EM_DASH = "\u2014"


def _text_files() -> list[Path]:
    files = []
    for path in ROOT.rglob("*"):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.is_file() and (path.suffix in TEXT_SUFFIXES or path.name == ".gitignore"):
            if path.name == "package-lock.json":
                continue
            files.append(path)
    return files


def test_no_em_dashes_in_repo_copy() -> None:
    offenders = [
        str(path.relative_to(ROOT))
        for path in _text_files()
        if EM_DASH in path.read_text(encoding="utf-8", errors="ignore")
    ]
    assert offenders == []


def test_disc_images_are_gitignored() -> None:
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    for pattern in ("*.iso", "*.bin", "*.cue", "*.7z", "*.img", "*.chd"):
        assert pattern in gitignore, f".gitignore is missing {pattern}"


def test_collection_catalog_is_honest() -> None:
    import json

    catalog = json.loads((ROOT / "public" / "catalog.json").read_text(encoding="utf-8"))
    assert catalog["schema_version"] == 3
    assert catalog["source"] == "collection"
    discs = catalog["discs"]
    assert len(discs) == 45
    owned = [disc for disc in discs if disc["status"] == "owned"]
    missing = [disc for disc in discs if disc["status"] == "missing"]
    assert len(owned) == 40
    assert len(missing) == 5
    assert {disc["date"] for disc in missing} == {
        "1998-01",
        "1999-03",
        "2000-06",
        "2001-01",
        "2005-02",
    }
    for disc in discs:
        # Exact image data comes from the listing and manifest; file
        # listings inside the images are still not invented.
        assert disc["sha256"] is None
        assert disc["files"] == []
        assert disc["archive_url"].startswith("https://archive.org/")
    assert sum(disc["size_bytes"] for disc in owned) == 28_073_021_319
    assert sum(disc["archive"]["archive_bytes"] for disc in owned) == 21_346_092_151
    assert sum(1 for disc in owned if disc["format"] == "iso") == 20
    assert sum(1 for disc in owned if disc["format"] == "bin-cue") == 20
    assert {disc["id"] for disc in owned if disc["multi_image"]} == {
        "pcg-1997-12",
        "pcg-1998-10",
    }
    for disc in owned:
        assert disc["approx_size_mb"] > 0
        assert disc["size_bytes"] > 0
        assert disc["image_files"]
        assert all(item["crc32"] for item in disc["image_files"])
        assert disc["archive"]["test_result"] == "pass"
        assert len(disc["archive"]["sha256"]) == 64
    for disc in missing:
        assert disc["approx_size_mb"] is None
        assert disc["size_bytes"] is None
        assert disc["image_files"] == []
        assert disc["archive"] is None
    # Contents are cataloged only where a source lists them.
    cataloged = {disc["id"] for disc in discs if disc["demos"]}
    assert cataloged == {"pcg-1996-11", "pcg-2001-04"}
