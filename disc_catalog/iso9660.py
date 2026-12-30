"""A small, dependency-free ISO 9660 reader.

Reads the primary volume descriptor and, when present, a Joliet
supplementary volume descriptor (preferred for long, mixed-case names).
Walks the directory tree, including directories that span multiple
2048-byte sectors. Rock Ridge extensions are not parsed; discs that only
carry Rock Ridge names fall back to the plain ISO 9660 names.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from pathlib import Path

SECTOR_SIZE = 2048
SYSTEM_AREA_SECTORS = 16


class IsoError(ValueError):
    """Raised when a file is not a readable ISO 9660 image."""


@dataclass
class IsoFile:
    path: str
    size_bytes: int
    modified: str | None
    is_directory: bool = False


@dataclass
class IsoImage:
    volume_label: str
    volume_size_bytes: int
    joliet: bool
    files: list[IsoFile] = field(default_factory=list)


def _both_endian_32(raw: bytes, offset: int) -> int:
    little = struct.unpack_from("<I", raw, offset)[0]
    big = struct.unpack_from(">I", raw, offset + 4)[0]
    if little != big:
        raise IsoError(f"both-endian field mismatch at offset {offset}: {little} != {big}")
    return little


def _both_endian_16(raw: bytes, offset: int) -> int:
    little = struct.unpack_from("<H", raw, offset)[0]
    big = struct.unpack_from(">H", raw, offset + 2)[0]
    if little != big:
        raise IsoError(f"both-endian field mismatch at offset {offset}: {little} != {big}")
    return little


def _record_date(raw: bytes) -> str | None:
    year, month, day, hour, minute, second = raw[:6]
    if month == 0 or day == 0:
        return None
    return f"{1900 + year:04d}-{month:02d}-{day:02d}T{hour:02d}:{minute:02d}:{second:02d}"


@dataclass
class _DirRecord:
    extent: int
    size: int
    flags: int
    modified: str | None
    name_bytes: bytes

    @property
    def is_directory(self) -> bool:
        return bool(self.flags & 0x02)


def _parse_record(raw: bytes, offset: int) -> _DirRecord:
    length = raw[offset]
    if length < 34:
        raise IsoError(f"directory record too short: {length} bytes")
    record = raw[offset : offset + length]
    name_length = record[32]
    return _DirRecord(
        extent=_both_endian_32(record, 2),
        size=_both_endian_32(record, 10),
        flags=record[25],
        modified=_record_date(record[18:25]),
        name_bytes=record[33 : 33 + name_length],
    )


def _clean_name(name: str) -> str:
    if ";" in name:
        name = name.split(";", 1)[0]
    if name.endswith("."):
        name = name[:-1]
    return name


class _Reader:
    def __init__(self, handle) -> None:
        self._handle = handle

    def read_sector(self, sector: int, count: int = 1) -> bytes:
        self._handle.seek(sector * SECTOR_SIZE)
        data = self._handle.read(count * SECTOR_SIZE)
        if len(data) < count * SECTOR_SIZE:
            raise IsoError(f"unexpected end of image at sector {sector}")
        return data

    def read_extent(self, extent: int, size: int) -> bytes:
        sectors = (size + SECTOR_SIZE - 1) // SECTOR_SIZE
        return self.read_sector(extent, sectors)[:size]


def _walk(
    reader: _Reader,
    record: _DirRecord,
    prefix: str,
    joliet: bool,
    out: list[IsoFile],
    depth: int = 0,
) -> None:
    if depth > 32:
        raise IsoError("directory tree deeper than 32 levels, refusing to recurse")
    data = reader.read_extent(record.extent, record.size)
    offset = 0
    while offset < len(data):
        if data[offset] == 0:
            # Records never cross a sector boundary; padding runs to the
            # next sector.
            offset = ((offset // SECTOR_SIZE) + 1) * SECTOR_SIZE
            continue
        entry = _parse_record(data, offset)
        offset += data[offset]
        if entry.name_bytes in (b"\x00", b"\x01"):
            continue  # "." and ".."
        if joliet:
            name = entry.name_bytes.decode("utf-16-be", errors="replace")
        else:
            name = entry.name_bytes.decode("ascii", errors="replace")
        name = _clean_name(name)
        if not name:
            continue
        path = f"{prefix}/{name}" if prefix else name
        out.append(
            IsoFile(
                path=path,
                size_bytes=entry.size,
                modified=entry.modified,
                is_directory=entry.is_directory,
            )
        )
        if entry.is_directory:
            _walk(reader, entry, path, joliet, out, depth + 1)


def _is_joliet(descriptor: bytes) -> bool:
    escapes = descriptor[88:120]
    return any(marker in escapes for marker in (b"%/@", b"%/C", b"%/E"))


def parse_iso(path: str | Path) -> IsoImage:
    """Parse an ISO 9660 image and return its volume info and file list."""
    with open(path, "rb") as handle:
        reader = _Reader(handle)
        primary: bytes | None = None
        joliet: bytes | None = None
        sector = SYSTEM_AREA_SECTORS
        while True:
            descriptor = reader.read_sector(sector)
            if descriptor[1:6] != b"CD001":
                raise IsoError(f"{path}: no ISO 9660 volume descriptor at sector {sector}")
            kind = descriptor[0]
            if kind == 1 and primary is None:
                primary = descriptor
            elif kind == 2 and joliet is None and _is_joliet(descriptor):
                joliet = descriptor
            elif kind == 255:
                break
            sector += 1
            if sector > SYSTEM_AREA_SECTORS + 64:
                raise IsoError(f"{path}: volume descriptor set never terminates")
        if primary is None:
            raise IsoError(f"{path}: missing primary volume descriptor")

        chosen = joliet if joliet is not None else primary
        if joliet is not None:
            label = chosen[40:72].decode("utf-16-be", errors="replace").strip(" \x00")
        else:
            label = chosen[40:72].decode("ascii", errors="replace").strip(" \x00")
        block_size = _both_endian_16(primary, 128)
        volume_blocks = _both_endian_32(primary, 80)
        root = _parse_record(chosen, 156)
        files: list[IsoFile] = []
        _walk(reader, root, "", joliet is not None, files)
        files.sort(key=lambda item: item.path.lower())
        return IsoImage(
            volume_label=label,
            volume_size_bytes=volume_blocks * block_size,
            joliet=joliet is not None,
            files=files,
        )
