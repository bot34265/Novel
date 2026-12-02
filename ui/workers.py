"""Background QThread workers for non-blocking GUI operations."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QThread, Signal

from core.exporter_service import ExporterService
from core.importer_service import ImporterService
from core.models import ExportResult, ImportResult, SiteStatus
from parsers.registry import ParserRegistry


class BatchImportWorker(QThread):
    """Imports one or more local files in a background thread."""

    progress = Signal(int, str)
    file_done = Signal(str, object)  # (filename, ImportResult)
    finished_all = Signal(list)  # list[ImportResult]

    def __init__(self, importer: ImporterService, file_paths: list[Path]) -> None:
        super().__init__()
        self.importer = importer
        self.file_paths = file_paths

    def run(self) -> None:
        results: list[ImportResult] = []
        total = max(len(self.file_paths), 1)
        for idx, path in enumerate(self.file_paths):
            base_pct = int((idx / total) * 100)
            span = int(100 / total)

            def _on_progress(sub_pct: int, msg: str) -> None:
                overall = min(99, base_pct + int((sub_pct / 100) * span))
                self.progress.emit(overall, f"[{idx + 1}/{total}] {msg}")

            result = self.importer.import_file(path, progress_callback=_on_progress)
            results.append(result)
            self.file_done.emit(path.name, result)

        self.progress.emit(100, "匯入作業已完成。")
        self.finished_all.emit(results)


class ExportTxtWorker(QThread):
    """Exports a book from SQLite to UTF-8 TXT in a background thread."""

    progress = Signal(int, str)
    finished_export = Signal(object)  # ExportResult

    def __init__(
        self,
        exporter: ExporterService,
        book_id: int,
        output_dir: Path,
        include_metadata: bool = True,
        overwrite: bool = False,
    ) -> None:
        super().__init__()
        self.exporter = exporter
        self.book_id = book_id
        self.output_dir = output_dir
        self.include_metadata = include_metadata
        self.overwrite = overwrite

    def run(self) -> None:
        result: ExportResult = self.exporter.export_txt(
            book_id=self.book_id,
            output_dir=self.output_dir,
            include_metadata=self.include_metadata,
            overwrite=self.overwrite,
            progress_callback=lambda pct, msg: self.progress.emit(pct, msg),
        )
        self.finished_export.emit(result)


class SiteStatusWorker(QThread):
    """Checks public URL accessibility and parser support in a background thread."""

    finished_check = Signal(object)  # SiteStatus

    def __init__(self, registry: ParserRegistry, url: str) -> None:
        super().__init__()
        self.registry = registry
        self.url = url

    def run(self) -> None:
        status: SiteStatus = self.registry.check_url_support(self.url)
        self.finished_check.emit(status)
