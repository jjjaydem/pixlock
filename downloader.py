from __future__ import annotations

import asyncio
import zipfile
from pathlib import Path
from typing import Callable

import aiohttp

from models import DownloadResult, DownloadSettings, DownloadStatus, ResourceItem
from utils import safe_filename, unique_path


ProgressCallback = Callable[[ResourceItem, DownloadStatus, int | None, str], None]


def target_path_for_item(item: ResourceItem, folder: Path, settings: DownloadSettings) -> Path:
    base_name = Path(item.filename).stem
    suffix = Path(item.filename).suffix
    pattern_name = settings.filename_pattern.format(
        name=base_name,
        index=item.index,
        type=item.resource_type.value.lower(),
        domain=safe_filename(item.domain),
    )
    filename = safe_filename(pattern_name) + suffix
    target_folder = folder / item.resource_type.value if settings.organize_files else folder
    target_folder.mkdir(parents=True, exist_ok=True)
    return unique_path(target_folder / filename)


async def download_items(
    items: list[ResourceItem],
    folder: Path,
    settings: DownloadSettings,
    progress: ProgressCallback | None = None,
) -> list[DownloadResult]:
    timeout = aiohttp.ClientTimeout(total=180)
    connector = aiohttp.TCPConnector(limit=max(1, settings.parallel_downloads))
    semaphore = asyncio.Semaphore(max(1, settings.parallel_downloads))
    results: list[DownloadResult] = []

    async with aiohttp.ClientSession(timeout=timeout, connector=connector) as session:
        async def fetch(item: ResourceItem) -> DownloadResult:
            async with semaphore:
                if progress:
                    progress(item, DownloadStatus.DOWNLOADING, None, "")
                try:
                    async with session.get(item.url) as response:
                        response.raise_for_status()
                        data = await response.read()
                        if len(data) < settings.min_size_bytes:
                            raise ValueError("File is smaller than the minimum size setting.")
                        path = target_path_for_item(item, folder, settings)
                        path.write_bytes(data)
                        if progress:
                            progress(item, DownloadStatus.DONE, len(data), "")
                        return DownloadResult(item=item, ok=True, path=path)
                except Exception as exc:
                    message = str(exc) or exc.__class__.__name__
                    if progress:
                        progress(item, DownloadStatus.FAILED, None, message)
                    return DownloadResult(item=item, ok=False, error=message)

        for result in await asyncio.gather(*(fetch(item) for item in items)):
            results.append(result)
    return results


async def download_zip(
    items: list[ResourceItem],
    zip_path: Path,
    settings: DownloadSettings,
    progress: ProgressCallback | None = None,
) -> list[DownloadResult]:
    temp_folder = zip_path.parent / f".{zip_path.stem}_parts"
    temp_folder.mkdir(parents=True, exist_ok=True)
    results = await download_items(items, temp_folder, settings, progress)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for result in results:
            if result.ok and result.path:
                archive.write(result.path, result.path.name)
    return results
