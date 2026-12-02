"""Page 3: 章節管理 (Phase 1 chapter viewer + Phase 2 editing framework)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.models import Chapter
from database.db_manager import DatabaseManager


class ChapterManagerPage(QWidget):
    """Displays book chapters in Phase 1; reserves sorting/editing controls for Phase 2."""

    def __init__(self, db_manager: DatabaseManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.db = db_manager
        self._chapters: list[Chapter] = []
        self._init_ui()
        self.refresh_books()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        title = QLabel("章節管理")
        title.setObjectName("PageTitle")
        subtitle = QLabel("檢視書庫中各小說的章節目錄與內文；章節排序、標題修改與內文編輯將於第二階段啟用。")
        subtitle.setObjectName("PageSubtitle")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        # Phase 2 banner
        banner = QFrame()
        banner.setObjectName("InfoBanner")
        banner_layout = QHBoxLayout(banner)
        banner_layout.setContentsMargins(14, 10, 14, 10)
        banner_label = QLabel("第一階段提供章節預覽；排序（上移／下移）、編輯與刪除章節功能將於第二階段實作。")
        banner_label.setStyleSheet("color: #1E40AF;")
        banner_layout.addWidget(banner_label)
        layout.addWidget(banner)

        # Book selector toolbar
        top_row = QHBoxLayout()
        top_row.setSpacing(10)
        top_row.addWidget(QLabel("選擇書籍："))
        self.book_combo = QComboBox()
        self.book_combo.setMinimumWidth(280)
        self.book_combo.currentIndexChanged.connect(self._on_book_selected)
        top_row.addWidget(self.book_combo, stretch=1)

        for label in ("上移（第二階段）", "下移（第二階段）", "儲存編輯（第二階段）"):
            btn = QPushButton(label)
            btn.setEnabled(False)
            top_row.addWidget(btn)

        layout.addLayout(top_row)

        # Splitter: chapter list on left, preview on right
        splitter = QSplitter(Qt.Orientation.Horizontal)

        self.chapter_list = QListWidget()
        self.chapter_list.setMinimumWidth(240)
        self.chapter_list.currentRowChanged.connect(self._on_chapter_selected)
        splitter.addWidget(self.chapter_list)

        preview_container = QFrame()
        preview_container.setObjectName("Card")
        preview_layout = QVBoxLayout(preview_container)
        preview_layout.setContentsMargins(14, 12, 14, 12)
        preview_layout.setSpacing(8)

        self.chapter_title_label = QLabel("請選擇左側章節以預覽內容")
        self.chapter_title_label.setObjectName("SectionTitle")
        preview_layout.addWidget(self.chapter_title_label)

        self.chapter_preview = QTextEdit()
        self.chapter_preview.setReadOnly(True)
        preview_layout.addWidget(self.chapter_preview)

        splitter.addWidget(preview_container)
        splitter.setSizes([280, 560])

        layout.addWidget(splitter, stretch=1)

    def refresh_books(self, select_book_id: int | None = None) -> None:
        current_id = select_book_id if select_book_id is not None else self.book_combo.currentData()
        self.book_combo.blockSignals(True)
        self.book_combo.clear()

        books = self.db.list_books()
        if not books:
            self.book_combo.addItem("（書庫尚無書籍，請先匯入檔案）", None)
        else:
            for book in books:
                self.book_combo.addItem(
                    f"《{book.title}》 — {book.author}（{book.chapter_count} 章）",
                    book.id,
                )

        if current_id is not None:
            idx = self.book_combo.findData(current_id)
            if idx >= 0:
                self.book_combo.setCurrentIndex(idx)

        self.book_combo.blockSignals(False)
        self._on_book_selected(self.book_combo.currentIndex())

    def select_book(self, book_id: int) -> None:
        self.refresh_books(select_book_id=book_id)

    def _on_book_selected(self, _index: int) -> None:
        book_id = self.book_combo.currentData()
        self.chapter_list.clear()
        self.chapter_preview.clear()
        self._chapters = []

        if book_id is None:
            self.chapter_title_label.setText("目前書庫中沒有可預覽的書籍")
            return

        self._chapters = self.db.get_chapters(int(book_id))
        for ch in self._chapters:
            item = QListWidgetItem(f"{ch.chapter_index}. {ch.title}（{ch.word_count:,} 字）")
            self.chapter_list.addItem(item)

        if self._chapters:
            self.chapter_list.setCurrentRow(0)
        else:
            self.chapter_title_label.setText("此書籍尚無章節")

    def _on_chapter_selected(self, row: int) -> None:
        if 0 <= row < len(self._chapters):
            ch = self._chapters[row]
            self.chapter_title_label.setText(f"{ch.title}（{ch.word_count:,} 字）")
            self.chapter_preview.setPlainText(ch.content)
        else:
            self.chapter_title_label.setText("請選擇左側章節以預覽內容")
            self.chapter_preview.clear()
