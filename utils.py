from __future__ import annotations

import csv
import mimetypes
import re
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from models import ResourceItem, ResourceType


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg"}
PDF_EXTENSIONS = {".pdf"}
DOC_EXTENSIONS = {".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".csv", ".txt"}
VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov"}
AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a"}


def classify_url(url: str, content_type: str = "") -> ResourceType:
    parsed = urlparse(url)
    suffix = Path(unquote(parsed.path)).suffix.lower()
    lowered_type = content_type.lower()

    if suffix in IMAGE_EXTENSIONS or lowered_type.startswith("image/"):
        return ResourceType.IMAGE
    if suffix in PDF_EXTENSIONS or "application/pdf" in lowered_type:
        return ResourceType.PDF
    if suffix in DOC_EXTENSIONS:
        return ResourceType.DOC
    if suffix in VIDEO_EXTENSIONS or lowered_type.startswith("video/"):
        return ResourceType.VIDEO
    if suffix in AUDIO_EXTENSIONS or lowered_type.startswith("audio/"):
        return ResourceType.AUDIO
    return ResourceType.OTHER


def is_supported_resource(url: str) -> bool:
    return classify_url(url) != ResourceType.OTHER


def domain_from_url(url: str) -> str:
    return urlparse(url).netloc.lower()


def safe_filename(value: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", value).strip(" .")
    cleaned = re.sub(r"_+", "_", cleaned)
    return cleaned or "download"


def filename_from_url(url: str, fallback: str = "download") -> str:
    parsed = urlparse(url)
    name = Path(unquote(parsed.path)).name
    if not name:
        query = parse_qs(parsed.query)
        for key in ("file", "filename", "name"):
            if query.get(key):
                name = query[key][0]
                break
    name = safe_filename(name or fallback)
    if "." not in name:
        guessed = mimetypes.guess_extension(mimetypes.guess_type(url)[0] or "")
        if guessed:
            name += guessed
    return name


def unique_path(path: Path) -> Path:
    if not path.exists():
        return path
    stem = path.stem
    suffix = path.suffix
    parent = path.parent
    counter = 2
    while True:
        candidate = parent / f"{stem}-{counter}{suffix}"
        if not candidate.exists():
            return candidate
        counter += 1


def format_size(size: int | None) -> str:
    if size is None:
        return ""
    units = ["B", "KB", "MB", "GB"]
    value = float(size)
    for unit in units:
        if value < 1024 or unit == units[-1]:
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024
    return str(size)


def export_history_csv(items: list[ResourceItem], path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(["#", "status", "type", "text", "url", "filename", "saved_path", "error"])
        for item in items:
            writer.writerow(
                [
                    item.index,
                    item.status.value,
                    item.resource_type.value,
                    item.text,
                    item.url,
                    item.filename,
                    str(item.saved_path or ""),
                    item.error,
                ]
            )
