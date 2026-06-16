# Simple Mass Downloader

Desktop app for Windows built with Python and PySide6, plus an easy web page mode that runs locally in your browser. It scans a web page URL, extracts supported resources, filters them by type/domain/search text, and downloads selected files to a folder or a ZIP archive.

## Features

- Scan a web page URL without freezing the UI.
- Supports relative URLs with `urllib.parse.urljoin`.
- Detects images, PDFs, documents, video, and audio.
- Search, type filter, domain filter, and selectable rows.
- Download selected files to a folder or ZIP.
- Automatic unique filenames.
- Parallel download limit.
- Status tracking: Pending, Downloading, Done, Failed.
- Export download history as CSV.

## Project Structure

```text
simple_mass_downloader/
  main.py
  app.py
  scanner.py
  downloader.py
  models.py
  utils.py
  styles.qss
  web_app.py
  requirements.txt
  README.md
```

## Install

```powershell
cd "D:\Optiwise Dropbox\Nuttapon Emjai\obsidian\simple_mass_downloader"
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Run as Web Page

Double-click:

```text
start_web.bat
```

Keep the black command window open while using the web page. If it closes, the web page at `127.0.0.1:8765` will stop working.

If this is the first time on a new machine, double-click:

```text
install_and_start_web.bat
```

Or run by command:

```powershell
python web_app.py
```

Then open:

```text
http://127.0.0.1:8765
```

Easy workflow:

1. Paste a website URL.
2. Click `Scan`.
3. Filter by type, domain, or search text.
4. Tick the files you want.
5. Click `Download ZIP` to download through the browser, or `Save to Folder` to save under `simple_mass_downloader\downloads`.
6. Click `Export download history as CSV` when you need a CSV list.

## Run as Desktop App

```powershell
python main.py
```

## Build Windows EXE

Desktop app:

```powershell
pyinstaller --noconfirm --windowed --name "Simple Mass Downloader" --add-data "styles.qss;." main.py
```

The executable will be created under:

```text
dist\Simple Mass Downloader\Simple Mass Downloader.exe
```

Web app:

```powershell
pyinstaller --noconfirm --name "Hippo Mass Downloader Web" web_app.py
```

The executable will be created under:

```text
dist\Hippo Mass Downloader Web\Hippo Mass Downloader Web.exe
```

## Notes

- Some websites block automated requests, require login, or generate resources with JavaScript after page load. Those resources may not appear in the scan.
- The app downloads only selected supported resource types:
  - Images: jpg, jpeg, png, gif, webp, svg
  - PDF: pdf
  - Docs: doc, docx, xls, xlsx, ppt, pptx, csv, txt
  - Video: mp4, webm, mov
  - Audio: mp3, wav, m4a
