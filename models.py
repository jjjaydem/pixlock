from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class ResourceType(str, Enum):
    IMAGE = "Images"
    PDF = "PDFs"
    DOC = "Docs"
    VIDEO = "Video"
    AUDIO = "Audio"
    OTHER = "Other"


class DownloadStatus(str, Enum):
    PENDING = "Pending"
    DOWNLOADING = "Downloading"
    DONE = "Done"
    FAILED = "Failed"


@dataclass(slots=True)
class ResourceItem:
    index: int
    url: str
    text: str = ""
    resource_type: ResourceType = ResourceType.OTHER
    selected: bool = True
    status: DownloadStatus = DownloadStatus.PENDING
    preview: str = ""
    filename: str = ""
    domain: str = ""
    size_bytes: int | None = None
    saved_path: Path | None = None
    error: str = ""


@dataclass(slots=True)
class DownloadSettings:
    filename_pattern: str = "{name}"
    min_size_bytes: int = 0
    organize_files: bool = True
    parallel_downloads: int = 4


@dataclass(slots=True)
class DownloadResult:
    item: ResourceItem
    ok: bool
    path: Path | None = None
    error: str = ""


@dataclass(slots=True)
class ScanResult:
    source_url: str
    items: list[ResourceItem] = field(default_factory=list)
    error: str = ""
