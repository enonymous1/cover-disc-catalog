"""Catalog schema, validation, and the hand-metadata merge.

The catalog JSON is the data contract between the Python indexer and the
React viewer. Hand-edited metadata (issue, date, demos, notes, and so
on) is never overwritten by a scan: the indexer fills blanks only and
preserves hand fields exactly on every re-run.
"""

from __future__ import annotations

import hashlib
import re
import zlib
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from .classify import classify
from .cue import CueError, parse_cue
from .descriptions import (
    DescriptionError,
    apply_descriptions,
    derive_contents,
    validate_description,
)
from .iso9660 import IsoError, hash_iso_file, parse_iso, read_iso_file

SCHEMA_VERSION = 4
# Duplicate detection hashes file contents only for same-size candidates
# across discs, up to this per-file cap. Larger files are reported as
# not hashed, never silently treated as unique.
DUPLICATE_HASH_CAP_BYTES = 64 * 1024 * 1024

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
_MD5_RE = re.compile(r"^[0-9a-f]{32}$")
_SHA1_RE = re.compile(r"^[0-9a-f]{40}$")
ARCHIVE_ORG_STATUSES = (
    "unknown",
    "exact-match",
    "different-rip",
    "mixed",
    "available",
    "not-found",
)
ARCHIVE_ORG_IMAGE_STATUSES = ("exact-match", "different-rip", "not-found")
_IDENTIFIER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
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


