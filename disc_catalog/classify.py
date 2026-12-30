"""Heuristic content classification by extension and path.

This is a labeling aid for browsing, not a statement about what a file
actually is. The UI says so wherever a category is shown.
"""

from __future__ import annotations

_VIDEO = {".avi", ".mpg", ".mpeg", ".mov", ".bik", ".smk", ".wmv", ".mp4", ".flc", ".fli"}
_AUDIO = {".wav", ".mp3", ".mid", ".midi", ".ogg", ".wma", ".aif", ".aiff"}
_DOCS = {".txt", ".pdf", ".doc", ".htm", ".html", ".rtf", ".md", ".nfo", ".diz"}
_ARCHIVES = {".zip", ".rar", ".7z", ".cab", ".arj", ".lzh", ".gz", ".tar"}
_IMAGES = {".bmp", ".jpg", ".jpeg", ".gif", ".png", ".pcx", ".tga"}
_EXECUTABLES = {".exe", ".com", ".bat", ".cmd", ".scr"}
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
    return "other"
