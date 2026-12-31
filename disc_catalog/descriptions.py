"""Hand-maintained descriptions for top-level contents entries.

Top-level folder names on 1990s cover discs are 8.3-era abbreviations
(BRAIN13, PUNKGRUB, HODJPODJ) that identify nothing to a visitor. The
mapping in data/content-descriptions.json gives each identified entry
a display title, a kind, a confidence (confirmed, likely, unknown),
and a basis note citing the evidence. A guess is never presented as
fact: likely and unknown stay labeled in the UI, and folders nobody
can identify simply have no entry.

The mapping is authoritative. Scan data (including on-disc text
extracted by newer indexer runs) fills blanks only and never
overwrites a hand description.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

DESCRIPTION_KINDS = (
    "demo",
    "full game",
    "patch",
    "video",
    "interface",
    "redistributable",
    "docs",
    "other",
)
DESCRIPTION_CONFIDENCES = ("confirmed", "likely", "unknown")

# Curated title links: one per confirmed title, preference order
# MobyGames, PCGamingWiki, Wikipedia. The host must match the named
# source so a mapping edit cannot silently point elsewhere.
LINK_SOURCES = {
    "MobyGames": "www.mobygames.com",
    "PCGamingWiki": "www.pcgamingwiki.com",
    "Wikipedia": "en.wikipedia.org",
}

# Which mapping kinds feed each derived Demos/Extras/Patches section.
# Interface, redistributable, and docs entries are disc plumbing, not
# contents a visitor browses, so they stay in the contents summary
# only and never inflate the derived lists.
DERIVED_SECTIONS = {
    "demos": ("demo", "full game"),
    "extras": ("other", "video"),
    "patches": ("patch",),
}

DEFAULT_DESCRIPTIONS_PATH = Path("data/content-descriptions.json")


class DescriptionError(ValueError):
    """Raised when the descriptions mapping fails validation."""


def validate_description(entry: Any, where: str) -> dict[str, Any]:
    if not isinstance(entry, dict):
        raise DescriptionError(f"{where}: description must be an object")
    title = entry.get("title")
    if not isinstance(title, str) or not title.strip():
        raise DescriptionError(f"{where}: title must be a non-empty string")
    if entry.get("kind") not in DESCRIPTION_KINDS:
        raise DescriptionError(f"{where}: kind must be one of {DESCRIPTION_KINDS}")
    if entry.get("confidence") not in DESCRIPTION_CONFIDENCES:
        raise DescriptionError(f"{where}: confidence must be one of {DESCRIPTION_CONFIDENCES}")
    basis = entry.get("basis")
    if not isinstance(basis, str) or not basis.strip():
        raise DescriptionError(f"{where}: basis must cite the evidence")
    result: dict[str, Any] = {
        "title": title,
        "kind": entry["kind"],
        "confidence": entry["confidence"],
        "basis": basis,
    }
    link = entry.get("link")
    if link is not None:
        if entry["confidence"] != "confirmed":
            raise DescriptionError(f"{where}: only confirmed titles carry a curated link")
        if not isinstance(link, dict):
            raise DescriptionError(f"{where}: link must be an object with url and source")
        source = link.get("source")
        if source not in LINK_SOURCES:
            raise DescriptionError(f"{where}: link source must be one of {tuple(LINK_SOURCES)}")
        url = link.get("url")
        prefix = f"https://{LINK_SOURCES[source]}/"
        if not isinstance(url, str) or not url.startswith(prefix) or len(url) <= len(prefix):
            raise DescriptionError(f"{where}: link url must start with {prefix}")
        result["link"] = {"url": url, "source": source}
    return result


def load_descriptions(path: Path | None = None) -> list[dict[str, Any]]:
    """Load and validate the mapping. Missing file means no mapping."""
    path = path or DEFAULT_DESCRIPTIONS_PATH
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    entries = data.get("entries") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        raise DescriptionError(f"{path}: mapping must be an object with an entries list")
    validated: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for index, entry in enumerate(entries):
        where = f"{path} entries[{index}]"
        if not isinstance(entry, dict):
            raise DescriptionError(f"{where}: entry must be an object")
        pattern = entry.get("pattern")
        match = entry.get("match", "exact")
        if not isinstance(pattern, str) or not pattern:
            raise DescriptionError(f"{where}: pattern must be a non-empty string")
        if match not in ("exact", "regex"):
            raise DescriptionError(f"{where}: match must be 'exact' or 'regex'")
        if match == "regex":
            try:
                re.compile(pattern)
            except re.error as exc:
                raise DescriptionError(f"{where}: bad regex {pattern!r}: {exc}") from exc
        key = (match, pattern.upper())
        if key in seen:
            raise DescriptionError(f"{where}: duplicate pattern {pattern!r}")
        seen.add(key)
        validated.append({"pattern": pattern, "match": match, **validate_description(entry, where)})
    return validated


def describe(name: str, entries: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Description for one top-level name, exact match before regex.

    Regex entries may use {name} and {stem} in the title, where stem
    is the name with a trailing DEMO marker removed, for honest
    generic labels such as a demo folder whose game stays unidentified
    beyond its own name.
    """
    upper = name.upper()
    for entry in entries:
        if entry["match"] == "exact" and entry["pattern"].upper() == upper:
            return validate_description(entry, f"description for {name}")
    for entry in entries:
        if entry["match"] != "regex":
            continue
        if re.match(entry["pattern"], name, flags=re.IGNORECASE):
            stem = re.sub(r"[-_ ]?DEMO$", "", name, flags=re.IGNORECASE) or name
            title = entry["title"].replace("{name}", name).replace("{stem}", stem)
            return validate_description({**entry, "title": title}, f"description for {name}")
    return None