def _validate_archive_org_entry(entry: dict[str, Any], where: str) -> None:
    """Identifier, URL, checked date, and their-file fields must agree.

    The URL is never free-form: when an identifier is recorded the URL
    must be that item's archive.org details page, so a deep link cannot
    silently point somewhere else.
    """
    identifier = entry.get("identifier")
    if identifier is not None and not (
        isinstance(identifier, str) and _IDENTIFIER_RE.match(identifier)
    ):
        raise CatalogError(f"{where}: identifier is malformed, got {identifier!r}")
    url = entry.get("url")
    if url is not None and not (isinstance(url, str) and url.startswith("https://")):
        raise CatalogError(f"{where}: url must be an https URL or null")
    if identifier is not None and url != f"https://archive.org/details/{identifier}":
        raise CatalogError(f"{where}: url must be the details page for identifier {identifier!r}")
    if identifier is None and url is not None and entry.get("status") not in (None, "unknown"):
        raise CatalogError(f"{where}: url recorded without an identifier")
    checked = entry.get("checked")
    if checked is not None:
        if not isinstance(checked, str) or not _DATE_RE.match(checked):
            raise CatalogError(f"{where}: checked must be YYYY-MM-DD or null")
        parts = [int(part) for part in checked.split("-")]
        try:
            date(parts[0], parts[1], parts[2] if len(parts) == 3 else 1)
        except ValueError as exc:
            raise CatalogError(f"{where}: invalid checked date {checked!r}: {exc}") from exc
    if entry.get("note") is not None and not isinstance(entry["note"], str):
        raise CatalogError(f"{where}: note must be a string or null")
    if entry.get("their_filename") is not None and not isinstance(entry["their_filename"], str):
        raise CatalogError(f"{where}: their_filename must be a string or null")
    their_size = entry.get("their_size_bytes")
    if their_size is not None and (
        not isinstance(their_size, int) or isinstance(their_size, bool) or their_size < 0
    ):
        raise CatalogError(f"{where}: their_size_bytes must be a non-negative integer or null")
    their_crc = entry.get("their_crc32")
    if their_crc is not None and not (isinstance(their_crc, str) and _CRC_RE.match(their_crc)):
        raise CatalogError(f"{where}: their_crc32 must be 8 hex characters or null")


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
    if disc.get("issue_code_source") not in (None, "filename", "archive-org"):
        raise CatalogError(f"{where}: issue_code_source must be filename, archive-org, or null")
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
        for hash_field, pattern, length in (("md5", _MD5_RE, 32), ("sha1", _SHA1_RE, 40)):
            value = item.get(hash_field)
            if value is not None and not (isinstance(value, str) and pattern.match(value)):
                raise CatalogError(
                    f"{where}: image file {hash_field} must be {length} lowercase hex characters"
                )
        accounting = item.get("accounting")
        if accounting is not None:
            if not isinstance(accounting, dict):
                raise CatalogError(f"{where}: image accounting must be an object or null")
            for key in (
                "image_bytes",
                "file_bytes_on_disc",
                "padding_bytes",
                "sector_count",
                "sector_size",
            ):
                value = accounting.get(key)
                if value is not None and (
                    not isinstance(value, int) or isinstance(value, bool) or value < 0
                ):
                    raise CatalogError(f"{where}: accounting {key} must be a non-negative integer")
    track_layout = disc.get("track_layout")
    if track_layout is not None and not isinstance(track_layout, list):
        raise CatalogError(f"{where}: track_layout must be a list or null")
    archive_org = disc.get("archive_org_status")
    if archive_org is not None:
        if (
            not isinstance(archive_org, dict)
            or archive_org.get("status") not in ARCHIVE_ORG_STATUSES
        ):
            raise CatalogError(
                f"{where}: archive_org_status.status must be one of {ARCHIVE_ORG_STATUSES}"
            )
        _validate_archive_org_entry(archive_org, f"{where}: archive_org_status")
        images = archive_org.get("images", [])
        if not isinstance(images, list):
            raise CatalogError(f"{where}: archive_org_status.images must be a list")
        for entry in images:
            if not isinstance(entry, dict) or not isinstance(entry.get("filename"), str):
                raise CatalogError(f"{where}: archive_org_status.images entries need a filename")
            if entry.get("status") not in ARCHIVE_ORG_IMAGE_STATUSES:
                raise CatalogError(
                    f"{where}: archive_org_status image status must be one of "
                    f"{ARCHIVE_ORG_IMAGE_STATUSES}"
                )
            _validate_archive_org_entry(entry, f"{where}: archive_org_status image")
    if disc.get("archive_file") is not None and not isinstance(disc["archive_file"], str):
        raise CatalogError(f"{where}: archive_file must be a string or null")
    scan_errors = disc.get("scan_errors", [])
    if not isinstance(scan_errors, list) or not all(isinstance(e, str) for e in scan_errors):
        raise CatalogError(f"{where}: scan_errors must be a list of strings")
    files_indexed = disc.get("files_indexed")
    if files_indexed is not None and (
        not isinstance(files_indexed, int) or isinstance(files_indexed, bool) or files_indexed < 0
    ):
        raise CatalogError(f"{where}: files_indexed must be a non-negative integer or null")
    summary = disc.get("contents_summary")
    if summary is not None:
        if not isinstance(summary, dict):
            raise CatalogError(f"{where}: contents_summary must be an object or null")
        for key in ("total_entries", "total_files", "total_directories", "file_bytes"):
            value = summary.get(key)
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise CatalogError(f"{where}: contents_summary {key} must be a non-negative int")
        if files_indexed is not None and summary.get("total_entries") != files_indexed:
            raise CatalogError(f"{where}: contents_summary total_entries must equal files_indexed")
        for key in ("categories", "top_level"):
            if not isinstance(summary.get(key), list):
                raise CatalogError(f"{where}: contents_summary {key} must be a list")
        if summary["total_entries"] != summary["total_files"] + summary["total_directories"]:
            raise CatalogError(
                f"{where}: contents_summary total_entries must equal files plus directories"
            )
        category_files = 0
        category_bytes = 0
        for entry in summary.get("categories", []):
            if not isinstance(entry, dict) or not isinstance(entry.get("category"), str):
                raise CatalogError(f"{where}: contents_summary categories need a category")
            for key in ("files", "bytes"):
                value = entry.get(key)
                if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                    raise CatalogError(f"{where}: category {key} must be a non-negative int")
            category_files += entry["files"]
            category_bytes += entry["bytes"]
        if category_files != summary["total_files"] or category_bytes != summary["file_bytes"]:
            raise CatalogError(f"{where}: contents_summary categories must sum to the totals")
        top_files = top_directories = top_bytes = 0
        for entry in summary.get("top_level", []):
            if not isinstance(entry, dict) or not isinstance(entry.get("name"), str):
                raise CatalogError(f"{where}: contents_summary top_level entries need a name")
            for key in ("files", "directories", "bytes"):
                value = entry.get(key)
                if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                    raise CatalogError(f"{where}: top_level {key} must be a non-negative int")
            top_files += entry["files"]
            top_directories += entry["directories"]
            top_bytes += entry["bytes"]
            if entry.get("description") is not None:
                try:
                    validate_description(
                        entry["description"], f"{where}: top_level {entry['name']}"
                    )
                except DescriptionError as exc:
                    raise CatalogError(str(exc)) from exc
            if entry.get("on_disc_text") is not None and not isinstance(entry["on_disc_text"], str):
                raise CatalogError(f"{where}: top_level on_disc_text must be a string or null")
            for cat in entry.get("categories", []):
                if not isinstance(cat, str):
                    raise CatalogError(f"{where}: top_level categories must be names")
        if (top_files, top_directories, top_bytes) != (
            summary["total_files"],
            summary["total_directories"],
            summary["file_bytes"],
        ):
            raise CatalogError(f"{where}: contents_summary top_level rows must sum to the totals")
    derived = disc.get("derived_contents")
    if derived is not None:
        if not isinstance(derived, dict):
            raise CatalogError(f"{where}: derived_contents must be an object or null")
        for section in ("demos", "extras", "patches"):
            items = derived.get(section)
            if not isinstance(items, list):
                raise CatalogError(f"{where}: derived_contents {section} must be a list")
            for item in items:
                if not isinstance(item, dict) or not isinstance(item.get("title"), str):
                    raise CatalogError(f"{where}: derived {section} items need a title")
                if item.get("confidence") not in ("confirmed", "likely"):
                    raise CatalogError(
                        f"{where}: derived {section} items must be confirmed or likely"
                    )
                link = item.get("link")
                if link is not None and item["confidence"] != "confirmed":
                    raise CatalogError(f"{where}: only confirmed derived items carry a link")
        for key in ("identified", "top_level_total"):
            value = derived.get(key)
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise CatalogError(f"{where}: derived_contents {key} must be a non-negative int")
    listing_file = disc.get("listing_file")
    if listing_file is not None and not (
        isinstance(listing_file, str) and re.match(r"^disc-files/[a-z0-9-]+\.json$", listing_file)
    ):
        raise CatalogError(f"{where}: listing_file must be disc-files/<id>.json or null")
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
    disc["issue_code_source"] = raw.get("issue_code_source")
    image_files = raw.get("image_files")
    disc["image_files"] = []
    if isinstance(image_files, list):
        for item in image_files:
            if isinstance(item, dict):
                item = dict(item)
                for key in ("crc32", "sha256", "md5", "sha1", "modified", "accounting"):
                    item.setdefault(key, None)
            disc["image_files"].append(item)
    disc["multi_image"] = bool(raw.get("multi_image", False))
    disc["archive"] = raw.get("archive")
    disc["archive_file"] = raw.get("archive_file")
    disc["volume_label"] = raw.get("volume_label")
    disc["track_layout"] = raw.get("track_layout")
    disc["archive_org_status"] = raw.get("archive_org_status") or {
        "status": "unknown",
        "identifier": None,
        "url": None,
        "checked": None,
    }
    disc["scan_errors"] = list(raw.get("scan_errors") or [])
    disc["indexed"] = bool(raw.get("indexed", False))
    disc["files_indexed"] = raw.get("files_indexed")
    disc["contents_summary"] = raw.get("contents_summary")
    disc["derived_contents"] = raw.get("derived_contents")
    disc["listing_file"] = raw.get("listing_file")
    if raw.get("duplicate_hash"):
        disc["duplicate_hash"] = True
    files = raw.get("files")
    disc["files"] = list(files) if isinstance(files, list) else []
    return disc


