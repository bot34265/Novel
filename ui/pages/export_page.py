"""Page 5: 電子書輸出 (Phase 1: UTF-8 TXT export; Phase 2: EPUB export)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from core.exporter_service import ExporterService
from core.models import ExportResult
from database.db_manager import DatabaseManager
from ui.workers import ExportTxtWorker
from utils.config import ConfigManager


class ExportPage(QWidget):
    """Export books from SQLite to UTF-8 TXT (Phase 1) and EPUB (Phase 2)."""

    def __init__(
        self,
        db_manager: DatabaseManager,
        exporter: ExporterService,
        config_manager: ConfigManager,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.db = db_manager
        self.exporter = exporter
        self.config_manager = config_manager
        self._worker: ExportTxtWorker | None = None
        self._init_ui()
        self.refresh_books()
        self.sync_output_dir()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        title = QLabel("電子書輸出")
        title.setObjectName("PageTitle")
        subtitle = QLabel("將書庫中的小說輸出為 UTF-8 TXT（第一階段）或 EPUB（第二階段），方便於手機、平板與閱讀器離線閱讀。")
        subtitle.setObjectName("PageSubtitle")
        subtitle.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(subtitle)

        card = QFrame()
        card.setObjectName("Card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(20, 18, 20, 18)
        card_layout.setSpacing(14)

        # Book selection
        book_row = QHBoxLayout()
        book_row.addWidget(QLabel("選擇書籍："))
        self.book_combo = QComboBox()
        self.book_combo.setMinimumWidth(300)
        self.book_combo.currentIndexChanged.connect(self._update_book_summary)
        book_row.addWidget(self.book_combo, stretch=1)
        card_layout.addLayout(book_row)

        self.book_info_label = QLabel("")
        self.book_info_label.setStyleSheet("color: #475569; font-size: 9pt;")
        card_layout.addWidget(self.book_info_label)

        # Format selection
        fmt_title = QLabel("輸出格式")
        fmt_title.setObjectName("SectionTitle")
        card_layout.addWidget(fmt_title)

        fmt_row = QHBoxLayout()
        self.txt_radio = QRadioButton("UTF-8 TXT (.txt)")
        self.txt_radio.setChecked(True)
        self.epub_radio = QRadioButton("EPUB 電子書 (.epub) — 第二階段實作")
        self.epub_radio.setEnabled(False)
        fmt_row.addWidget(self.txt_radio)
        fmt_row.addWidget(self.epub_radio)
        fmt_row.addStretch(1)
        card_layout.addLayout(fmt_row)

        # Options
        self.include_meta_check = QCheckBox("在 TXT 開頭加入書名、作者與簡介標頭")
        self.include_meta_check.setChecked(self.config_manager.config.include_metadata_in_txt)
        card_layout.addWidget(self.include_meta_check)

        self.overwrite_check = QCheckBox("若目標資料夾已有同名輸出檔，直接覆蓋（取消勾選則自動編號）")
        self.overwrite_check.setChecked(self.config_manager.config.overwrite_export)
        card_layout.addWidget(self.overwrite_check)

        # Output folder
        dir_title = QLabel("輸出資料夾")
        dir_title.setObjectName("SectionTitle")
        card_layout.addWidget(dir_title)

        dir_row = QHBoxLayout()
        dir_row.setSpacing(8)
        self.output_dir_input = QLineEdit()
        self.output_dir_input.setReadOnly(True)
        self.browse_btn = QPushButton("瀏覽資料夾...")
        self.browse_btn.clicked.connect(self._on_browse_dir)
        dir_row.addWidget(self.output_dir_input, stretch=1)
        dir_row.addWidget(self.browse_btn)
        card_layout.addLayout(dir_row)

        # Progress & Export Action
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        card_layout.addWidget(self.progress_bar)

        self.status_label = QLabel("準備就緒。")
        self.status_label.setStyleSheet("color: #475569; font-size: 9pt;")
        card_layout.addWidget(self.status_label)

        action_row = QHBoxLayout()
        action_row.addStretch(1)
        self.export_btn = QPushButton("輸出 UTF-8 TXT")
        self.export_btn.setObjectName("PrimaryButton")
        self.export_btn.clicked.connect(self._on_export)
        action_row.addWidget(self.export_btn)
        card_layout.addLayout(action_row)

        layout.addWidget(card)
        layout.addStretch(1)

    def sync_output_dir(self) -> None:
        self.output_dir_input.setText(str(self.config_manager.get_output_dir()))

    def refresh_books(self, select_book_id: int | None = None) -> None:
        current_id = select_book_id if select_book_id is not None else self.book_combo.currentData()
        self.book_combo.blockSignals(True)
        self.book_combo.clear()

        books = self.db.list_books()
        if not books:
            self.book_combo.addItem("（書庫尚無書籍，請先匯入）", None)
            self.export_btn.setEnabled(False)
        else:
            for book in books:
                self.book_combo.addItem(
                    f"《{book.title}》 — {book.author}（{book.chapter_count} 章）",
                    book.id,
                )
            self.export_btn.setEnabled(True)

        if current_id is not None:
            idx = self.book_combo.findData(current_id)
            if idx >= 0:
                self.book_combo.setCurrentIndex(idx)

        self.book_combo.blockSignals(False)
        self._update_book_summary()

    def select_book(self, book_id: int) -> None:
        self.refresh_books(select_book_id=book_id)

    def _update_book_summary(self) -> None:
        book_id = self.book_combo.currentData()
        if book_id is None:
            self.book_info_label.setText("請先至「本機檔案匯入」匯入小說。")
            self.export_btn.setEnabled(False)
            return

        book = self.db.get_book(int(book_id), include_chapters=False)
        if book is None:
            self.book_info_label.setText("")
            self.export_btn.setEnabled(False)
            return

        self.book_info_label.setText(
            f"來源格式：{book.source_type.upper()} ｜ 共 {book.chapter_count} 章 ｜ 約 {book.total_words:,} 字"
        )
        self.export_btn.setEnabled(True)

    def _on_browse_dir(self) -> None:
        current = self.output_dir_input.text().strip() or str(self.config_manager.get_output_dir())
        chosen = QFileDialog.getExistingDirectory(self, "選擇電子書輸出資料夾", current)
        if chosen:
            self.output_dir_input.setText(chosen)

    def _on_export(self) -> None:
        book_id = self.book_combo.currentData()
        if book_id is None:
            QMessageBox.information(self, "提示", "請先選擇要輸出的書籍。")
            return
        if self._worker is not None and self._worker.isRunning():
            return

        out_dir = Path(self.output_dir_input.text().strip() or str(self.config_manager.get_output_dir()))

        self.export_btn.setEnabled(False)
        self.browse_btn.setEnabled(False)
        self.progress_bar.setValue(0)
        self.status_label.setText("開始輸出 UTF-8 TXT...")

        self._worker = ExportTxtWorker(
            exporter=self.exporter,
            book_id=int(book_id),
            output_dir=out_dir,
            include_metadata=self.include_meta_check.isChecked(),
            overwrite=self.overwrite_check.isChecked(),
        )
        self._worker.progress.connect(self._on_progress)
        self._worker.finished_export.connect(self._on_finished)
        self._worker.start()

    def _on_progress(self, pct: int, msg: str) -> None:
        self.progress_bar.setValue(pct)
        self.status_label.setText(msg)

    def _on_finished(self, result: ExportResult) -> None:
        self.export_btn.setEnabled(True)
        self.browse_btn.setEnabled(True)
        self._worker = None

        if result.success:
            self.status_label.setText(f"輸出成功：{result.output_path}")
            QMessageBox.information(
                self,
                "輸出完成",
                f"已成功輸出 UTF-8 TXT 檔案！\n\n檔案位置：\n{result.output_path}\n\n"
                f"共 {result.chapter_count} 章，約 {result.total_words:,} 字。",
            )
        else:
            self.status_label.setText(f"輸出失敗：{result.message}")
            QMessageBox.warning(self, "輸出失敗", result.message)
