"""Cue sheet parsing: track layout for BIN/CUE disc images.

Only the preservation-relevant facts are extracted: which files the cue
references, each track's number and type (data or audio), and pregap or
index times where stated. A malformed cue raises CueError so the scan
can record the failure per disc without aborting the whole run.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

_FILE_RE = re.compile(r'^FILE\s+"([^"]+)"\s+(\S+)\s*$', re.IGNORECASE)
_FILE_BARE_RE = re.compile(r"^FILE\s+(\S+)\s+(\S+)\s*$", re.IGNORECASE)
_TRACK_RE = re.compile(r"^TRACK\s+(\d+)\s+(\S+)\s*$", re.IGNORECASE)
_INDEX_RE = re.compile(r"^INDEX\s+(\d+)\s+(\d+):(\d{2}):(\d{2})\s*$", re.IGNORECASE)
_PREGAP_RE = re.compile(r"^PREGAP\s+(\d+):(\d{2}):(\d{2})\s*$", re.IGNORECASE)
# Track modes that carry a data payload versus CD audio.
_DATA_MODES = {
    "MODE1/2048",
    "MODE1/2352",
    "MODE2/2048",
    "MODE2/2324",
    "MODE2/2336",
    "MODE2/2352",
    "CDI/2336",
    "CDI/2352",
}
_AUDIO_MODES = {"AUDIO"}


class CueError(ValueError):
    """Raised when a cue sheet cannot be parsed."""


def _frames(minutes: str, seconds: str, frames: str) -> int:
    return (int(minutes) * 60 + int(seconds)) * 75 + int(frames)


def parse_cue_text(text: str, source: str = "<cue>") -> dict[str, Any]:
    """Parse cue sheet text into a track layout record."""
    files: list[dict[str, Any]] = []
    current_file: dict[str, Any] | None = None
    current_track: dict[str, Any] | None = None
    for lineno, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        keyword = line.split(None, 1)[0].upper()
        if keyword == "FILE":
            match = _FILE_RE.match(line) or _FILE_BARE_RE.match(line)
            if match is None:
                raise CueError(f"{source}:{lineno}: malformed FILE line: {line!r}")
            current_file = {
                "filename": match.group(1),
                "file_type": match.group(2).upper(),
                "tracks": [],
            }
            files.append(current_file)
            current_track = None
        elif keyword == "TRACK":
            if current_file is None:
                raise CueError(f"{source}:{lineno}: TRACK before any FILE")
            match = _TRACK_RE.match(line)
            if match is None:
                raise CueError(f"{source}:{lineno}: malformed TRACK line: {line!r}")
            mode = match.group(2).upper()
            if mode in _DATA_MODES:
                kind = "data"
            elif mode in _AUDIO_MODES:
                kind = "audio"
            else:
                raise CueError(f"{source}:{lineno}: unknown track mode {mode!r}")
            current_track = {
                "number": int(match.group(1)),
                "mode": mode,
                "kind": kind,
                "pregap_frames": None,
                "index_frames": {},
            }
            current_file["tracks"].append(current_track)
        elif keyword == "INDEX":
            if current_track is None:
                raise CueError(f"{source}:{lineno}: INDEX before any TRACK")
            match = _INDEX_RE.match(line)
            if match is None:
                raise CueError(f"{source}:{lineno}: malformed INDEX line: {line!r}")
            current_track["index_frames"][match.group(1)] = _frames(
                match.group(2), match.group(3), match.group(4)
            )
        elif keyword == "PREGAP":
            if current_track is None:
                raise CueError(f"{source}:{lineno}: PREGAP before any TRACK")
            match = _PREGAP_RE.match(line)
            if match is None:
                raise CueError(f"{source}:{lineno}: malformed PREGAP line: {line!r}")
            current_track["pregap_frames"] = _frames(match.group(1), match.group(2), match.group(3))
        elif keyword in (
            "REM",
            "CATALOG",
            "CDTEXTFILE",
            "FLAGS",
            "ISRC",
            "PERFORMER",
            "SONGWRITER",
            "TITLE",
            "POSTGAP",
        ):
            continue
        else:
            raise CueError(f"{source}:{lineno}: unrecognized cue command {keyword!r}")
    if not files:
        raise CueError(f"{source}: no FILE entries")
    tracks = [track for entry in files for track in entry["tracks"]]
    if not tracks:
        raise CueError(f"{source}: no TRACK entries")
    return {
        "files": files,
        "track_count": len(tracks),
        "data_tracks": sum(1 for track in tracks if track["kind"] == "data"),
        "audio_tracks": sum(1 for track in tracks if track["kind"] == "audio"),
    }


def parse_cue(path: Path) -> dict[str, Any]:
    """Parse a cue sheet file. Cue sheets are small; read whole."""
    try:
        text = path.read_text(encoding="utf-8-sig", errors="strict")
    except UnicodeDecodeError:
        text = path.read_text(encoding="cp1252")
    layout = parse_cue_text(text, source=path.name)
    layout["cue_filename"] = path.name
    return layout