def hash_file_multi(
    path: Path, progress: Callable[[int, int], None] | None = None
) -> dict[str, str]:
    """All preservation hashes for one image file in a single streaming pass.

    CRC32 is the archive.org comparison key. MD5 and SHA1 exist because
    clrmamepro DAT files carry them; SHA-256 is the integrity record.
    """
    sha256 = hashlib.sha256()
    md5 = hashlib.md5(usedforsecurity=False)
    sha1 = hashlib.sha1(usedforsecurity=False)
    crc = 0
    total = path.stat().st_size
    done = 0
    with open(path, "rb") as handle:
        while chunk := handle.read(1024 * 1024):
            sha256.update(chunk)
            md5.update(chunk)
            sha1.update(chunk)
            crc = zlib.crc32(chunk, crc)
            done += len(chunk)
            if progress is not None:
                progress(done, total)
    return {
        "sha256": sha256.hexdigest(),
        "md5": md5.hexdigest(),
        "sha1": sha1.hexdigest(),
        "crc32": f"{crc & 0xFFFFFFFF:08X}",
    }


def sha256_file(path: Path, progress: Callable[[int, int], None] | None = None) -> str:
    return hash_file_multi(path, progress)["sha256"]


def _accounting(
    image_bytes: int, files: list[dict[str, Any]], sector_size: int, sector_count: int
) -> dict[str, Any]:
    file_bytes = sum(item["size_bytes"] for item in files if not item["is_directory"])
    return {
        "image_bytes": image_bytes,
        "file_bytes_on_disc": file_bytes,
        "padding_bytes": image_bytes - file_bytes,
        "sector_count": sector_count,
        "sector_size": sector_size,
    }


