"""Page 2: 本機檔案匯入 (TXT / HTML / EPUB import with progress & duplicate prevention)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.importer_service import ImporterService
from core.models import ImportResult
from ui.workers import BatchImportWorker
from utils.config import ConfigManager


class ImportPage(QWidget):
    """Local file importer supporting TXT (UTF-8/GBK/Big5), HTML, and EPUB."""

    library_changed = Signal()

    def __init__(
        self,
        importer: ImporterService,
        config_manager: ConfigManager,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.importer = importer
        self.config_manager = config_manager
        self._selected_files: list[Path] = []
        self._worker: BatchImportWorker | None = None
        self.setAcceptDrops(True)
        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        title = QLabel("本機檔案匯入")
        title.setObjectName("PageTitle")
        subtitle = QLabel(
            "支援匯入 TXT（自動偵測 UTF-8 / GBK / Big5 編碼）、HTML 與 EPUB 電子書，"
            "自動辨識書名與章節並儲存至 SQLite 書庫。原始檔案會完整保留，絕不覆蓋。"
        )
        subtitle.setObjectName("PageSubtitle")
        subtitle.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(subtitle)

        # File selection card
        card = QFrame()
        card.setObjectName("Card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(20, 16, 20, 16)
        card_layout.setSpacing(12)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        self.select_btn = QPushButton("選擇本機檔案...")
        self.select_btn.setObjectName("PrimaryButton")
        self.select_btn.clicked.connect(self._on_select_files)

        self.clear_btn = QPushButton("清空待匯入清單")
        self.clear_btn.clicked.connect(self._on_clear_files)

        self.import_btn = QPushButton("開始匯入至書庫")
        self.import_btn.setObjectName("PrimaryButton")
        self.import_btn.setEnabled(False)
        self.import_btn.clicked.connect(self._on_start_import)

        btn_row.addWidget(self.select_btn)
        btn_row.addWidget(self.clear_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(self.import_btn)
        card_layout.addLayout(btn_row)

        drop_hint = QLabel("提示：可直接將 .txt、.html、.htm、.epub 檔案拖曳至此視窗。")
        drop_hint.setStyleSheet("color: #64748B; font-size: 9pt;")
        card_layout.addWidget(drop_hint)

        self.file_list = QListWidget()
        self.file_list.setMinimumHeight(140)
        card_layout.addWidget(self.file_list)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        card_layout.addWidget(self.progress_bar)

        self.progress_label = QLabel("尚未開始匯入。")
        self.progress_label.setStyleSheet("color: #475569; font-size: 9pt;")
        card_layout.addWidget(self.progress_label)

        layout.addWidget(card)

        # Log output card
        log_card = QFrame()
        log_card.setObjectName("Card")
        log_layout = QVBoxLayout(log_card)
        log_layout.setContentsMargins(20, 14, 20, 14)
        log_layout.setSpacing(8)

        log_title = QLabel("匯入結果紀錄")
        log_title.setObjectName("SectionTitle")
        log_layout.addWidget(log_title)

        self.log_output = QTextEdit()
        self.log_output.setReadOnly(True)
        self.log_output.setMinimumHeight(120)
        self.log_output.setPlaceholderText("匯入進度、偵測編碼、辨識章節數與防重複檢查結果將顯示於此。")
        log_layout.addWidget(self.log_output)

        layout.addWidget(log_card, stretch=1)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:
        paths: list[Path] = []
        for url in event.mimeData().urls():
            if url.isLocalFile():
                paths.append(Path(url.toLocalFile()))
        if paths:
            self._add_files(paths)

    def _on_select_files(self) -> None:
        start_dir = self.config_manager.config.last_import_dir or str(Path.home())
        file_filter = "電子書與小說檔案 (*.txt *.html *.htm *.xhtml *.epub);;所有檔案 (*.*)"
        selected, _ = QFileDialog.getOpenFileNames(self, "選擇要匯入的小說檔案", start_dir, file_filter)
        if not selected:
            return
        paths = [Path(p) for p in selected]
        self.config_manager.config.last_import_dir = str(paths[0].parent)
        try:
            self.config_manager.save()
        except OSError:
            pass
        self._add_files(paths)

    def _add_files(self, paths: list[Path]) -> None:
        supported = set(self.importer.registry.get_supported_extensions())
        skipped: list[str] = []
        for path in paths:
            if not path.is_file():
                continue
            if path.suffix.lower() not in supported:
                skipped.append(path.name)
                continue
            if path not in self._selected_files:
                self._selected_files.append(path)
                item = QListWidgetItem(f"{path.name}  ({path.parent})")
                item.setToolTip(str(path))
                self.file_list.addItem(item)

        self.import_btn.setEnabled(bool(self._selected_files))
        if skipped:
            QMessageBox.warning(
                self,
                "略過不支援的格式",
                f"以下檔案格式尚未支援，已略過：\n{', '.join(skipped)}\n\n目前支援：{', '.join(sorted(supported))}",
            )

    def _on_clear_files(self) -> None:
        self._selected_files.clear()
        self.file_list.clear()
        self.import_btn.setEnabled(False)
        self.progress_bar.setValue(0)
        self.progress_label.setText("已清空待匯入清單。")

    def _on_start_import(self) -> None:
        if not self._selected_files:
            QMessageBox.information(self, "提示", "請先選擇至少一個要匯入的檔案。")
            return
        if self._worker is not None and self._worker.isRunning():
            return

        self.select_btn.setEnabled(False)
        self.clear_btn.setEnabled(False)
        self.import_btn.setEnabled(False)
        self.progress_bar.setValue(0)
        self.log_output.clear()

        self._worker = BatchImportWorker(self.importer, list(self._selected_files))
        self._worker.progress.connect(self._on_progress)
        self._worker.file_done.connect(self._on_file_done)
        self._worker.finished_all.connect(self._on_all_finished)
        self._worker.start()

    def _on_progress(self, pct: int, message: str) -> None:
        self.progress_bar.setValue(pct)
        self.progress_label.setText(message)

    def _on_file_done(self, filename: str, result: ImportResult) -> None:
        prefix = "[成功]" if result.success else ("[重複]" if result.is_duplicate else "[失敗]")
        self.log_output.append(f"{prefix} {filename} — {result.message}")

    def _on_all_finished(self, results: list[ImportResult]) -> None:
        self.select_btn.setEnabled(True)
        self.clear_btn.setEnabled(True)
        self._worker = None

        ok_count = sum(1 for r in results if r.success)
        dup_count = sum(1 for r in results if r.is_duplicate)
        fail_count = len(results) - ok_count - dup_count

        if ok_count > 0:
            self.library_changed.emit()
            self._selected_files.clear()
            self.file_list.clear()

        self.import_btn.setEnabled(bool(self._selected_files))

        summary = f"匯入作業完成：成功 {ok_count} 本、重複略過 {dup_count} 本、失敗 {fail_count} 本。"
        self.progress_label.setText(summary)

        if fail_count > 0:
            QMessageBox.warning(self, "匯入完成（含錯誤）", summary + "\n請查看下方紀錄以了解詳細原因。")
        else:
            QMessageBox.information(self, "匯入完成", summary)
