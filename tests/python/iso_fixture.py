"""Build synthetic ISO 9660 images in memory for tests.

No binary fixtures and no real disc images are committed to this repo.
"""

from __future__ import annotations

import struct
from pathlib import Path

SECTOR = 2048


def _both32(value: int) -> bytes:
    return struct.pack("<I", value) + struct.pack(">I", value)


def _both16(value: int) -> bytes:
    return struct.pack("<H", value) + struct.pack(">H", value)


def _record(name: bytes, extent: int, size: int, flags: int) -> bytes:
    length = 33 + len(name) + (0 if len(name) % 2 else 1)
    record = bytearray(length)
    record[0] = length
    record[2:10] = _both32(extent)
    record[10:18] = _both32(size)
    record[18:25] = bytes([101, 4, 15, 12, 30, 0, 0])  # 2001-04-15 12:30:00
    record[25] = flags
    record[28:32] = _both16(1)
    record[32] = len(name)
    record[33 : 33 + len(name)] = name
    return bytes(record)


def _directory(entries: list[bytes]) -> bytes:
    """Pack records into sectors, padding so none crosses a boundary."""
    data = bytearray()
    for entry in entries:
        used_in_sector = len(data) % SECTOR
        if used_in_sector + len(entry) > SECTOR:
            data.extend(b"\x00" * (SECTOR - used_in_sector))
        data.extend(entry)
    data.extend(b"\x00" * (-len(data) % SECTOR))
    return bytes(data)


def _descriptor(
    kind: int, label: str, root_record: bytes, total_sectors: int, joliet: bool
) -> bytes:
    sector = bytearray(SECTOR)
    sector[0] = kind
    sector[1:6] = b"CD001"
    sector[6] = 1
    if joliet:
        encoded = label.encode("utf-16-be")[:32]
        sector[40 : 40 + len(encoded)] = encoded
        sector[88:91] = b"%/E"
    else:
        encoded = label.encode("ascii")[:32].ljust(32, b" ")
        sector[40:72] = encoded
    sector[80:88] = _both32(total_sectors)
    sector[128:132] = _both16(SECTOR)
    sector[156 : 156 + len(root_record)] = root_record
    return bytes(sector)


def make_iso(
    path: Path,
    joliet: bool = False,
    filler_files: int = 0,
    readme_text: bytes | None = None,
    demo_text: bytes | None = None,
) -> Path:
    def name(plain: str, pretty: str) -> bytes:
        return pretty.encode("utf-16-be") if joliet else plain.encode("ascii")

    # Layout: 16 PVD, 17 Joliet SVD (optional), then terminator, then data.
    descriptor_count = 3 if joliet else 2
    root_extent = 16 + descriptor_count
    demos_extent = root_extent + 4  # root may span several sectors
    patches_extent = demos_extent + 1
    file_extent = patches_extent + 1

    readme_extent = file_extent + 1
    demo_extent = file_extent + 2
    demos_entries = [
        _record(b"\x00", demos_extent, SECTOR, 2),
        _record(b"\x01", root_extent, SECTOR, 2),
        _record(name("GAME.EXE;1", "Game.exe"), file_extent, 4096, 0),
        _record(name("INTRO.AVI;1", "Intro.avi"), file_extent, 8192, 0),
    ]
    if demo_text is not None:
        assert len(demo_text) <= SECTOR
        demos_entries.append(
            _record(name("FILE_ID.DIZ;1", "FILE_ID.DIZ"), demo_extent, len(demo_text), 0)
        )
    demos_dir = _directory(demos_entries)
    patches_dir = _directory(
        [
            _record(b"\x00", patches_extent, SECTOR, 2),
            _record(b"\x01", root_extent, SECTOR, 2),
            _record(name("PATCH.EXE;1", "Patch.exe"), file_extent, 1024, 0),
        ]
    )
    root_entries = [
        _record(b"\x00", root_extent, SECTOR, 2),
        _record(b"\x01", root_extent, SECTOR, 2),
        _record(name("SETUP.EXE;1", "Setup.exe"), file_extent, 12345, 0),
        _record(
            name("README.TXT;1", "ReadMe.txt"),
            readme_extent if readme_text is not None else file_extent,
            len(readme_text) if readme_text is not None else 321,
            0,
        ),
        _record(name("DEMOS", "Demos"), demos_extent, len(demos_dir), 2),
        _record(name("PATCHES", "Patches"), patches_extent, len(patches_dir), 2),
    ]
    for index in range(filler_files):
        plain = f"FILLER{index:03d}.DAT;1"
        root_entries.append(_record(name(plain, f"Filler{index:03d}.dat"), file_extent, 16, 0))
    root_dir = _directory(root_entries)
    assert len(root_dir) <= 4 * SECTOR
    root_record = _record(b"\x00", root_extent, len(root_dir), 2)

    total_sectors = file_extent + 3
    image = bytearray(total_sectors * SECTOR)
    image[16 * SECTOR : 17 * SECTOR] = _descriptor(
        1, "PCG_TEST_DISC", root_record, total_sectors, joliet=False
    )
    sector = 17
    if joliet:
        image[sector * SECTOR : (sector + 1) * SECTOR] = _descriptor(
            2, "PCG Test Disc", root_record, total_sectors, joliet=True
        )
        sector += 1
    terminator = bytearray(SECTOR)
    terminator[0] = 255
    terminator[1:6] = b"CD001"
    terminator[6] = 1
    image[sector * SECTOR : (sector + 1) * SECTOR] = terminator
    image[root_extent * SECTOR : root_extent * SECTOR + len(root_dir)] = root_dir
    image[demos_extent * SECTOR : demos_extent * SECTOR + len(demos_dir)] = demos_dir
    image[patches_extent * SECTOR : patches_extent * SECTOR + len(patches_dir)] = patches_dir
    if readme_text is not None:
        assert len(readme_text) <= SECTOR
        start = readme_extent * SECTOR
        image[start : start + len(readme_text)] = readme_text
    if demo_text is not None:
        start = demo_extent * SECTOR
        image[start : start + len(demo_text)] = demo_text
    path.write_bytes(bytes(image))
    return path