def _image_record(path: Path, log: Callable[[str], None]) -> tuple[dict[str, Any], Any | None]:
    """Hash one image file and parse its tree when it is a data image."""
    last_percent = -10

    def progress(done: int, total: int) -> None:
        nonlocal last_percent
        percent = int(done * 100 / total) if total else 100
        if percent >= last_percent + 10:
            last_percent = percent
            log(f"    hashing {path.name}: {percent}%")

    hashes = hash_file_multi(path, progress)
    stat = path.stat()
    modified = datetime.fromtimestamp(stat.st_mtime, tz=UTC).strftime("%Y-%m-%dT%H:%M:%S")
    record: dict[str, Any] = {
        "filename": path.name,
        "size_bytes": stat.st_size,
        "crc32": hashes["crc32"],
        "sha256": hashes["sha256"],
        "md5": hashes["md5"],
        "sha1": hashes["sha1"],
        "modified": modified,
        "accounting": None,
    }
    image = None
    if path.suffix.lower() in (".iso", ".bin"):
        try:
            image = parse_iso(path)
        except IsoError as exc:
            log(f"    {path.name}: tree not parsed ({exc})")
    return record, image


def _files_from_image(image: Any, source_image: str) -> list[dict[str, Any]]:
    return [
        {
            "path": item.path,
            "size_bytes": item.size_bytes,
            "modified": item.modified,
            "category": classify(item.path),
            "is_directory": item.is_directory,
            "source_image": source_image,
            "extent": item.extent,
            "sha256": None,
            "description_text": None,
        }
        for item in image.files
    ]


# On-disc description text: readme and menu files a future scan can
# quote verbatim. Bounded size, bounded output, first meaningful lines
# only. This is primary-source text from the disc itself, labeled as
# such in the UI, and it never overwrites a hand description.
_TEXT_CANDIDATE_NAMES = {"file_id.diz", "readme.txt", "readme", "read.me", "menu.txt"}
_TEXT_CANDIDATE_SUFFIXES = (".diz", ".nfo")
_TEXT_MAX_BYTES = 256 * 1024
_TEXT_MAX_CHARS = 240


def _is_text_candidate(path: str) -> bool:
    name = path.rsplit("/", 1)[-1].lower()
    if name in _TEXT_CANDIDATE_NAMES or name.startswith("readme"):
        return True
    return name.endswith(_TEXT_CANDIDATE_SUFFIXES)


def extract_description_text(raw: bytes) -> str | None:
    """First meaningful lines of an on-disc readme, or None.

    Decodes UTF-8 with a CP437 fallback for DOS-era text, drops blank
    and ruler-only lines, strips simple HTML tags, and caps length.
    """
    if raw:
        printable = sum(1 for byte in raw if byte in (9, 10, 13) or 32 <= byte < 127 or byte >= 128)
        if printable / len(raw) < 0.9:
            return None
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("cp437", errors="replace")
    text = re.sub(r"<[^>]+>", " ", text)
    lines = []
    for line in text.splitlines():
        cleaned = " ".join(line.split()).strip(" \t|")
        if len(cleaned) < 4:
            continue
        if set(cleaned) <= set("-=*_#~. "):
            continue
        lines.append(cleaned)
        if sum(len(item) for item in lines) >= _TEXT_MAX_CHARS:
            break
    if not lines:
        return None
    joined = " ".join(lines)
    return joined[:_TEXT_MAX_CHARS].rstrip() or None


def _attach_on_disc_text(
    files: list[dict[str, Any]], image_path: Path, log: Callable[[str], None]
) -> None:
    """Quote readme text from inside one image into its file records."""
    for item in files:
        if item["is_directory"] or item["size_bytes"] == 0:
            continue
        if item["size_bytes"] > _TEXT_MAX_BYTES or not _is_text_candidate(item["path"]):
            continue
        # Top-level folder readmes and root readmes only; deep installer
        # readmes describe components, not the folder a visitor sees.
        if item["path"].count("/") > 1:
            continue
        try:
            raw = read_iso_file(image_path, item["extent"], item["size_bytes"])
        except (IsoError, OSError) as exc:
            log(f"    {item['path']}: description text not read ({exc})")
            continue
        text = extract_description_text(raw)
        if text:
            item["description_text"] = text


def scan_iso(path: Path, log: Callable[[str], None]) -> dict[str, Any]:
    """Index one loose ISO/BIN file into a disc record (machine fields)."""
    record, image = _image_record(path, log)
    files: list[dict[str, Any]] = []
    volume_label = None
    if image is not None:
        files = _files_from_image(image, path.name)
        _attach_on_disc_text(files, path, log)
        volume_label = image.volume_label or None
        record["accounting"] = _accounting(
            record["size_bytes"], files, image.raw_sector_size, image.sector_count
        )
    return {
        "id": slugify(path.stem),
        "title": volume_label or path.stem,
        "source_filename": path.name,
        "sha256": record["sha256"],
        "size_bytes": record["size_bytes"],
        "format": image_format([path.name]),
        "issue_code": issue_code_from_filename(path.name),
        "image_files": [record],
        "multi_image": False,
        "archive": None,
        "volume_label": volume_label,
        "track_layout": None,
        "scan_errors": [],
        "indexed": image is not None,
        "files": files,
        "_image_paths": {path.name: str(path)},
    }


