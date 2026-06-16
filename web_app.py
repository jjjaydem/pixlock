from __future__ import annotations

import asyncio
import io
import threading
import webbrowser
import zipfile
from pathlib import Path

import aiohttp
from aiohttp import web

from scanner import scan_page
from utils import filename_from_url, safe_filename, unique_path


APP_TITLE = "Hippo Mass Downloader"


HTML = r"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Hippo Mass Downloader</title>
  <style>
    :root {
      --bg: #f5f7fb;
      --panel: #ffffff;
      --line: #dce4ef;
      --text: #1d2733;
      --muted: #667789;
      --blue: #1c73b8;
      --green: #16815f;
      --amber: #b66b16;
      --red: #b42318;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      background: var(--bg);
      color: var(--text);
      font-family: "Segoe UI", Arial, sans-serif;
      font-size: 14px;
    }
    header {
      min-height: 76px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 18px 28px;
      background: #ffffff;
      border-bottom: 1px solid var(--line);
    }
    h1 { margin: 0; font-size: 26px; color: #15334b; }
    main {
      display: grid;
      grid-template-columns: 300px minmax(0, 1fr);
      gap: 18px;
      padding: 18px;
    }
    aside, .panel {
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
    }
    aside {
      padding: 16px;
      display: flex;
      flex-direction: column;
      gap: 14px;
    }
    .panel { padding: 18px; }
    .home {
      display: grid;
      gap: 14px;
      margin-bottom: 18px;
    }
    .url-row, .toolbar, .actions {
      display: flex;
      gap: 10px;
      align-items: center;
      flex-wrap: wrap;
    }
    input, select {
      height: 38px;
      border: 1px solid #cbd6e2;
      border-radius: 6px;
      padding: 0 10px;
      background: white;
      color: var(--text);
    }
    input[type="url"], input[type="search"] { min-width: 280px; flex: 1; }
    button {
      height: 38px;
      border: 1px solid #cbd6e2;
      border-radius: 6px;
      padding: 0 12px;
      background: white;
      color: var(--text);
      cursor: pointer;
      font-weight: 600;
    }
    button:hover { border-color: #7fb9e7; background: #eef7ff; }
    button.primary { background: var(--blue); border-color: var(--blue); color: white; }
    button.success { background: var(--green); border-color: var(--green); color: white; }
    button.active { background: #e7f2fb; border-color: var(--blue); color: #145f99; }
    button:disabled { opacity: .55; cursor: not-allowed; }
    .section-title {
      font-size: 16px;
      font-weight: 700;
      margin: 0 0 8px;
    }
    .muted { color: var(--muted); }
    .stats {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
    }
    .stat {
      border: 1px solid var(--line);
      border-radius: 6px;
      padding: 10px;
      background: #fbfcfe;
    }
    .stat strong { display: block; font-size: 20px; margin-bottom: 2px; }
    label { display: grid; gap: 6px; color: var(--muted); }
    .checkline { display: flex; align-items: center; gap: 8px; color: var(--text); }
    input[type="checkbox"] { width: 16px; height: 16px; }
    input[type="range"] { width: 100%; }
    .path-actions {
      display: grid;
      grid-template-columns: 1fr 1fr 1fr;
      gap: 6px;
    }
    .path-actions button {
      height: 32px;
      padding: 0 8px;
      font-size: 12px;
    }
    .table-wrap {
      overflow: auto;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: white;
      max-height: calc(100vh - 285px);
    }
    table {
      border-collapse: collapse;
      width: 100%;
      min-width: 980px;
    }
    th, td {
      border-bottom: 1px solid #eef2f6;
      padding: 9px 10px;
      text-align: left;
      vertical-align: middle;
    }
    th {
      position: sticky;
      top: 0;
      background: #eef3f8;
      z-index: 1;
      font-weight: 700;
    }
    td.url, td.text, td.preview {
      max-width: 330px;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .status {
      display: inline-flex;
      align-items: center;
      min-width: 88px;
      justify-content: center;
      border-radius: 999px;
      padding: 4px 8px;
      background: #eef2f6;
      color: #445466;
      font-size: 12px;
      font-weight: 700;
    }
    .status.Downloading { color: var(--amber); background: #fff4df; }
    .status.Done { color: var(--green); background: #e7f6ef; }
    .status.Failed { color: var(--red); background: #fdebea; }
    .progress {
      height: 8px;
      background: #dde6ef;
      border-radius: 999px;
      overflow: hidden;
      margin-top: 10px;
    }
    .bar {
      width: 0%;
      height: 100%;
      background: var(--blue);
      transition: width .2s ease;
    }
    @media (max-width: 980px) {
      main { grid-template-columns: 1fr; }
      aside { order: 2; }
      .table-wrap { max-height: none; }
    }
  </style>
</head>
<body>
  <header>
    <h1>Hippo Mass Downloader</h1>
    <span class="muted">Simple Mass Downloader Web</span>
  </header>
  <main>
    <aside>
      <section>
        <p class="section-title">Quick Stats</p>
        <div class="stats">
          <div class="stat"><strong id="totalStat">0</strong>Total</div>
          <div class="stat"><strong id="imageStat">0</strong>Images</div>
          <div class="stat"><strong id="pdfStat">0</strong>PDFs</div>
          <div class="stat"><strong id="docStat">0</strong>Docs</div>
          <div class="stat"><strong id="videoStat">0</strong>Video</div>
          <div class="stat"><strong id="audioStat">0</strong>Audio</div>
        </div>
      </section>
      <label>Filter by Domain
        <select id="domainFilter"><option>All Domains</option></select>
      </label>
      <section>
        <p class="section-title">Download Settings</p>
        <label>Save Location
          <input id="saveLocation" placeholder="D:\Downloads\Hippo">
        </label>
        <div class="path-actions">
          <button id="projectPathButton">Project</button>
          <button id="downloadsPathButton">Downloads</button>
          <button id="desktopPathButton">Desktop</button>
        </div>
        <label>Filename Pattern
          <input id="filenamePattern" value="{name}" title="Use {name}, {index}, {type}, {domain}">
        </label>
        <label>Minimum File Size
          <input id="minSize" type="number" min="0" value="0">
        </label>
        <label class="checkline"><input id="organizeFiles" type="checkbox" checked> Organize Files</label>
        <label>Parallel Downloads: <span id="parallelValue">4</span>
          <input id="parallelDownloads" type="range" min="1" max="12" value="4">
        </label>
      </section>
    </aside>

    <section>
      <div class="panel home">
        <p class="section-title">Extract from current page</p>
        <div class="url-row">
          <input id="urlInput" type="url" placeholder="https://example.com/page">
          <button id="scanButton" class="primary">Scan</button>
        </div>
        <div class="toolbar" id="typeButtons">
          <button data-type="All" class="active">All</button>
          <button data-type="Images">Images</button>
          <button data-type="PDFs">PDF</button>
          <button data-type="Docs">Docs</button>
          <button data-type="Video">Video</button>
          <button data-type="Audio">Audio</button>
        </div>
        <div class="toolbar">
          <button id="pasteButton">Paste Links</button>
          <button id="patternButton">URL Pattern</button>
          <button id="dashboardButton">Open Dashboard</button>
        </div>
        <div class="progress"><div class="bar" id="progressBar"></div></div>
        <span id="statusText" class="muted">Ready</span>
      </div>

      <div class="panel">
        <div class="toolbar">
          <input id="searchInput" type="search" placeholder="Search files">
          <label class="checkline"><input id="selectAll" type="checkbox" checked> Select all</label>
        </div>
        <div class="table-wrap" id="dashboard">
          <table>
            <thead>
              <tr>
                <th>#</th>
                <th>Selected</th>
                <th>Status</th>
                <th>Preview</th>
                <th>Type</th>
                <th>Text</th>
                <th>URL</th>
              </tr>
            </thead>
            <tbody id="resourceRows">
              <tr><td colspan="7" class="muted">Scan a page to show resources.</td></tr>
            </tbody>
          </table>
        </div>
        <div class="actions" style="margin-top: 12px;">
          <button id="zipButton" class="primary">Download ZIP</button>
          <button id="folderButton" class="success">Save to Folder</button>
          <button id="csvButton">Export download history as CSV</button>
        </div>
      </div>
    </section>
  </main>

  <script>
    let resources = [];
    let typeFilter = "All";

    const $ = (id) => document.getElementById(id);
    const statusText = $("statusText");
    const progressBar = $("progressBar");

    function setBusy(isBusy, text) {
      $("scanButton").disabled = isBusy;
      $("zipButton").disabled = isBusy;
      $("folderButton").disabled = isBusy;
      statusText.textContent = text || "Ready";
      progressBar.style.width = isBusy ? "55%" : "100%";
      if (!isBusy) setTimeout(() => progressBar.style.width = "0%", 700);
    }

    function countsByType() {
      const counts = { Images: 0, PDFs: 0, Docs: 0, Video: 0, Audio: 0 };
      for (const item of resources) {
        if (counts[item.type] !== undefined) counts[item.type]++;
      }
      $("totalStat").textContent = resources.length;
      $("imageStat").textContent = counts.Images;
      $("pdfStat").textContent = counts.PDFs;
      $("docStat").textContent = counts.Docs;
      $("videoStat").textContent = counts.Video;
      $("audioStat").textContent = counts.Audio;
    }

    function refreshDomains() {
      const select = $("domainFilter");
      const current = select.value;
      const domains = [...new Set(resources.map(item => item.domain).filter(Boolean))].sort();
      select.innerHTML = `<option>All Domains</option>` + domains.map(domain => `<option>${escapeHtml(domain)}</option>`).join("");
      select.value = domains.includes(current) ? current : "All Domains";
    }

    function visibleResources() {
      const query = $("searchInput").value.trim().toLowerCase();
      const domain = $("domainFilter").value;
      return resources.filter(item => {
        if (typeFilter !== "All" && item.type !== typeFilter) return false;
        if (domain !== "All Domains" && item.domain !== domain) return false;
        const haystack = `${item.text} ${item.url} ${item.filename}`.toLowerCase();
        return !query || haystack.includes(query);
      });
    }

    function renderTable() {
      const rows = $("resourceRows");
      const visible = visibleResources();
      if (!visible.length) {
        rows.innerHTML = `<tr><td colspan="7" class="muted">No resources match the current filter.</td></tr>`;
        return;
      }
      rows.innerHTML = visible.map(item => `
        <tr>
          <td>${item.index}</td>
          <td><input type="checkbox" ${item.selected ? "checked" : ""} data-select="${item.index}"></td>
          <td><span class="status ${item.status}">${item.status}</span></td>
          <td class="preview" title="${escapeHtml(item.preview)}">${escapeHtml(item.preview)}</td>
          <td>${escapeHtml(item.type)}</td>
          <td class="text" title="${escapeHtml(item.text)}">${escapeHtml(item.text)}</td>
          <td class="url" title="${escapeHtml(item.url)}">${escapeHtml(item.url)}</td>
        </tr>
      `).join("");
      rows.querySelectorAll("[data-select]").forEach(box => {
        box.addEventListener("change", () => {
          const item = resources.find(row => row.index === Number(box.dataset.select));
          if (item) item.selected = box.checked;
        });
      });
    }

    function refreshAll() {
      countsByType();
      refreshDomains();
      renderTable();
    }

    function selectedResources() {
      return visibleResources().filter(item => item.selected);
    }

    function settings() {
      return {
        filenamePattern: $("filenamePattern").value || "{name}",
        minSizeBytes: Number($("minSize").value || 0) * 1024,
        organizeFiles: $("organizeFiles").checked,
        parallelDownloads: Number($("parallelDownloads").value || 4),
        saveLocation: $("saveLocation").value.trim()
      };
    }

    function escapeHtml(value) {
      return String(value || "").replace(/[&<>"']/g, ch => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;"
      }[ch]));
    }

    async function scan() {
      const url = $("urlInput").value.trim();
      if (!/^https?:\/\//.test(url)) {
        alert("Please enter a full URL starting with http:// or https://");
        return;
      }
      setBusy(true, "Scanning page resources...");
      try {
        const response = await fetch("/api/scan", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ url })
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || "Scan failed");
        resources = data.items.map(item => ({ ...item, selected: true, status: "Pending" }));
        refreshAll();
        statusText.textContent = `Found ${resources.length} supported resources.`;
      } catch (error) {
        alert(error.message);
        statusText.textContent = error.message;
      } finally {
        setBusy(false, statusText.textContent);
      }
    }

    async function downloadZip() {
      const selected = selectedResources();
      if (!selected.length) {
        alert("Select at least one file.");
        return;
      }
      setBusy(true, "Preparing ZIP download...");
      selected.forEach(item => item.status = "Downloading");
      renderTable();
      try {
        const response = await fetch("/api/download-zip", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ items: selected, settings: settings() })
        });
        if (!response.ok) {
          const data = await response.json();
          throw new Error(data.error || "Download failed");
        }
        const blob = await response.blob();
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = url;
        link.download = "hippo-downloads.zip";
        link.click();
        URL.revokeObjectURL(url);
        selected.forEach(item => item.status = "Done");
        statusText.textContent = "ZIP is ready.";
      } catch (error) {
        selected.forEach(item => item.status = "Failed");
        alert(error.message);
        statusText.textContent = error.message;
      } finally {
        renderTable();
        setBusy(false, statusText.textContent);
      }
    }

    async function saveToFolder() {
      const selected = selectedResources();
      if (!selected.length) {
        alert("Select at least one file.");
        return;
      }
      setBusy(true, "Saving files to selected folder...");
      selected.forEach(item => item.status = "Downloading");
      renderTable();
      try {
        const response = await fetch("/api/save-folder", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ items: selected, settings: settings() })
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || "Download failed");
        selected.forEach(item => item.status = data.failed ? "Failed" : "Done");
        statusText.textContent = `Saved ${data.done} files to ${data.folder}`;
        alert(statusText.textContent);
      } catch (error) {
        selected.forEach(item => item.status = "Failed");
        alert(error.message);
        statusText.textContent = error.message;
      } finally {
        renderTable();
        setBusy(false, statusText.textContent);
      }
    }

    function exportCsv() {
      const out = [["#", "selected", "status", "type", "text", "url", "filename", "domain"]];
      for (const item of resources) {
        out.push([item.index, item.selected, item.status, item.type, item.text, item.url, item.filename, item.domain]);
      }
      const csv = out.map(row => row.map(value => `"${String(value ?? "").replaceAll('"', '""')}"`).join(",")).join("\n");
      const blob = new Blob(["\ufeff" + csv], { type: "text/csv;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "download-history.csv";
      link.click();
      URL.revokeObjectURL(url);
    }

    $("scanButton").addEventListener("click", scan);
    $("urlInput").addEventListener("keydown", event => { if (event.key === "Enter") scan(); });
    $("searchInput").addEventListener("input", renderTable);
    $("domainFilter").addEventListener("change", renderTable);
    $("selectAll").addEventListener("change", event => {
      visibleResources().forEach(item => item.selected = event.target.checked);
      renderTable();
    });
    $("parallelDownloads").addEventListener("input", event => $("parallelValue").textContent = event.target.value);
    $("zipButton").addEventListener("click", downloadZip);
    $("folderButton").addEventListener("click", saveToFolder);
    $("csvButton").addEventListener("click", exportCsv);
    $("pasteButton").addEventListener("click", async () => {
      try {
        $("urlInput").value = await navigator.clipboard.readText();
      } catch {
        alert("Browser did not allow clipboard access.");
      }
    });
    $("patternButton").addEventListener("click", () => alert("Filename Pattern supports {name}, {index}, {type}, {domain}."));
    $("dashboardButton").addEventListener("click", () => $("dashboard").scrollIntoView({ behavior: "smooth" }));
    $("projectPathButton").addEventListener("click", () => setSaveLocation("project"));
    $("downloadsPathButton").addEventListener("click", () => setSaveLocation("downloads"));
    $("desktopPathButton").addEventListener("click", () => setSaveLocation("desktop"));
    $("typeButtons").querySelectorAll("button").forEach(button => {
      button.addEventListener("click", () => {
        $("typeButtons").querySelectorAll("button").forEach(item => item.classList.remove("active"));
        button.classList.add("active");
        typeFilter = button.dataset.type;
        renderTable();
      });
    });

    async function loadLocations() {
      try {
        const response = await fetch("/api/locations");
        const data = await response.json();
        window.hippoLocations = data;
        $("saveLocation").value = data.downloads;
      } catch {
        window.hippoLocations = {};
      }
    }

    function setSaveLocation(name) {
      if (window.hippoLocations && window.hippoLocations[name]) {
        $("saveLocation").value = window.hippoLocations[name];
      }
    }

    loadLocations();
  </script>
</body>
</html>
"""


def item_to_dict(item) -> dict:
    return {
        "index": item.index,
        "url": item.url,
        "text": item.text,
        "type": item.resource_type.value,
        "preview": item.preview,
        "filename": item.filename,
        "domain": item.domain,
        "status": item.status.value,
    }


def settings_from_payload(payload: dict) -> dict:
    settings = payload.get("settings") or {}
    return {
        "filename_pattern": settings.get("filenamePattern") or "{name}",
        "min_size_bytes": int(settings.get("minSizeBytes") or 0),
        "organize_files": bool(settings.get("organizeFiles", True)),
        "parallel_downloads": max(1, min(12, int(settings.get("parallelDownloads") or 4))),
        "save_location": str(settings.get("saveLocation") or "").strip(),
    }


def default_locations() -> dict[str, str]:
    home = Path.home()
    project = Path.cwd() / "downloads"
    downloads = home / "Downloads" / "Hippo Mass Downloader"
    desktop = home / "Desktop" / "Hippo Mass Downloader"
    return {
        "project": str(project),
        "downloads": str(downloads),
        "desktop": str(desktop),
    }


def target_folder_from_settings(settings: dict) -> Path:
    raw_path = settings.get("save_location") or default_locations()["downloads"]
    target = Path(raw_path).expanduser()
    target.mkdir(parents=True, exist_ok=True)
    return target


def build_filename(item: dict, settings: dict, used: set[str]) -> str:
    original = item.get("filename") or filename_from_url(item["url"], f"resource-{item['index']}")
    stem = Path(original).stem
    suffix = Path(original).suffix
    name = settings["filename_pattern"].format(
        name=stem,
        index=item["index"],
        type=str(item.get("type", "")).lower(),
        domain=safe_filename(item.get("domain") or ""),
    )
    filename = safe_filename(name) + suffix
    counter = 2
    while filename.lower() in used:
        filename = f"{safe_filename(name)}-{counter}{suffix}"
        counter += 1
    used.add(filename.lower())
    return filename


async def fetch_bytes(session: aiohttp.ClientSession, item: dict, semaphore: asyncio.Semaphore) -> tuple[dict, bytes | None, str]:
    async with semaphore:
        try:
            async with session.get(item["url"]) as response:
                response.raise_for_status()
                return item, await response.read(), ""
        except Exception as exc:
            return item, None, str(exc) or exc.__class__.__name__


async def download_payload_items(items: list[dict], settings: dict) -> list[tuple[dict, bytes | None, str]]:
    semaphore = asyncio.Semaphore(settings["parallel_downloads"])
    timeout = aiohttp.ClientTimeout(total=180)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        tasks = [fetch_bytes(session, item, semaphore) for item in items]
        return await asyncio.gather(*tasks)


async def index(_request: web.Request) -> web.Response:
    return web.Response(text=HTML, content_type="text/html")


async def api_locations(_request: web.Request) -> web.Response:
    return web.json_response(default_locations())


async def api_scan(request: web.Request) -> web.Response:
    payload = await request.json()
    url = (payload.get("url") or "").strip()
    if not url.startswith(("http://", "https://")):
        return web.json_response({"error": "Please enter a full URL starting with http:// or https://."}, status=400)
    result = await asyncio.to_thread(scan_page, url)
    if result.error:
        return web.json_response({"error": result.error}, status=400)
    return web.json_response({"items": [item_to_dict(item) for item in result.items]})


async def api_download_zip(request: web.Request) -> web.Response:
    payload = await request.json()
    items = payload.get("items") or []
    if not items:
        return web.json_response({"error": "No files selected."}, status=400)
    settings = settings_from_payload(payload)
    used: set[str] = set()
    downloads = await download_payload_items(items, settings)
    buffer = io.BytesIO()
    errors = []
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for item, data, error in downloads:
            if error or data is None:
                errors.append({"url": item.get("url"), "error": error})
                continue
            if len(data) < settings["min_size_bytes"]:
                errors.append({"url": item.get("url"), "error": "File is smaller than minimum size."})
                continue
            filename = build_filename(item, settings, used)
            if settings["organize_files"]:
                filename = f"{safe_filename(item.get('type') or 'Files')}/{filename}"
            archive.writestr(filename, data)
    buffer.seek(0)
    headers = {"Content-Disposition": 'attachment; filename="hippo-downloads.zip"'}
    return web.Response(body=buffer.getvalue(), headers=headers, content_type="application/zip")


async def api_save_folder(request: web.Request) -> web.Response:
    payload = await request.json()
    items = payload.get("items") or []
    if not items:
        return web.json_response({"error": "No files selected."}, status=400)
    settings = settings_from_payload(payload)
    try:
        downloads_dir = target_folder_from_settings(settings)
    except OSError as exc:
        return web.json_response({"error": f"Cannot create save folder: {exc}"}, status=400)
    used: set[str] = set()
    done = 0
    failed = 0
    downloads = await download_payload_items(items, settings)
    for item, data, error in downloads:
        if error or data is None or len(data) < settings["min_size_bytes"]:
            failed += 1
            continue
        filename = build_filename(item, settings, used)
        folder = downloads_dir / safe_filename(item.get("type") or "Files") if settings["organize_files"] else downloads_dir
        folder.mkdir(parents=True, exist_ok=True)
        (folder / filename).write_bytes(data)
        done += 1
    return web.json_response({"done": done, "failed": failed, "folder": str(downloads_dir)})


def create_app() -> web.Application:
    app = web.Application(client_max_size=20 * 1024 * 1024)
    app.router.add_get("/", index)
    app.router.add_get("/api/locations", api_locations)
    app.router.add_post("/api/scan", api_scan)
    app.router.add_post("/api/download-zip", api_download_zip)
    app.router.add_post("/api/save-folder", api_save_folder)
    return app


if __name__ == "__main__":
    import os

    port = int(os.environ.get("PORT", 8765))

    threading.Timer(
        1.0,
        lambda: webbrowser.open(f"http://127.0.0.1:{port}")
    ).start()

    web.run_app(
        create_app(),
        host="0.0.0.0",
        port=port
    )
