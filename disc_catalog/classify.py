"""Heuristic content classification by extension and path.

This is a labeling aid for browsing, not a statement about what a file
actually is. The UI says so wherever a category is shown. Categories
cover the payload shapes cover discs actually carry: game data files,
shared libraries and drivers, installer payloads, and configuration,
so the residual "other" bucket stays a minority instead of the norm.
"""

from __future__ import annotations

_VIDEO = {
    ".avi",
    ".mpg",
    ".mpeg",
    ".mov",
    ".bik",
    ".smk",
    ".wmv",
    ".mp4",
    ".flc",
    ".fli",
    ".mve",
    ".mux",
    ".san",
    ".jv",
    ".dxr",
    ".dcr",
}
_AUDIO = {
    ".wav",
    ".mp3",
    ".mid",
    ".midi",
    ".ogg",
    ".wma",
    ".aif",
    ".aiff",
    ".voc",
    ".xmi",
    ".mus",
    ".sfx",
    ".aud",
    ".tlk",
    ".ubx",
    ".ubb",
}
_DOCS = {
    ".txt",
    ".pdf",
    ".doc",
    ".htm",
    ".html",
    ".rtf",
    ".md",
    ".nfo",
    ".diz",
    ".wri",
    ".hlp",
    ".url",
    ".me",
}
_ARCHIVES = {
    ".zip",
    ".rar",
    ".7z",
    ".cab",
    ".arj",
    ".lzh",
    ".gz",
    ".tar",
    ".z",
    ".001",
    ".a00",
    ".r00",
}
_IMAGES = {
    ".bmp",
    ".jpg",
    ".jpeg",
    ".gif",
    ".png",
    ".pcx",
    ".tga",
    ".ico",
    ".pic",
    ".cel",
    ".lbm",
    ".iff",
    ".tif",
    ".tiff",
    ".sfd",
}
_EXECUTABLES = {".exe", ".com", ".bat", ".cmd", ".scr"}
_LIBRARIES = {
    ".dll",
    ".drv",
    ".vxd",
    ".ocx",
    ".sys",
    ".386",
    ".cpl",
    ".acm",
    ".ax",
    ".dpl",
    ".bpl",
}
_CONFIG = {".ini", ".inf", ".cfg", ".reg", ".cnf", ".fmt"}
# Game data payloads: the bulk of a demo folder by bytes. Extensions
# here are container and asset formats from 1990s engines, grouped so
# browsing shows them as game data rather than an undifferentiated
# "other". Still a heuristic: .dat and .bin are generic containers.
_GAME_DATA = {
    ".dat",
    ".pak",
    ".wad",
    ".grp",
    ".bin",
    ".lib",
    ".mpq",
    ".rez",
    ".big",
    ".vol",
    ".hog",
    ".pig",
    ".mix",
    ".rts",
    ".dta",
    ".lvl",
    ".map",
    ".bsp",
    ".mdl",
    ".spr",
    ".shp",
    ".tex",
    ".anm",
    ".chk",
    ".dfa",
    ".act",
    ".vsr",
    ".ply",
    ".adt",
    ".raw",
    ".loc",
    ".cif",
    ".sxx",
    ".acv",
    ".csp",
    ".dig",
    ".bit",
    ".tab",
    ".sky",
    ".zb",
    ".ins",
    ".mw4",
    ".fil",
    ".tre",
    ".znm",
    ".crx",
    ".rdt",
    ".clu",
    ".res",
    ".sol",
    ".hpf",
    ".gob",
    ".lfd",
    ".pod",
    ".rfa",
    ".sga",
    ".vpp",
    ".xpk",
    ".utx",
    ".uax",
    ".umx",
    ".unr",
    ".u",
    ".int",
    ".hqr",
    ".jll",
    ".rbh",
    ".sav",
    ".dmo",
    ".key",
    ".bif",
    ".are",
    ".cre",
    ".itm",
    ".sto",
    ".dlg",
    ".2da",
    ".erf",
    ".hak",
    ".mod",
    ".nwm",
    ".bic",
    ".utc",
    ".uti",
    ".utt",
    ".uts",
    ".wba",
    ".mdi",
    ".aai",
    ".fnt",
    ".fon",
    ".ttf",
    ".pal",
}
_PATCH_WORDS = ("patch", "update", "hotfix")
_INSTALL_WORDS = ("setup", "install", "autorun")


def _extension(path: str) -> str:
    name = path.rsplit("/", 1)[-1]
    if "." not in name:
        return ""
    return "." + name.rsplit(".", 1)[-1].lower()


def classify(path: str) -> str:
    lowered = path.lower()
    name = lowered.rsplit("/", 1)[-1]
    ext = _extension(path)
    if any(word in lowered for word in _PATCH_WORDS):
        return "patch"
    if ext in _EXECUTABLES and any(word in name for word in _INSTALL_WORDS):
        return "installer"
    if ext in _EXECUTABLES:
        return "executable"
    if ext == ".msi":
        return "installer"
    # InstallShield compressed payloads: _INST32I.EX_, DATA1.CAB style
    # companions and split-archive parts ending in an underscore.
    if ext.endswith("_") and len(ext) == 4:
        return "archive"
    if ext in _VIDEO:
        return "video"
    if ext in _AUDIO:
        return "audio"
    if ext in _DOCS:
        return "docs"
    if ext in _ARCHIVES:
        return "archive"
    if ext in _IMAGES:
        return "image"
    if ext in _LIBRARIES:
        return "library"
    if ext in _CONFIG:
        return "config"
    if ext in _GAME_DATA:
        return "game-data"
    return "other"
