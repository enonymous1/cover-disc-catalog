"""Command line interface: scan ISOs, or build a catalog from metadata."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .catalog import (
    SCAN_MAX_DEPTH,
    CatalogError,
    build_catalog,
    find_duplicate_files,
    find_scan_targets,
    scan_disc_folder,
    scan_iso,
    validate_catalog,
)
from .descriptions import DEFAULT_DESCRIPTIONS_PATH, DescriptionError, load_descriptions
from .export import export_sidecars
from .iso9660 import IsoError


def _load_metadata(path: Path | None) -> list[dict[str, Any]]:
    if path is None:
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    discs = data.get("discs") if isinstance(data, dict) else None
    if not isinstance(discs, list):
        raise CatalogError(f"{path}: metadata must be an object with a discs list")
    return discs


def _load_metadata_scan(path: Path | None) -> dict[str, Any] | None:
    if path is None:
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    scan = data.get("scan") if isinstance(data, dict) else None
    return scan if isinstance(scan, dict) else None


def _write_listings(catalog: dict[str, Any], scanned: list[dict[str, Any]], out_dir: Path) -> int:
    """Write one lazy full-listing JSON per indexed disc, keyed by catalog id.

    The catalog itself carries only the grouped contents summary; the
    full per-file listing (path, size, date, category, source image,
    content hash where duplicate detection computed one) loads on demand
    in the viewer. Matching a scanned record to its catalog disc uses
    the same exact image identity as the merge, never a generic name.
    """
    from .catalog import image_identities

    out_dir.mkdir(parents=True, exist_ok=True)
    by_identity: dict[tuple[str, int], dict[str, Any]] = {}
    for record in scanned:
        for identity in image_identities(record):
            by_identity.setdefault(identity, record)
    written = 0
    for disc in catalog["discs"]:
        if not disc.get("listing_file"):
            continue
        record = next((by_identity[i] for i in image_identities(disc) if i in by_identity), None)
        if record is None:
            continue
        files = [
            {
                key: item.get(key)
                for key in (
                    "path",
                    "size_bytes",
                    "modified",
                    "category",
                    "is_directory",
                    "source_image",
                    "sha256",
                    "description_text",
                )
            }
            for item in record.get("files", [])
        ]
        payload = {
            "disc_id": disc["id"],
            "title": disc.get("title"),
            "granularity": "full",
            "total_entries": len(files),
            "files": files,
        }
        text = json.dumps(payload, indent=1, ensure_ascii=False) + "\n"
        (out_dir / f"{disc['id']}.json").write_text(text, encoding="utf-8")
        written += 1
    return written


def _write_catalog(catalog: dict[str, Any], out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(catalog, indent=2, sort_keys=False, ensure_ascii=False) + "\n"
    out.write_text(text, encoding="utf-8")


def _report(catalog: dict[str, Any], warnings: list[str], out: Path) -> None:
    discs = catalog["discs"]
    indexed = sum(1 for disc in discs if disc.get("indexed"))
    files = sum(disc.get("files_indexed") or len(disc.get("files", [])) for disc in discs)
    print(f"catalog: {len(discs)} discs ({indexed} indexed), {files} files listed")
    for warning in warnings:
        print(f"warning: {warning}")
    print(f"wrote {out}")


def cmd_scan(args: argparse.Namespace) -> int:
    iso_dir = Path(args.iso_dir)
    if not iso_dir.is_dir():
        print(f"error: {iso_dir} is not a directory", file=sys.stderr)
        return 2
    folders, loose = find_scan_targets(iso_dir)
    targets: list[Path] = folders + loose
    print(f"scanning {len(folders)} disc folder(s) and {len(loose)} loose image(s) in {iso_dir}")
    if not targets:
        # An empty scan must never read as success: it usually means the
        # path is wrong or the extraction layout is not what was expected.
        print(
            f"error: no disc folders or disc images found under {iso_dir} "
            f"(searched {SCAN_MAX_DEPTH} levels deep). Expected disc folders "
            "containing .iso or .bin/.cue files, for example "
            f"{iso_dir}/PC Gamer/PC Gamer July 1995/PC_GAMER.ISO. "
            "Check the path and rerun; no catalog was written.",
            file=sys.stderr,
        )
        return 2
    scanned: list[dict[str, Any]] = []
    failures = 0
    scan_errors: list[str] = []
    for index, target in enumerate(targets, start=1):
        print(f"[{index}/{len(targets)}] {target.name}")
        try:
            record = scan_disc_folder(target, print) if target.is_dir() else scan_iso(target, print)
        except (IsoError, OSError) as exc:
            failures += 1
            scan_errors.append(f"{target.name}: {exc}")
            print(f"    error: {exc}", file=sys.stderr)
            continue
        print(
            f"    format {record['format']}, volume {record['volume_label']!r}, "
            f"{len(record['files'])} entries, {record['size_bytes']} bytes"
        )
        scanned.append(record)
    print("checking for duplicate files across discs (same-size candidates only)...")
    duplicates, method = find_duplicate_files(scanned, print)
    print(
        f"duplicates: {len(duplicates)} shared file(s), {method['files_hashed']} hashed, "
        f"{method['candidates_skipped_over_cap']} candidate(s) over the size cap not hashed"
    )
    for disc in scanned:
        disc.pop("_image_paths", None)
    hand = _load_metadata(Path(args.metadata) if args.metadata else None)
    catalog, warnings = build_catalog(
        hand,
        scanned,
        source="indexer",
        descriptions=load_descriptions(Path(args.descriptions) if args.descriptions else None),
        duplicate_files=duplicates,
        duplicate_method=method,
        scan_errors=scan_errors,
    )
    if args.listings_dir:
        written = _write_listings(catalog, scanned, Path(args.listings_dir))
        print(f"wrote {written} full file listing(s) to {args.listings_dir}")
    out = Path(args.out)
    _write_catalog(catalog, out)
    _report(catalog, warnings, out)
    return 1 if failures else 0


def cmd_build(args: argparse.Namespace) -> int:
    hand = _load_metadata(Path(args.metadata))
    catalog, warnings = build_catalog(
        hand,
        [],
        source=args.source,
        scan=_load_metadata_scan(Path(args.metadata)),
        descriptions=load_descriptions(Path(args.descriptions) if args.descriptions else None),
    )
    out = Path(args.out)
    _write_catalog(catalog, out)
    _report(catalog, warnings, out)
    return 0


def cmd_export_sidecars(args: argparse.Namespace) -> int:
    catalog = json.loads(Path(args.catalog).read_text(encoding="utf-8"))
    validate_catalog(catalog)
    counts = export_sidecars(catalog, Path(args.out_dir))
    print(
        f"wrote {counts['sidecars']} sidecar(s), manifest ({counts['manifest_rows']} rows), "
        f"and cover-discs.dat to {args.out_dir}"
    )
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    catalog = json.loads(Path(args.catalog).read_text(encoding="utf-8"))
    warnings = validate_catalog(catalog)
    for warning in warnings:
        print(f"warning: {warning}")
    print(f"{args.catalog}: valid, {len(catalog['discs'])} discs")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="disc-catalog",
        description="Index cover-disc ISO images into a catalog JSON for the viewer.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    scan = subparsers.add_parser("scan", help="scan disc folders or loose ISO/BIN images")
    scan.add_argument("iso_dir", help="folder of disc folders, or loose .iso/.bin images")
    scan.add_argument("--metadata", help="hand-edited metadata JSON to merge (fills blanks only)")
    scan.add_argument(
        "--descriptions",
        default=str(DEFAULT_DESCRIPTIONS_PATH),
        help="hand-maintained contents descriptions mapping JSON",
    )
    scan.add_argument("--out", default="public/catalog.json", help="catalog JSON to write")
    scan.add_argument(
        "--listings-dir",
        default="public/disc-files",
        help="folder for lazy per-disc full file listings (empty string to skip)",
    )
    scan.set_defaults(func=cmd_scan)

    build = subparsers.add_parser("build", help="build a catalog from metadata only, no scan")
    build.add_argument("--metadata", required=True, help="hand-edited metadata JSON")
    build.add_argument("--out", default="public/catalog.json", help="catalog JSON to write")
    build.add_argument("--source", default="collection", help="catalog source label")
    build.add_argument(
        "--descriptions",
        default=str(DEFAULT_DESCRIPTIONS_PATH),
        help="hand-maintained contents descriptions mapping JSON",
    )
    build.set_defaults(func=cmd_build)

    export = subparsers.add_parser(
        "export-sidecars", help="export per-disc sidecars, manifest, and DAT from a catalog"
    )
    export.add_argument("--catalog", default="public/catalog.json", help="catalog JSON to export")
    export.add_argument("--out-dir", default="data/exports", help="folder to write exports into")
    export.set_defaults(func=cmd_export_sidecars)

    validate = subparsers.add_parser("validate", help="validate an existing catalog JSON")
    validate.add_argument("catalog", help="catalog JSON to validate")
    validate.set_defaults(func=cmd_validate)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (CatalogError, DescriptionError, IsoError, OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
