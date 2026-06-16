from __future__ import annotations

import asyncio
from collections import Counter
from pathlib import Path

from PySide6.QtCore import QObject, QThread, Qt, Signal, Slot
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from downloader import download_items, download_zip
from models import DownloadSettings, DownloadStatus, ResourceItem, ResourceType
from scanner import scan_page
from utils import export_history_csv, format_size


TYPE_FILTERS = {
    "All": None,
    "Images": ResourceType.IMAGE,
    "PDF": ResourceType.PDF,
    "Docs": ResourceType.DOC,
    "Video": ResourceType.VIDEO,
    "Audio": ResourceType.AUDIO,
}


class ScanWorker(QObject):
    finished = Signal(object)

    def __init__(self, url: str) -> None:
        super().__init__()
        self.url = url

    @Slot()
    def run(self) -> None:
        self.finished.emit(scan_page(self.url))


class DownloadWorker(QObject):
    progress = Signal(int, str, object, str)
    finished = Signal(object)

    def __init__(self, items: list[ResourceItem], target: Path, settings: DownloadSettings, zip_mode: bool) -> None:
        super().__init__()
        self.items = items
        self.target = target
        self.settings = settings
        self.zip_mode = zip_mode

    @Slot()
    def run(self) -> None:
        def on_progress(item: ResourceItem, status: DownloadStatus, size: int | None, error: str) -> None:
            self.progress.emit(item.index, status.value, size, error)

        if self.zip_mode:
            results = asyncio.run(download_zip(self.items, self.target, self.settings, on_progress))
        else:
            results = asyncio.run(download_items(self.items, self.target, self.settings, on_progress))
        self.finished.emit(results)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Simple Mass Downloader")
        self.resize(1320, 820)
        self.items: list[ResourceItem] = []
        self.active_type_filter: ResourceType | None = None
        self.scan_thread: QThread | None = None
        self.download_thread: QThread | None = None
        self.scan_worker: ScanWorker | None = None
        self.download_worker: DownloadWorker | None = None
        self._build_ui()

    def _build_ui(self) -> None:
        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_home())
        self.stack.addWidget(self._build_dashboard())
        self.setCentralWidget(self.stack)

    def _build_home(self) -> QWidget:
        page = QWidget()
        root = QVBoxLayout(page)
        root.setContentsMargins(34, 28, 34, 34)
        root.setSpacing(20)

        title = QLabel("Hippo Mass Downloader")
        title.setObjectName("AppTitle")
        root.addWidget(title)

        section = QLabel("Extract from current page")
        section.setObjectName("SectionTitle")
        root.addWidget(section)

        card = QFrame()
        card.setObjectName("Card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(24, 24, 24, 24)
        card_layout.setSpacing(16)

        card_title = QLabel("All Resources")
        card_title.setObjectName("SectionTitle")
        card_layout.addWidget(card_title)

        url_row = QHBoxLayout()
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("https://example.com/page")
        self.scan_button = QPushButton("Scan")
        self.scan_button.setObjectName("PrimaryButton")
        self.scan_button.clicked.connect(self.start_scan)
        url_row.addWidget(self.url_input, 1)
        url_row.addWidget(self.scan_button)
        card_layout.addLayout(url_row)

        filter_row = QHBoxLayout()
        for label in TYPE_FILTERS:
            button = QPushButton(label)
            button.clicked.connect(lambda _checked=False, name=label: self.set_type_filter(name))
            filter_row.addWidget(button)
        filter_row.addStretch(1)
        card_layout.addLayout(filter_row)

        options = QLabel("More Options")
        options.setObjectName("SectionTitle")
        card_layout.addWidget(options)
        option_row = QHBoxLayout()
        paste = QPushButton("Paste Links")
        paste.clicked.connect(self.paste_links)
        pattern = QPushButton("URL Pattern")
        pattern.clicked.connect(lambda: QMessageBox.information(self, "URL Pattern", "URL pattern input is reserved for a future batch scanner."))
        dashboard = QPushButton("Open Dashboard")
        dashboard.clicked.connect(lambda: self.stack.setCurrentIndex(1))
        option_row.addWidget(paste)
        option_row.addWidget(pattern)
        option_row.addWidget(dashboard)
        option_row.addStretch(1)
        card_layout.addLayout(option_row)

        self.home_progress = QProgressBar()
        self.home_progress.setRange(0, 1)
        self.home_progress.setValue(0)
        card_layout.addWidget(self.home_progress)
        self.home_status = QLabel("Ready")
        card_layout.addWidget(self.home_status)

        root.addWidget(card)
        root.addStretch(1)
        return page

    def _build_dashboard(self) -> QWidget:
        page = QWidget()
        root = QHBoxLayout(page)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(18)

        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(300)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(18, 18, 18, 18)
        side.setSpacing(12)

        side.addWidget(self._label("Quick Stats", True))
        self.stats_label = QLabel("Total: 0\nImages: 0\nPDFs: 0\nDocs: 0\nVideo: 0\nAudio: 0")
        side.addWidget(self.stats_label)
        side.addWidget(self._label("Filter by Domain", True))
        self.domain_filter = QComboBox()
        self.domain_filter.addItem("All Domains")
        self.domain_filter.currentTextChanged.connect(self.refresh_table)
        side.addWidget(self.domain_filter)
        side.addWidget(self._label("Download Settings", True))
        side.addWidget(QLabel("Filename Pattern"))
        self.pattern_input = QLineEdit("{name}")
        side.addWidget(self.pattern_input)
        side.addWidget(QLabel("Minimum File Size"))
        self.min_size_input = QSpinBox()
        self.min_size_input.setRange(0, 1000000)
        self.min_size_input.setSuffix(" KB")
        side.addWidget(self.min_size_input)
        self.organize_checkbox = QCheckBox("Organize Files")
        self.organize_checkbox.setChecked(True)
        side.addWidget(self.organize_checkbox)
        side.addWidget(QLabel("Parallel Downloads"))
        self.parallel_slider = QSlider(Qt.Horizontal)
        self.parallel_slider.setRange(1, 12)
        self.parallel_slider.setValue(4)
        self.parallel_value = QLabel("4")
        self.parallel_slider.valueChanged.connect(lambda value: self.parallel_value.setText(str(value)))
        side.addWidget(self.parallel_slider)
        side.addWidget(self.parallel_value)
        side.addStretch(1)
        root.addWidget(sidebar)

        main = QVBoxLayout()
        search_row = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search files")
        self.search_input.textChanged.connect(self.refresh_table)
        self.select_all = QCheckBox("Select all")
        self.select_all.stateChanged.connect(self.toggle_select_all)
        search_row.addWidget(self.search_input, 1)
        search_row.addWidget(self.select_all)
        main.addLayout(search_row)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["#", "Selected", "Status", "Preview", "Type", "Text", "URL"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 48)
        self.table.setColumnWidth(1, 82)
        self.table.setColumnWidth(2, 110)
        self.table.setColumnWidth(3, 170)
        self.table.setColumnWidth(4, 90)
        self.table.setColumnWidth(5, 240)
        main.addWidget(self.table, 1)

        action_row = QHBoxLayout()
        self.zip_button = QPushButton("Download ZIP")
        self.zip_button.setObjectName("PrimaryButton")
        self.zip_button.clicked.connect(self.download_selected_zip)
        self.folder_button = QPushButton("Save to Folder")
        self.folder_button.setObjectName("SuccessButton")
        self.folder_button.clicked.connect(self.download_selected_folder)
        self.csv_button = QPushButton("Export download history as CSV")
        self.csv_button.clicked.connect(self.export_csv)
        action_row.addWidget(self.zip_button)
        action_row.addWidget(self.folder_button)
        action_row.addWidget(self.csv_button)
        action_row.addStretch(1)
        main.addLayout(action_row)

        self.dashboard_status = QLabel("Ready")
        main.addWidget(self.dashboard_status)
        root.addLayout(main, 1)
        return page

    def _label(self, text: str, title: bool = False) -> QLabel:
        label = QLabel(text)
        if title:
            label.setObjectName("SectionTitle")
        return label

    def set_type_filter(self, name: str) -> None:
        self.active_type_filter = TYPE_FILTERS[name]
        self.stack.setCurrentIndex(1)
        self.refresh_table()

    def paste_links(self) -> None:
        text = self.url_input.text().strip()
        if text:
            self.start_scan()

    def start_scan(self) -> None:
        url = self.url_input.text().strip()
        if not url.startswith(("http://", "https://")):
            QMessageBox.warning(self, "Invalid URL", "Please enter a full URL starting with http:// or https://.")
            return
        self.scan_button.setEnabled(False)
        self.home_progress.setRange(0, 0)
        self.home_status.setText("Scanning page resources...")
        self.scan_thread = QThread()
        self.scan_worker = ScanWorker(url)
        self.scan_worker.moveToThread(self.scan_thread)
        self.scan_thread.started.connect(self.scan_worker.run)
        self.scan_worker.finished.connect(self.scan_finished)
        self.scan_worker.finished.connect(self.scan_worker.deleteLater)
        self.scan_worker.finished.connect(self.scan_thread.quit)
        self.scan_thread.finished.connect(self.scan_thread.deleteLater)
        self.scan_thread.start()

    @Slot(object)
    def scan_finished(self, result) -> None:
        self.scan_button.setEnabled(True)
        self.home_progress.setRange(0, 1)
        self.home_progress.setValue(1)
        if result.error:
            self.home_status.setText(result.error)
            QMessageBox.warning(self, "Scan failed", result.error)
            return
        self.items = result.items
        self.home_status.setText(f"Found {len(self.items)} supported resources.")
        self.update_stats()
        self.refresh_domains()
        self.refresh_table()
        self.stack.setCurrentIndex(1)

    def update_stats(self) -> None:
        counts = Counter(item.resource_type for item in self.items)
        self.stats_label.setText(
            "\n".join(
                [
                    f"Total: {len(self.items)}",
                    f"Images: {counts[ResourceType.IMAGE]}",
                    f"PDFs: {counts[ResourceType.PDF]}",
                    f"Docs: {counts[ResourceType.DOC]}",
                    f"Video: {counts[ResourceType.VIDEO]}",
                    f"Audio: {counts[ResourceType.AUDIO]}",
                ]
            )
        )

    def refresh_domains(self) -> None:
        current = self.domain_filter.currentText()
        self.domain_filter.blockSignals(True)
        self.domain_filter.clear()
        self.domain_filter.addItem("All Domains")
        self.domain_filter.addItems(sorted({item.domain for item in self.items if item.domain}))
        index = self.domain_filter.findText(current)
        self.domain_filter.setCurrentIndex(index if index >= 0 else 0)
        self.domain_filter.blockSignals(False)

    def visible_items(self) -> list[ResourceItem]:
        query = self.search_input.text().strip().lower()
        domain = self.domain_filter.currentText()
        visible = []
        for item in self.items:
            if self.active_type_filter and item.resource_type != self.active_type_filter:
                continue
            if domain != "All Domains" and item.domain != domain:
                continue
            haystack = f"{item.text} {item.url} {item.filename}".lower()
            if query and query not in haystack:
                continue
            visible.append(item)
        return visible

    def refresh_table(self) -> None:
        visible = self.visible_items()
        self.table.setRowCount(len(visible))
        for row, item in enumerate(visible):
            self.table.setItem(row, 0, QTableWidgetItem(str(item.index)))
            checkbox = QCheckBox()
            checkbox.setChecked(item.selected)
            checkbox.stateChanged.connect(lambda state, resource=item: self.set_item_selected(resource, state))
            self.table.setCellWidget(row, 1, checkbox)
            self.table.setItem(row, 2, QTableWidgetItem(item.status.value))
            self.table.setItem(row, 3, QTableWidgetItem(item.preview))
            self.table.setItem(row, 4, QTableWidgetItem(item.resource_type.value))
            self.table.setItem(row, 5, QTableWidgetItem(item.text))
            self.table.setItem(row, 6, QTableWidgetItem(item.url))
        self.dashboard_status.setText(f"Showing {len(visible)} of {len(self.items)} resources.")

    def set_item_selected(self, item: ResourceItem, state: int) -> None:
        item.selected = state == Qt.Checked.value

    def toggle_select_all(self, state: int) -> None:
        checked = state == Qt.Checked.value
        for item in self.visible_items():
            item.selected = checked
        self.refresh_table()

    def selected_items(self) -> list[ResourceItem]:
        return [item for item in self.visible_items() if item.selected]

    def settings(self) -> DownloadSettings:
        return DownloadSettings(
            filename_pattern=self.pattern_input.text().strip() or "{name}",
            min_size_bytes=self.min_size_input.value() * 1024,
            organize_files=self.organize_checkbox.isChecked(),
            parallel_downloads=self.parallel_slider.value(),
        )

    def download_selected_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Choose download folder")
        if folder:
            self.start_download(Path(folder), False)

    def download_selected_zip(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Save ZIP", "downloads.zip", "ZIP files (*.zip)")
        if path:
            self.start_download(Path(path), True)

    def start_download(self, target: Path, zip_mode: bool) -> None:
        items = self.selected_items()
        if not items:
            QMessageBox.information(self, "No files selected", "Select at least one file to download.")
            return
        self.set_download_buttons(False)
        for item in items:
            item.status = DownloadStatus.PENDING
            item.error = ""
        self.refresh_table()
        self.dashboard_status.setText("Downloading selected files...")
        self.download_thread = QThread()
        worker = DownloadWorker(items, target, self.settings(), zip_mode)
        self.download_worker = worker
        self.download_worker.moveToThread(self.download_thread)
        self.download_thread.started.connect(self.download_worker.run)
        self.download_worker.progress.connect(self.download_progress)
        self.download_worker.finished.connect(self.download_finished)
        self.download_worker.finished.connect(self.download_worker.deleteLater)
        self.download_worker.finished.connect(self.download_thread.quit)
        self.download_thread.finished.connect(self.download_thread.deleteLater)
        self.download_thread.start()

    @Slot(int, str, object, str)
    def download_progress(self, index: int, status: str, size: int | None, error: str) -> None:
        for item in self.items:
            if item.index == index:
                item.status = DownloadStatus(status)
                item.size_bytes = size
                item.error = error
                break
        self.refresh_table()

    @Slot(object)
    def download_finished(self, results) -> None:
        for result in results:
            result.item.saved_path = result.path
            if result.error:
                result.item.error = result.error
        ok = sum(1 for result in results if result.ok)
        failed = len(results) - ok
        self.dashboard_status.setText(f"Download complete. Done: {ok}, Failed: {failed}.")
        self.set_download_buttons(True)
        self.refresh_table()

    def set_download_buttons(self, enabled: bool) -> None:
        self.zip_button.setEnabled(enabled)
        self.folder_button.setEnabled(enabled)
        self.csv_button.setEnabled(enabled)

    def export_csv(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export CSV", "download-history.csv", "CSV files (*.csv)")
        if not path:
            return
        try:
            export_history_csv(self.items, Path(path))
            QMessageBox.information(self, "Export complete", f"Saved CSV to:\n{path}")
        except OSError as exc:
            QMessageBox.warning(self, "Export failed", str(exc))