def scan_disc_folder(folder: Path, log: Callable[[str], None]) -> dict[str, Any]:
    """Inventory one disc folder holding ISO or BIN/CUE image files.

    Every image file is hashed (CRC32, MD5, SHA1, SHA-256 in one pass).
    Each data image's directory tree is parsed; cue sheets give the
    track layout. A malformed cue or unparseable tree is recorded in
    scan_errors for this disc and never aborts the wider scan.
    """
    images = sorted(
        (p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES),
        key=lambda p: p.name.lower(),
    )
    if not images:
        raise IsoError(f"{folder}: no disc image files")
    image_files: list[dict[str, Any]] = []
    files: list[dict[str, Any]] = []
    volume_label = None
    indexed = False
    scan_errors: list[str] = []
    track_layout: list[dict[str, Any]] = []
    for image_path in images:
        record, image = _image_record(image_path, log)
        if image_path.suffix.lower() in (".iso", ".bin") and image is None:
            scan_errors.append(f"{image_path.name}: directory tree not parsed")
        if image is not None:
            disc_files = _files_from_image(image, image_path.name)
            _attach_on_disc_text(disc_files, image_path, log)
            record["accounting"] = _accounting(
                record["size_bytes"], disc_files, image.raw_sector_size, image.sector_count
            )
            files.extend(disc_files)
            volume_label = volume_label or (image.volume_label or None)
            indexed = True
        if image_path.suffix.lower() == ".cue":
            try:
                track_layout.append(parse_cue(image_path))
            except CueError as exc:
                scan_errors.append(str(exc))
                log(f"    {image_path.name}: cue not parsed ({exc})")
        image_files.append(record)
        log(f"    {image_path.name}: {record['size_bytes']} bytes, crc32 {record['crc32']}")
    data_images = [p for p in images if p.suffix.lower() in (".iso", ".bin")]
    issue_code = next((code for p in images if (code := issue_code_from_filename(p.name))), None)
    single = len(data_images) == 1
    by_name = {item["filename"]: item for item in image_files}
    return {
        "id": slugify(folder.name),
        "title": folder.name,
        "source_filename": data_images[0].name if data_images else images[0].name,
        "sha256": by_name[data_images[0].name]["sha256"] if single else None,
        "size_bytes": sum(item["size_bytes"] for item in image_files),
        "format": image_format([p.name for p in images]),
        "issue_code": issue_code,
        "image_files": image_files,
        "multi_image": len(data_images) > 1,
        "archive": None,
        "volume_label": volume_label,
        "track_layout": track_layout or None,
        "scan_errors": scan_errors,
        "indexed": indexed,
        "files": files,
        "_image_paths": {p.name: str(p) for p in images},
    }


# Disc folders are searched this many levels below the scan root, so a
# wrapper folder from extraction (extracted/PC Gamer/PC Gamer July 1995)
# is found without walking an unbounded tree.
SCAN_MAX_DEPTH = 3


def find_scan_targets(root: Path, max_depth: int = SCAN_MAX_DEPTH) -> tuple[list[Path], list[Path]]:
    """Find disc folders and loose images under a scan root.

    A folder directly containing disc image files is a disc folder and
    is not descended into, so nested images are never double-counted.
    Wrapper folders with no images of their own are descended into, up
    to max_depth levels below the root. Loose ISO/BIN files outside a
    disc folder are returned separately (cue sheets belong to their BIN).
    """
    folders: list[Path] = []
    loose: list[Path] = []

    def walk(folder: Path, depth: int) -> None:
        try:
            children = sorted(folder.iterdir(), key=lambda p: p.name.lower())
        except OSError:
            return
        images = [p for p in children if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES]
        if images and (depth > 0 or any(p.suffix.lower() == ".cue" for p in images)):
            folders.append(folder)
            return
        loose.extend(p for p in images if p.suffix.lower() != ".cue")
        if depth >= max_depth:
            return
        for child in children:
            if child.is_dir():
                walk(child, depth + 1)

    walk(root, 0)
    folders.sort(key=lambda p: str(p).lower())
    loose.sort(key=lambda p: str(p).lower())
    return folders, loose


