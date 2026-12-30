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
from datetime import date
from pathlib import Path
from typing import Any

from .classify import classify
from .iso9660 import parse_iso

SCHEMA_VERSION = 2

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
    return {
        "id": slugify(path.stem),
        "title": image.volume_label or path.stem,
        "source_filename": path.name,
        "sha256": sha256,
        "size_bytes": path.stat().st_size,
        "volume_label": image.volume_label or None,
        "indexed": True,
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
    by_name = {
        disc["source_filename"].lower(): i
        for i, disc in enumerate(scanned_discs)
        if disc.get("source_filename")
    }
    for hand in hand_discs:
        disc = normalize_disc(hand)
        match_index = None
        if disc.get("sha256") and disc["sha256"] in by_hash:
            match_index = by_hash[disc["sha256"]]
        elif disc.get("source_filename"):
            match_index = by_name.get(disc["source_filename"].lower())
        if match_index is not None and match_index not in used_scans:
            used_scans.add(match_index)
            scanned = scanned_discs[match_index]
            for field_name in HAND_FIELDS:
                if _is_blank(disc.get(field_name)) and not _is_blank(scanned.get(field_name)):
                    disc[field_name] = scanned[field_name]
            for field_name in ("source_filename", "sha256", "size_bytes", "volume_label"):
                if _is_blank(disc.get(field_name)):
                    disc[field_name] = scanned.get(field_name)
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