def apply_descriptions(
    summary: dict[str, Any] | None,
    entries: list[dict[str, Any]],
    *,
    authoritative: bool = False,
) -> dict[str, Any] | None:
    """Attach descriptions to a contents summary top-level rows in place.

    Hand mapping wins over scan data. By default a row that already
    carries a description keeps it (merge fills blanks only); with
    authoritative=True the mapping is reapplied in full, so editing
    or removing a mapping entry updates the rebuilt catalog instead
    of leaving a stale title behind. Rows with no mapping entry get
    description null, never a fabricated title.
    """
    if not summary:
        return summary
    for row in summary.get("top_level", []):
        if row.get("description") and not authoritative:
            row["description"] = validate_description(
                row["description"], f"description for {row.get('name')}"
            )
        else:
            row["description"] = describe(row["name"], entries) if entries else None
    return summary


def description_coverage(discs: list[dict[str, Any]]) -> dict[str, Any]:
    """Coverage of descriptions across catalog discs, by rows and bytes."""
    buckets: dict[str, dict[str, int]] = {
        confidence: {"rows": 0, "bytes": 0}
        for confidence in (*DESCRIPTION_CONFIDENCES, "unidentified")
    }
    total_rows = 0
    total_bytes = 0
    for disc in discs:
        summary = disc.get("contents_summary") or {}
        for row in summary.get("top_level", []):
            total_rows += 1
            total_bytes += row.get("bytes", 0)
            description = row.get("description")
            confidence = description["confidence"] if description else "unidentified"
            buckets[confidence]["rows"] += 1
            buckets[confidence]["bytes"] += row.get("bytes", 0)
    return {"total_rows": total_rows, "total_bytes": total_bytes, "by_confidence": buckets}


def derive_contents(summary: dict[str, Any] | None) -> dict[str, Any] | None:
    """Derived Demos/Extras/Patches lists from described top-level rows.

    Confirmed and likely identifications only; unknown and
    unidentified rows are excluded from the lists but counted in the
    coverage fields so a short list never implies a sparse disc.
    Items keep disc order (largest first, as summarized) and carry
    their on-disc name, kind, confidence, and curated link if any.
    """
    if not summary:
        return None
    rows = summary.get("top_level", [])
    derived: dict[str, Any] = {"demos": [], "extras": [], "patches": []}
    identified = 0
    for row in rows:
        description = row.get("description")
        if not description or description["confidence"] not in ("confirmed", "likely"):
            continue
        identified += 1
        for section, kinds in DERIVED_SECTIONS.items():
            if description["kind"] in kinds:
                item = {
                    "title": description["title"],
                    "name": row["name"],
                    "kind": description["kind"],
                    "confidence": description["confidence"],
                }
                if description.get("link"):
                    item["link"] = description["link"]
                derived[section].append(item)
                break
    derived["identified"] = identified
    derived["top_level_total"] = len(rows)
    return derived
