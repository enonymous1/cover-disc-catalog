"""Catalog schema, validation, and the hand-metadata merge.

The catalog JSON is the data contract between the Python indexer and the
React viewer. Hand-edited metadata (issue, date, demos, notes, and so
on) is never overwritten by a scan: the indexer fills blanks only and
preserves hand fields exactly on every re-run.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from .classify import classify
from .iso9660 import IsoError, parse_iso

SCHEMA_VERSION = 3

HAND_FIELDS = (
    "issue",
    "title",
    "date",
    "status",
    "approx_size_mb",
    "demos",
    "extras",
    "patches",
    "archive_url",
    "notes",
)
LIST_FIELDS = ("demos", "extras", "patches")
_ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}(?:-\d{2})?$")
_HASH_RE = re.compile(r"^[0-9a-f]{64}$")
_CRC_RE = re.compile(r"^[0-9A-Fa-f]{8}$")
# Filename stems that plainly encode volume and issue, for example
# PCG5_7, PCGAMER3_12, PCGAMER4_1A (disc A), PCG3_9_1 (disc 1 of 2).
_ISSUE_CODE_RE = re.compile(r"^PCG(?:AMER)?[0-9]+_[0-9]+[A-Za-z]?(?:_[0-9]+)?$")
IMAGE_SUFFIXES = (".iso", ".bin", ".cue")


def issue_code_from_filename(filename: str) -> str | None:
    """Return the filename stem when it plainly encodes volume/issue."""
    stem = Path(filename).stem
    return stem if _ISSUE_CODE_RE.match(stem) else None


def image_format(filenames: list[str]) -> str | None:
    suffixes = {Path(name).suffix.lower() for name in filenames}
    if ".bin" in suffixes or ".cue" in suffixes:
        return "bin-cue"
    if ".iso" in suffixes:
        return "iso"
    return None


class CatalogError(ValueError):
    """Raised when catalog or metadata data fails validation."""


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "disc"


def _is_blank(value: Any) -> bool:
    return value is None or value == "" or value == []


def validate_disc(disc: dict[str, Any], where: str) -> None:
    disc_id = disc.get("id")
    if not isinstance(disc_id, str) or not _ID_RE.match(disc_id):
        raise CatalogError(f"{where}: id must be a lowercase slug, got {disc_id!r}")
    raw_date = disc.get("date")
    if raw_date is not None:
        if not isinstance(raw_date, str) or not _DATE_RE.match(raw_date):
            raise CatalogError(f"{where}: date must be YYYY-MM or YYYY-MM-DD, got {raw_date!r}")
        parts = [int(part) for part in raw_date.split("-")]
        try:
            date(parts[0], parts[1], parts[2] if len(parts) == 3 else 1)
        except ValueError as exc:
            raise CatalogError(f"{where}: invalid date {raw_date!r}: {exc}") from exc
    for field_name in LIST_FIELDS:
        value = disc.get(field_name, [])
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise CatalogError(f"{where}: {field_name} must be a list of strings")
    archive_url = disc.get("archive_url")
    if archive_url is not None and not (
        isinstance(archive_url, str) and archive_url.startswith("https://")
    ):
        raise CatalogError(f"{where}: archive_url must be an https URL, got {archive_url!r}")
    sha256 = disc.get("sha256")
    if sha256 is not None and not (isinstance(sha256, str) and _HASH_RE.match(sha256)):
        raise CatalogError(f"{where}: sha256 must be 64 lowercase hex characters")
    size = disc.get("size_bytes")
    if size is not None and (not isinstance(size, int) or isinstance(size, bool) or size < 0):
        raise CatalogError(f"{where}: size_bytes must be a non-negative integer")
    status = disc.get("status", "owned")
    if status not in ("owned", "missing"):
        raise CatalogError(f"{where}: status must be 'owned' or 'missing', got {status!r}")
    approx = disc.get("approx_size_mb")
    if approx is not None and (
        isinstance(approx, bool) or not isinstance(approx, (int, float)) or approx <= 0
    ):
        raise CatalogError(f"{where}: approx_size_mb must be a positive number")
    if disc.get("format") not in (None, "iso", "bin-cue"):
        raise CatalogError(f"{where}: format must be 'iso', 'bin-cue', or null")
    if disc.get("issue_code") is not None and not isinstance(disc["issue_code"], str):
        raise CatalogError(f"{where}: issue_code must be a string or null")
    if disc.get("multi_image") is not None and not isinstance(disc["multi_image"], bool):
        raise CatalogError(f"{where}: multi_image must be a boolean")
    image_files = disc.get("image_files", [])
    if not isinstance(image_files, list):
        raise CatalogError(f"{where}: image_files must be a list")
    for item in image_files:
        if not isinstance(item, dict) or not isinstance(item.get("filename"), str):
            raise CatalogError(f"{where}: image_files entries need a filename")
        item_size = item.get("size_bytes")
        if not isinstance(item_size, int) or isinstance(item_size, bool) or item_size < 0:
            raise CatalogError(f"{where}: image file size_bytes must be a non-negative integer")
        crc = item.get("crc32")
        if crc is not None and not (isinstance(crc, str) and _CRC_RE.match(crc)):
            raise CatalogError(f"{where}: crc32 must be 8 hex characters")
        item_hash = item.get("sha256")
        if item_hash is not None and not (isinstance(item_hash, str) and _HASH_RE.match(item_hash)):
            raise CatalogError(f"{where}: image file sha256 must be 64 lowercase hex characters")
    archive = disc.get("archive")
    if archive is not None:
        if not isinstance(archive, dict):
            raise CatalogError(f"{where}: archive must be an object or null")
        archive_bytes = archive.get("archive_bytes")
        if (
            not isinstance(archive_bytes, int)
            or isinstance(archive_bytes, bool)
            or archive_bytes < 0
        ):
            raise CatalogError(f"{where}: archive_bytes must be a non-negative integer")
        ratio = archive.get("ratio_pct")
        if ratio is not None and (
            isinstance(ratio, bool) or not isinstance(ratio, (int, float)) or ratio < 0
        ):
            raise CatalogError(f"{where}: ratio_pct must be a non-negative number")
        archive_hash = archive.get("sha256")
        if archive_hash is not None and not (
            isinstance(archive_hash, str) and _HASH_RE.match(archive_hash)
        ):
            raise CatalogError(f"{where}: archive sha256 must be 64 lowercase hex characters")
        if archive.get("test_result") not in (None, "pass", "fail"):
            raise CatalogError(f"{where}: archive test_result must be 'pass', 'fail', or null")


def validate_catalog(catalog: dict[str, Any]) -> list[str]:
    """Validate a catalog document. Returns warnings (duplicate hashes).

    Duplicate ids and malformed fields fail loud. Duplicate hashes are
    flagged as warnings and marked on the discs, never silently merged:
    two files with identical content are a fact the owner should see.
    """
    if catalog.get("schema_version") != SCHEMA_VERSION:
        raise CatalogError(
            f"schema_version must be {SCHEMA_VERSION}, got {catalog.get('schema_version')!r}"
        )
    discs = catalog.get("discs")
    if not isinstance(discs, list):
        raise CatalogError("catalog discs must be a list")
    seen_ids: dict[str, int] = {}
    seen_hashes: dict[str, str] = {}
    warnings: list[str] = []
    for index, disc in enumerate(discs):
        where = f"discs[{index}] ({disc.get('id', '?')})"
        if not isinstance(disc, dict):
            raise CatalogError(f"{where}: disc must be an object")
        validate_disc(disc, where)
        if disc["id"] in seen_ids:
            raise CatalogError(f"duplicate disc id: {disc['id']}")
        seen_ids[disc["id"]] = index
        sha256 = disc.get("sha256")
        if sha256:
            if sha256 in seen_hashes:
                warnings.append(
                    f"duplicate hash: {disc['id']} has the same SHA-256 as "
                    f"{seen_hashes[sha256]} (kept as separate entries)"
                )
                disc["duplicate_hash"] = True
            else:
                seen_hashes[sha256] = disc["id"]
    return warnings


def normalize_disc(raw: dict[str, Any]) -> dict[str, Any]:
    """Return a disc with stable field order and defaults applied."""
    disc: dict[str, Any] = {"id": raw.get("id")}
    for field_name in HAND_FIELDS:
        if field_name in LIST_FIELDS:
            disc[field_name] = list(raw.get(field_name) or [])
        elif field_name == "status":
            disc[field_name] = raw.get(field_name) or "owned"
        else:
            disc[field_name] = raw.get(field_name)
    disc["source_filename"] = raw.get("source_filename")
    disc["sha256"] = raw.get("sha256")
    disc["size_bytes"] = raw.get("size_bytes")
    disc["format"] = raw.get("format")
    disc["issue_code"] = raw.get("issue_code")
    image_files = raw.get("image_files")
    disc["image_files"] = list(image_files) if isinstance(image_files, list) else []
    disc["multi_image"] = bool(raw.get("multi_image", False))
    disc["archive"] = raw.get("archive")
    disc["volume_label"] = raw.get("volume_label")
    disc["indexed"] = bool(raw.get("indexed", False))
    if raw.get("duplicate_hash"):
        disc["duplicate_hash"] = True
    files = raw.get("files")
    disc["files"] = list(files) if isinstance(files, list) else []
    return disc


def sha256_file(path: Path, progress: Callable[[int, int], None] | None = None) -> str:
    digest = hashlib.sha256()
    total = path.stat().st_size
    done = 0
    with open(path, "rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
            done += len(chunk)
            if progress is not None:
                progress(done, total)
    return digest.hexdigest()


def scan_iso(path: Path, log: Callable[[str], None]) -> dict[str, Any]:
    """Index one ISO file into a disc record (machine fields only)."""
    last_percent = -10

    def progress(done: int, total: int) -> None:
        nonlocal last_percent
        percent = int(done * 100 / total) if total else 100
        if percent >= last_percent + 10:
            last_percent = percent
            log(f"    hashing {path.name}: {percent}%")

    sha256 = sha256_file(path, progress)
    image = parse_iso(path)
    files = [
        {
            "path": item.path,
            "size_bytes": item.size_bytes,
            "modified": item.modified,
            "category": classify(item.path),
            "is_directory": item.is_directory,
        }
        for item in image.files
    ]
    fmt = image_format([path.name])
    return {
        "id": slugify(path.stem),
        "title": image.volume_label or path.stem,
        "source_filename": path.name,
        "sha256": sha256,
        "size_bytes": path.stat().st_size,
        "format": fmt,
        "issue_code": issue_code_from_filename(path.name),
        "image_files": [
            {
                "filename": path.name,
                "size_bytes": path.stat().st_size,
                "crc32": None,
                "sha256": sha256,
                "modified": None,
            }
        ],
        "multi_image": False,
        "archive": None,
        "volume_label": image.volume_label or None,
        "indexed": True,
        "files": files,
    }


def scan_disc_folder(folder: Path, log: Callable[[str], None]) -> dict[str, Any]:
    """Inventory one disc folder holding ISO or BIN/CUE image files.

    Every image file is hashed. The directory tree is parsed from the
    first parseable ISO or BIN image; if none parses, the record still
    carries the exact inventory with indexed=False.
    """
    images = sorted(
        (p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES),
        key=lambda p: p.name.lower(),
    )
    if not images:
        raise IsoError(f"{folder}: no disc image files")
    image_files = []
    for image_path in images:
        digest = sha256_file(image_path)
        stat = image_path.stat()

        modified = datetime.fromtimestamp(stat.st_mtime, tz=UTC).strftime("%Y-%m-%dT%H:%M:%S")
        image_files.append(
            {
                "filename": image_path.name,
                "size_bytes": stat.st_size,
                "crc32": None,
                "sha256": digest,
                "modified": modified,
            }
        )
        log(f"    {image_path.name}: {stat.st_size} bytes, sha256 {digest[:12]}...")
    data_images = [p for p in images if p.suffix.lower() in (".iso", ".bin")]
    volume_label = None
    files: list[dict[str, Any]] = []
    indexed = False
    for image_path in data_images:
        try:
            image = parse_iso(image_path)
        except IsoError as exc:
            log(f"    {image_path.name}: tree not parsed ({exc})")
            continue
        volume_label = image.volume_label or None
        files = [
            {
                "path": item.path,
                "size_bytes": item.size_bytes,
                "modified": item.modified,
                "category": classify(item.path),
                "is_directory": item.is_directory,
            }
            for item in image.files
        ]
        indexed = True
        break
    issue_code = next((code for p in images if (code := issue_code_from_filename(p.name))), None)
    single = len(data_images) == 1
    return {
        "id": slugify(folder.name),
        "title": folder.name,
        "source_filename": data_images[0].name if data_images else images[0].name,
        "sha256": image_files[images.index(data_images[0])]["sha256"] if single else None,
        "size_bytes": sum(item["size_bytes"] for item in image_files),
        "format": image_format([p.name for p in images]),
        "issue_code": issue_code,
        "image_files": image_files,
        "multi_image": len(data_images) > 1,
        "archive": None,
        "volume_label": volume_label,
        "indexed": indexed,
        "files": files,
    }


def merge_discs(
    hand_discs: list[dict[str, Any]], scanned_discs: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Merge scanned records into hand metadata, filling blanks only.

    Matching is by SHA-256 when the hand record carries one, otherwise by
    source filename. Hand fields are preserved exactly; a scanned value
    only lands where the hand record is blank. Hand discs with no scan
    and scanned discs with no hand record both survive.
    """
    merged: list[dict[str, Any]] = []
    used_scans: set[int] = set()
    by_hash = {disc["sha256"]: i for i, disc in enumerate(scanned_discs) if disc.get("sha256")}
    by_name: dict[str, int] = {}
    by_title: dict[str, int] = {}
    for i, disc in enumerate(scanned_discs):
        names = [disc.get("source_filename")] + [
            item.get("filename") for item in disc.get("image_files", [])
        ]
        for name in names:
            if name:
                by_name.setdefault(name.lower(), i)
        if disc.get("title"):
            by_title.setdefault(disc["title"].lower(), i)
    for hand in hand_discs:
        disc = normalize_disc(hand)
        match_index = None
        if disc.get("sha256") and disc["sha256"] in by_hash:
            match_index = by_hash[disc["sha256"]]
        if match_index is None:
            hand_names = [disc.get("source_filename")] + [
                item.get("filename") for item in disc.get("image_files", [])
            ]
            for name in hand_names:
                if name and name.lower() in by_name:
                    match_index = by_name[name.lower()]
                    break
        if match_index is None and disc.get("title"):
            match_index = by_title.get(disc["title"].lower())
        if match_index is not None and match_index not in used_scans:
            used_scans.add(match_index)
            scanned = scanned_discs[match_index]
            for field_name in HAND_FIELDS:
                if _is_blank(disc.get(field_name)) and not _is_blank(scanned.get(field_name)):
                    disc[field_name] = scanned[field_name]
            for field_name in (
                "source_filename",
                "sha256",
                "size_bytes",
                "format",
                "issue_code",
                "volume_label",
            ):
                if _is_blank(disc.get(field_name)):
                    disc[field_name] = scanned.get(field_name)
            if not disc.get("image_files"):
                disc["image_files"] = scanned.get("image_files", [])
                disc["multi_image"] = bool(scanned.get("multi_image", False))
            if scanned.get("indexed"):
                disc["indexed"] = True
                disc["files"] = scanned.get("files", [])
        merged.append(disc)
    for index, scanned in enumerate(scanned_discs):
        if index not in used_scans:
            merged.append(normalize_disc(scanned))
    merged.sort(key=lambda disc: (disc.get("date") or "9999", disc["id"]))
    return merged


def build_catalog(
    hand_discs: list[dict[str, Any]],
    scanned_discs: list[dict[str, Any]],
    source: str,
) -> tuple[dict[str, Any], list[str]]:
    catalog = {
        "schema_version": SCHEMA_VERSION,
        "source": source,
        "discs": merge_discs(hand_discs, scanned_discs),
    }
    warnings = validate_catalog(catalog)
    catalog["warnings"] = warnings
    return catalog, warnings