def find_duplicate_files(
    scanned_discs: list[dict[str, Any]], log: Callable[[str], None]
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Detect identical files across discs, honestly bounded.

    Only same-size candidates in at least two discs are content-hashed,
    and only up to DUPLICATE_HASH_CAP_BYTES per file. Files above the
    cap are counted as not hashed, so the result never claims a
    completeness the method does not have.
    """
    by_size: dict[int, list[tuple[int, dict[str, Any]]]] = {}
    for disc_index, disc in enumerate(scanned_discs):
        for item in disc.get("files", []):
            if not item["is_directory"] and item["size_bytes"] > 0:
                by_size.setdefault(item["size_bytes"], []).append((disc_index, item))
    hashed = 0
    skipped_over_cap = 0
    by_hash: dict[str, list[dict[str, Any]]] = {}
    for size, candidates in sorted(by_size.items()):
        if len({disc_index for disc_index, _ in candidates}) < 2:
            continue
        if size > DUPLICATE_HASH_CAP_BYTES:
            skipped_over_cap += len(candidates)
            continue
        for disc_index, item in candidates:
            disc = scanned_discs[disc_index]
            image_path = disc.get("_image_paths", {}).get(item.get("source_image"))
            if image_path is None:
                continue
            try:
                item["sha256"] = hash_iso_file(image_path, item["extent"], item["size_bytes"])
            except IsoError as exc:
                log(f"    duplicate check skipped {disc['id']}:{item['path']} ({exc})")
                continue
            hashed += 1
            by_hash.setdefault(item["sha256"], []).append(
                {
                    "disc_id": disc["id"],
                    "path": item["path"],
                    "source_image": item.get("source_image"),
                }
            )
    duplicates = [
        {
            "sha256": digest,
            "size_bytes": next(
                item["size_bytes"]
                for disc in scanned_discs
                for item in disc.get("files", [])
                if item.get("sha256") == digest
            ),
            "occurrences": sorted(occurrences, key=lambda o: (o["disc_id"], o["path"])),
        }
        for digest, occurrences in sorted(by_hash.items())
        if len({o["disc_id"] for o in occurrences}) >= 2
    ]
    method = {
        "rule": (
            "same-size candidates across discs, content-hashed up to "
            f"{DUPLICATE_HASH_CAP_BYTES} bytes per file"
        ),
        "cap_bytes": DUPLICATE_HASH_CAP_BYTES,
        "files_hashed": hashed,
        "candidates_skipped_over_cap": skipped_over_cap,
    }
    return duplicates, method


def summarize_contents(
    files: list[dict[str, Any]], descriptions: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    """Grouped contents summary shipped in the catalog in place of raw files.

    Granularity is explicit: category totals plus one row per top-level
    entry (folder or root file) with file counts and bytes. The full
    per-file listing ships separately as a lazy per-disc JSON file, so
    the catalog bundle stays small without silently truncating anything.
    """
    categories: dict[str, dict[str, int]] = {}
    top_level: dict[str, dict[str, Any]] = {}
    total_files = 0
    total_directories = 0
    file_bytes = 0
    for item in files:
        top_name = item["path"].split("/", 1)[0]
        group = top_level.setdefault(
            top_name,
            {
                "name": top_name,
                "kind": "folder" if "/" in item["path"] or item["is_directory"] else "file",
                "files": 0,
                "directories": 0,
                "bytes": 0,
                "source_images": set(),
                "categories": {},
                "on_disc_text": None,
            },
        )
        if item.get("source_image"):
            group["source_images"].add(item["source_image"])
        if item["is_directory"]:
            total_directories += 1
            group["directories"] += 1
            continue
        total_files += 1
        file_bytes += item["size_bytes"]
        group["files"] += 1
        group["bytes"] += item["size_bytes"]
        category_name = item.get("category") or "other"
        category = categories.setdefault(category_name, {"files": 0, "bytes": 0})
        category["files"] += 1
        category["bytes"] += item["size_bytes"]
        group_category = group["categories"].setdefault(category_name, {"files": 0, "bytes": 0})
        group_category["files"] += 1
        group_category["bytes"] += item["size_bytes"]
        if group["on_disc_text"] is None and item.get("description_text"):
            group["on_disc_text"] = item["description_text"]
    summary = {
        "granularity": "top-level",
        "total_entries": len(files),
        "total_files": total_files,
        "total_directories": total_directories,
        "file_bytes": file_bytes,
        "categories": [
            {"category": name, "files": values["files"], "bytes": values["bytes"]}
            for name, values in sorted(categories.items(), key=lambda kv: (-kv[1]["bytes"], kv[0]))
        ],
        "top_level": [
            {
                "name": group["name"],
                "kind": group["kind"],
                "files": group["files"],
                "directories": group["directories"],
                "bytes": group["bytes"],
                "source_images": sorted(group["source_images"]),
                # Category names only, largest first: enough for the
                # chip filter without bloating the catalog bundle.
                "categories": [
                    name
                    for name, values in sorted(
                        group["categories"].items(), key=lambda kv: (-kv[1]["bytes"], kv[0])
                    )
                ],
                "description": None,
                "on_disc_text": group["on_disc_text"],
            }
            for group in sorted(top_level.values(), key=lambda g: (-g["bytes"], g["name"].lower()))
        ],
    }
    return apply_descriptions(summary, descriptions or [])


def derive_issue_code(disc: dict[str, Any]) -> dict[str, Any]:
    """Fill issue_code from the matched archive.org item when needed.

    Filename-derived codes keep their source. When the image filename
    carries no code (PC_GAMER.ISO and friends), the matched item's
    filename usually does (1995-07_Disc_8.iso), and the derived value
    is labeled archive-org so its provenance stays visible.
    """
    if disc.get("issue_code"):
        disc["issue_code_source"] = disc.get("issue_code_source") or "filename"
        return disc
    status = disc.get("archive_org_status") or {}
    candidates = [status.get("their_filename")]
    candidates += [image.get("their_filename") for image in status.get("images", [])]
    for candidate in candidates:
        if not candidate:
            continue
        issue_match = re.search(r"Issue[_ ]([0-9]+)", candidate)
        disc_match = re.search(r"Disc[_ ]([0-9]+(?:\.[0-9]+)?)", candidate)
        if issue_match:
            disc["issue_code"] = f"Issue {issue_match.group(1)}"
        elif disc_match:
            disc["issue_code"] = f"Disc {disc_match.group(1)}"
        else:
            continue
        disc["issue_code_source"] = "archive-org"
        return disc
    disc["issue_code_source"] = None
    return disc


def compact_disc_files(
    disc: dict[str, Any], descriptions: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    """Replace a disc's raw file list with its contents summary in place."""
    files = disc.get("files") or []
    if files:
        disc["contents_summary"] = summarize_contents(files, descriptions)
        disc["files_indexed"] = len(files)
        disc["listing_file"] = f"disc-files/{disc['id']}.json"
        disc["files"] = []
    elif disc.get("indexed") and disc.get("files_indexed") is None:
        disc["files_indexed"] = 0
    if disc.get("contents_summary") and descriptions is not None:
        # The hand mapping is authoritative on rebuild: reapply it in
        # full so mapping edits and removals take effect, while scan
        # data (on-disc text) stays untouched in its own field.
        apply_descriptions(disc["contents_summary"], descriptions, authoritative=True)
    disc["derived_contents"] = derive_contents(disc.get("contents_summary"))
    derive_issue_code(disc)
    return disc


def duplicate_summary(
    duplicates: list[dict[str, Any]], method: dict[str, Any] | None
) -> dict[str, Any] | None:
    """Summary of cross-disc duplicate files; the full list stays in scan output."""
    if not duplicates and method is None:
        return None

    def example(dup: dict[str, Any]) -> dict[str, Any]:
        occurrences = dup.get("occurrences", [])
        return {
            "path": occurrences[0]["path"] if occurrences else "",
            "size_bytes": dup.get("size_bytes"),
            "occurrences": len(occurrences),
            "discs": len({o["disc_id"] for o in occurrences}),
        }

    by_spread = sorted(
        duplicates,
        key=lambda d: (-len({o["disc_id"] for o in d.get("occurrences", [])}), -d["size_bytes"]),
    )[:5]
    by_size = sorted(duplicates, key=lambda d: -d["size_bytes"])[:5]
    return {
        "shared_contents": len(duplicates),
        "occurrences": sum(len(d.get("occurrences", [])) for d in duplicates),
        "method": method,
        "most_widespread": [example(d) for d in by_spread],
        "largest": [example(d) for d in by_size],
    }


_MONTH_TOKENS = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}


