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


def test_seed_catalog_is_honest() -> None:
    import json

    catalog = json.loads((ROOT / "public" / "catalog.json").read_text(encoding="utf-8"))
    assert catalog["source"] == "seed"
    assert len(catalog["discs"]) == 5
    for disc in catalog["discs"]:
        # Seed discs carry no invented sizes, hashes, or file listings.
        assert disc["sha256"] is None
        assert disc["size_bytes"] is None
        assert disc["files"] == []
        assert disc["archive_url"].startswith("https://archive.org/")
