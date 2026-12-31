"""Sidecar, manifest, and DAT export from catalog data.

One export from one source: the per-disc JSON sidecars that travel with
the private per-disc archives, a collection manifest (CSV and JSON),
and a clrmamepro-style DAT so preservation tools can verify a set
against these records. Output is deterministic: same catalog in,
byte-identical files out. Unknown fields are null or omitted, never
fabricated.
"""

from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape, quoteattr

from . import __version__
from .catalog import SCHEMA_VERSION

GENERATED_FROM = (
    "cover-disc-catalog export-sidecars; generated from catalog data, "
    "do not hand-edit (regenerate instead)"
)


def archive_basename(disc: dict[str, Any]) -> str:
    """Per-disc archive basename, matching the recompress script naming.

    The recompress script names each archive after its disc folder with
    filesystem-hostile characters replaced by hyphens; the catalog title
    is that folder name.
    """
    archive_file = disc.get("archive_file")
    if archive_file:
        return archive_file[:-3] if archive_file.lower().endswith(".7z") else archive_file
    title = disc.get("title") or disc["id"]
    return re.sub(r'[\\/:*?"<>|]', "-", title)


def sidecar_record(disc: dict[str, Any]) -> dict[str, Any]:
    contents = {
        "demos": disc.get("demos", []),
        "extras": disc.get("extras", []),
        "patches": disc.get("patches", []),
        "files_indexed": disc.get("files_indexed")
        if disc.get("files_indexed") is not None
        else (len(disc.get("files", [])) if disc.get("indexed") else None),
        "contents_summary": disc.get("contents_summary"),
        "derived_contents": disc.get("derived_contents"),
        "listing_file": disc.get("listing_file"),
    }
    return {
        "sidecar_schema_version": 1,
        "catalog_schema_version": SCHEMA_VERSION,
        "generated_from": GENERATED_FROM,
        "generator_version": __version__,
        "disc": {
            "id": disc["id"],
            "title": disc.get("title"),
            "issue": disc.get("issue"),
            "issue_code": disc.get("issue_code"),
            "issue_code_source": disc.get("issue_code_source"),
            "date": disc.get("date"),
            "status": disc.get("status"),
            "format": disc.get("format"),
            "multi_image": bool(disc.get("multi_image", False)),
            "size_bytes": disc.get("size_bytes"),
            "volume_label": disc.get("volume_label"),
            "indexed": bool(disc.get("indexed", False)),
            "notes": disc.get("notes"),
        },
        "archive_file": disc.get("archive_file")
        or (f"{archive_basename(disc)}.7z" if disc.get("archive") else None),
        "archive": disc.get("archive"),
        "image_files": disc.get("image_files", []),
        "track_layout": disc.get("track_layout"),
        "contents": contents,
        "archive_org_status": disc.get("archive_org_status")
        or {"status": "unknown", "identifier": None, "url": None, "checked": None},
        "archive_url": disc.get("archive_url"),
        "scan_errors": disc.get("scan_errors", []),
    }


def _json_text(value: Any) -> str:
    return json.dumps(value, indent=2, sort_keys=False, ensure_ascii=False) + "\n"


def manifest_rows(discs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for disc in discs:
        archive = disc.get("archive") or {}
        rows.append(
            {
                "id": disc["id"],
                "title": disc.get("title") or "",
                "date": disc.get("date") or "",
                "status": disc.get("status") or "",
                "format": disc.get("format") or "",
                "issue_code": disc.get("issue_code") or "",
                "issue_code_source": disc.get("issue_code_source") or "",
                "size_bytes": disc.get("size_bytes") if disc.get("size_bytes") is not None else "",
                "image_files": len(disc.get("image_files", [])),
                "archive_file": disc.get("archive_file")
                or (f"{archive_basename(disc)}.7z" if disc.get("archive") else ""),
                "archive_bytes": archive.get("archive_bytes", ""),
                "archive_ratio_pct": archive.get("ratio_pct", ""),
                "archive_sha256": archive.get("sha256", ""),
                "archive_test_result": archive.get("test_result", ""),
                "archive_org_status": (disc.get("archive_org_status") or {}).get(
                    "status", "unknown"
                ),
                "described_top_level": sum(
                    1
                    for row in (disc.get("contents_summary") or {}).get("top_level", [])
                    if row.get("description")
                ),
                "derived_demos": len((disc.get("derived_contents") or {}).get("demos", [])),
                "derived_extras": len((disc.get("derived_contents") or {}).get("extras", [])),
                "derived_patches": len((disc.get("derived_contents") or {}).get("patches", [])),
                "described_titles": "; ".join(
                    row["description"]["title"]
                    for row in (disc.get("contents_summary") or {}).get("top_level", [])
                    if row.get("description")
                ),
            }
        )
    return rows


def manifest_csv(discs: list[dict[str, Any]]) -> str:
    rows = manifest_rows(discs)
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def dat_xml(discs: list[dict[str, Any]]) -> str:
    """Clrmamepro DAT (XML). Hash attributes omitted when not yet known."""
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        "<datafile>",
        "\t<header>",
        "\t\t<name>PC Gamer Cover Discs (personal collection)</name>",
        f"\t\t<description>Cover Disc Catalog export, schema {SCHEMA_VERSION}</description>",
        f"\t\t<version>{__version__}</version>",
        "\t\t<author>Justin Lyons</author>",
        "\t</header>",
    ]
    for disc in discs:
        if disc.get("status") != "owned" or not disc.get("image_files"):
            continue
        lines.append(f"\t<game name={quoteattr(disc.get('title') or disc['id'])}>")
        if disc.get("date"):
            lines.append(f"\t\t<year>{escape(disc['date'][:4])}</year>")
        for item in disc["image_files"]:
            attrs = [f"name={quoteattr(item['filename'])}", f'size="{item["size_bytes"]}"']
            if item.get("crc32"):
                attrs.append(f'crc="{item["crc32"].lower()}"')
            if item.get("md5"):
                attrs.append(f'md5="{item["md5"]}"')
            if item.get("sha1"):
                attrs.append(f'sha1="{item["sha1"]}"')
            lines.append(f"\t\t<rom {' '.join(attrs)}/>")
        lines.append("\t</game>")
    lines.append("</datafile>")
    return "\n".join(lines) + "\n"


def export_sidecars(catalog: dict[str, Any], out_dir: Path) -> dict[str, int]:
    """Write sidecars plus manifest and DAT. Returns output counts."""
    discs = catalog["discs"]
    out_dir.mkdir(parents=True, exist_ok=True)
    sidecars = 0
    for disc in discs:
        if disc.get("status") != "owned":
            continue
        path = out_dir / f"{archive_basename(disc)}.json"
        path.write_text(_json_text(sidecar_record(disc)), encoding="utf-8")
        sidecars += 1
    manifest = {
        "manifest_schema_version": 1,
        "catalog_schema_version": SCHEMA_VERSION,
        "generated_from": GENERATED_FROM,
        "generator_version": __version__,
        "disc_count": len(discs),
        "discs": manifest_rows(discs),
        "scan": catalog.get("scan"),
    }
    (out_dir / "manifest.json").write_text(_json_text(manifest), encoding="utf-8")
    (out_dir / "manifest.csv").write_text(manifest_csv(discs), encoding="utf-8", newline="")
    (out_dir / "cover-discs.dat").write_text(dat_xml(discs), encoding="utf-8")
    return {"sidecars": sidecars, "manifest_rows": len(discs)}