def _title_date(title: str | None) -> str | None:
    """Extract YYYY-MM from a folder title like 'PC Gamer Oct 1995', if present."""
    if not title:
        return None
    tokens = re.findall(r"[a-z]+|[0-9]{4}", title.lower())
    month = next((_MONTH_TOKENS[t] for t in tokens if t in _MONTH_TOKENS), None)
    year = next((t for t in tokens if t.isdigit()), None)
    return f"{year}-{month:02d}" if month and year else None


def image_identities(disc: dict[str, Any]) -> set[tuple[str, int]]:
    """Exact image identities: (CRC32, size) for data images that carry both."""
    return {
        (item["crc32"].upper(), item["size_bytes"])
        for item in disc.get("image_files", [])
        if item.get("crc32") and isinstance(item.get("size_bytes"), int)
    }


def merge_discs(
    hand_discs: list[dict[str, Any]], scanned_discs: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Merge scanned records into hand metadata, filling blanks only.

    Matching, strongest first: exact image identity (CRC32 plus size),
    SHA-256, folder title date or exact title, and only then a source
    filename that is unique on both sides. Generic image names such as
    PC_GAMER.ISO or Image.iso repeat across discs, so a shared filename
    alone must never decide a match; the 2026-12-31 scan proved that
    mismerges discs and duplicates entries. Hand fields are preserved
    exactly; a scanned value only lands where the hand record is blank.
    Hand discs with no scan and scanned discs with no hand record both
    survive.
    """
    merged: list[dict[str, Any]] = []
    used_scans: set[int] = set()

    def filename_counts(discs: list[dict[str, Any]]) -> dict[str, int]:
        counts: dict[str, int] = {}
        for disc in discs:
            names = {
                name.lower()
                for name in [disc.get("source_filename")]
                + [item.get("filename") for item in disc.get("image_files", [])]
                if name
            }
            for name in names:
                counts[name] = counts.get(name, 0) + 1
        return counts

    hand_name_counts = filename_counts(hand_discs)
    scan_name_counts = filename_counts(scanned_discs)

    def find_match(hand: dict[str, Any]) -> int | None:
        candidates = [i for i in range(len(scanned_discs)) if i not in used_scans]
        identities = image_identities(hand)
        if identities:
            exact = [i for i in candidates if identities & image_identities(scanned_discs[i])]
            if len(exact) == 1:
                return exact[0]
            if len(exact) > 1:
                # Prefer the candidate sharing the most image identities.
                exact.sort(key=lambda i: -len(identities & image_identities(scanned_discs[i])))
                best = len(identities & image_identities(scanned_discs[exact[0]]))
                tied = [
                    i for i in exact if len(identities & image_identities(scanned_discs[i])) == best
                ]
                if len(tied) == 1:
                    return tied[0]
        if hand.get("sha256"):
            for i in candidates:
                if scanned_discs[i].get("sha256") == hand["sha256"]:
                    return i
        hand_date = (hand.get("date") or "")[:7] or _title_date(hand.get("title"))
        if hand_date:
            dated = [
                i
                for i in candidates
                if (
                    (scanned_discs[i].get("date") or "")[:7]
                    or _title_date(scanned_discs[i].get("title"))
                )
                == hand_date
            ]
            if len(dated) == 1:
                return dated[0]
        if hand.get("title"):
            titled = [
                i
                for i in candidates
                if (scanned_discs[i].get("title") or "").lower() == hand["title"].lower()
            ]
            if len(titled) == 1:
                return titled[0]
        hand_names = {
            name.lower()
            for name in [hand.get("source_filename")]
            + [item.get("filename") for item in hand.get("image_files", [])]
            if name
        }
        for name in sorted(hand_names):
            if hand_name_counts.get(name) != 1 or scan_name_counts.get(name) != 1:
                continue
            for i in candidates:
                scan_names = {
                    item_name.lower()
                    for item_name in [scanned_discs[i].get("source_filename")]
                    + [item.get("filename") for item in scanned_discs[i].get("image_files", [])]
                    if item_name
                }
                if name in scan_names:
                    return i
        return None

    for hand in hand_discs:
        disc = normalize_disc(hand)
        match_index = find_match(disc)
        if match_index is not None:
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
                "files_indexed",
                "contents_summary",
                "listing_file",
            ):
                if _is_blank(disc.get(field_name)):
                    disc[field_name] = scanned.get(field_name)
            if not disc.get("image_files"):
                disc["image_files"] = scanned.get("image_files", [])
                disc["multi_image"] = bool(scanned.get("multi_image", False))
            else:
                # Fill blank per-image fields (hashes, accounting) from
                # the scan by filename; recorded values never change.
                # Filename is safe here because the disc match itself was
                # decided by identity, date, or a unique name.
                scanned_by_name = {
                    item["filename"].lower(): item for item in scanned.get("image_files", [])
                }
                for item in disc["image_files"]:
                    match = scanned_by_name.get(item["filename"].lower())
                    if match is None:
                        continue
                    for key, value in match.items():
                        if _is_blank(item.get(key)) and not _is_blank(value):
                            item[key] = value
            if _is_blank(disc.get("track_layout")):
                disc["track_layout"] = scanned.get("track_layout")
            if scanned.get("scan_errors"):
                disc["scan_errors"] = scanned["scan_errors"]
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
    duplicate_files: list[dict[str, Any]] | None = None,
    duplicate_method: dict[str, Any] | None = None,
    scan_errors: list[str] | None = None,
    scan: dict[str, Any] | None = None,
    descriptions: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], list[str]]:
    discs = [
        compact_disc_files(disc, descriptions) for disc in merge_discs(hand_discs, scanned_discs)
    ]
    if scan is None and (duplicate_files or duplicate_method):
        scan = {
            "date": None,
            "discs_indexed": sum(1 for disc in discs if disc.get("indexed")),
            "files_listed": sum(disc.get("files_indexed") or 0 for disc in discs),
            "duplicates": duplicate_summary(duplicate_files or [], duplicate_method),
        }
    catalog = {
        "schema_version": SCHEMA_VERSION,
        "source": source,
        "discs": discs,
        "scan": scan,
        "scan_errors": scan_errors or [],
    }
    warnings = validate_catalog(catalog)
    catalog["warnings"] = warnings
    return catalog, warnings
