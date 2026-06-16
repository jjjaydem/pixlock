from __future__ import annotations

import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin

from models import ResourceItem, ScanResult
from utils import classify_url, domain_from_url, filename_from_url, is_supported_resource


REQUEST_TIMEOUT = 25
USER_AGENT = "HippoMassDownloader/1.0 (+https://example.local)"


def scan_page(url: str) -> ScanResult:
    result = ScanResult(source_url=url)
    try:
        response = requests.get(
            url,
            timeout=REQUEST_TIMEOUT,
            headers={"User-Agent": USER_AGENT},
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        result.error = f"Could not load page: {exc}"
        return result

    soup = BeautifulSoup(response.text, "html.parser")
    seen: set[str] = set()
    candidates: list[tuple[str, str, str]] = []

    def add(raw_url: str | None, text: str = "", preview: str = "") -> None:
        if not raw_url:
            return
        absolute = urljoin(url, raw_url.strip())
        if absolute in seen or not is_supported_resource(absolute):
            return
        seen.add(absolute)
        candidates.append((absolute, text.strip(), preview))

    for image in soup.find_all("img"):
        add(image.get("src"), image.get("alt") or image.get("title") or "", image.get("src") or "")
        srcset = image.get("srcset") or ""
        for part in srcset.split(","):
            add(part.strip().split(" ")[0], image.get("alt") or "", part.strip().split(" ")[0])

    for source in soup.find_all(["source", "video", "audio"]):
        add(source.get("src"), source.get("title") or source.name, source.get("src") or "")

    for link in soup.find_all("a"):
        add(link.get("href"), link.get_text(" ", strip=True), "")

    for link in soup.find_all("link"):
        add(link.get("href"), link.get("rel", [""])[0] if link.get("rel") else "", "")

    for index, (resource_url, text, preview) in enumerate(candidates, start=1):
        item_type = classify_url(resource_url)
        result.items.append(
            ResourceItem(
                index=index,
                url=resource_url,
                text=text,
                resource_type=item_type,
                preview=preview or resource_url,
                filename=filename_from_url(resource_url, f"resource-{index}"),
                domain=domain_from_url(resource_url),
            )
        )

    return result
