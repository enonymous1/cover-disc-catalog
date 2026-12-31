"""A small, dependency-free ISO 9660 reader.

Reads the primary volume descriptor and, when present, a Joliet
supplementary volume descriptor (preferred for long, mixed-case names).
Walks the directory tree, including directories that span multiple
2048-byte sectors. Rock Ridge extensions are not parsed; discs that only
carry Rock Ridge names fall back to the plain ISO 9660 names.

Raw BIN images (2352-byte sectors, Mode 1 or Mode 2 Form 1) are read by
detecting where the 2048-byte data payload sits inside each sector and
presenting the same sector interface as a plain ISO. Audio tracks and
Mode 2 Form 2 sectors are not interpreted.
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
    extent: int = 0


@dataclass
class IsoImage:
    volume_label: str
    volume_size_bytes: int
    joliet: bool
    files: list[IsoFile] = field(default_factory=list)
    raw_sector_size: int = SECTOR_SIZE
    sector_count: int = 0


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


BIN_SECTOR_SIZE = 2352
# Data payload offset inside a raw sector: Mode 1 is sync (12) + header
# (4); Mode 2 Form 1 adds an 8-byte subheader after the header.
_BIN_DATA_OFFSETS = (16, 24)


class _Reader:
    def __init__(self, handle, raw_sector_size: int = SECTOR_SIZE, data_offset: int = 0) -> None:
        self._handle = handle
        self._raw_sector_size = raw_sector_size
        self._data_offset = data_offset

    def read_sector(self, sector: int, count: int = 1) -> bytes:
        if self._raw_sector_size == SECTOR_SIZE:
            self._handle.seek(sector * SECTOR_SIZE)
            data = self._handle.read(count * SECTOR_SIZE)
            if len(data) < count * SECTOR_SIZE:
                raise IsoError(f"unexpected end of image at sector {sector}")
            return data
        chunks = []
        for index in range(sector, sector + count):
            self._handle.seek(index * self._raw_sector_size + self._data_offset)
            chunk = self._handle.read(SECTOR_SIZE)
            if len(chunk) < SECTOR_SIZE:
                raise IsoError(f"unexpected end of image at sector {index}")
            chunks.append(chunk)
        return b"".join(chunks)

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
                extent=entry.extent,
            )
        )
        if entry.is_directory:
            _walk(reader, entry, path, joliet, out, depth + 1)


def _is_joliet(descriptor: bytes) -> bool:
    escapes = descriptor[88:120]
    return any(marker in escapes for marker in (b"%/@", b"%/C", b"%/E"))


def _detect_reader(handle, path: str | Path) -> _Reader:
    """Pick the sector layout: plain 2048-byte ISO or raw 2352-byte BIN."""
    handle.seek(0, 2)
    size = handle.tell()
    handle.seek(SYSTEM_AREA_SECTORS * SECTOR_SIZE + 1)
    if handle.read(5) == b"CD001":
        return _Reader(handle)
    if size % BIN_SECTOR_SIZE == 0:
        for offset in _BIN_DATA_OFFSETS:
            handle.seek(SYSTEM_AREA_SECTORS * BIN_SECTOR_SIZE + offset + 1)
            if handle.read(5) == b"CD001":
                return _Reader(handle, BIN_SECTOR_SIZE, offset)
    raise IsoError(f"{path}: no ISO 9660 volume descriptor at sector {SYSTEM_AREA_SECTORS}")


def parse_iso(path: str | Path) -> IsoImage:
    """Parse an ISO 9660 image (ISO or raw BIN) and return volume info."""
    with open(path, "rb") as handle:
        reader = _detect_reader(handle, path)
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
        handle.seek(0, 2)
        image_bytes = handle.tell()
        return IsoImage(
            volume_label=label,
            volume_size_bytes=volume_blocks * block_size,
            joliet=joliet is not None,
            files=files,
            raw_sector_size=reader._raw_sector_size,
            sector_count=image_bytes // reader._raw_sector_size,
        )


def read_iso_file(path: str | Path, extent: int, size_bytes: int) -> bytes:
    """Read one file's bytes from inside an ISO or raw BIN image."""
    chunks = []
    remaining = size_bytes
    sector = extent
    with open(path, "rb") as handle:
        reader = _detect_reader(handle, path)
        while remaining > 0:
            chunk = reader.read_sector(sector)
            take = min(remaining, SECTOR_SIZE)
            chunks.append(chunk[:take])
            remaining -= take
            sector += 1
    return b"".join(chunks)


def hash_iso_file(path: str | Path, extent: int, size_bytes: int) -> str:
    """SHA-256 of one file's bytes inside an ISO or raw BIN image."""
    import hashlib

    digest = hashlib.sha256()
    remaining = size_bytes
    sector = extent
    with open(path, "rb") as handle:
        reader = _detect_reader(handle, path)
        while remaining > 0:
            chunk = reader.read_sector(sector)
            take = min(remaining, SECTOR_SIZE)
            digest.update(chunk[:take])
            remaining -= take
            sector += 1
    return digest.hexdigest()
