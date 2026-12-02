"""Page 6: 我的書庫 (SQLite library browser, search, and quick actions)."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.models import Book
from database.db_manager import DatabaseError, DatabaseManager


class LibraryPage(QWidget):
    """Displays all books stored in SQLite with search and management actions."""

    open_chapters_requested = Signal(int)
    export_book_requested = Signal(int)
    library_changed = Signal()

    def __init__(self, db_manager: DatabaseManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.db = db_manager
        self._books: list[Book] = []
        self._init_ui()
        self.refresh_library()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        title = QLabel("我的書庫")
        title.setObjectName("PageTitle")
        self.stats_label = QLabel("共 0 本書 ｜ 0 章 ｜ 0 字")
        self.stats_label.setObjectName("PageSubtitle")
        layout.addWidget(title)
        layout.addWidget(self.stats_label)

        # Toolbar
        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("搜尋書名或作者...")
        self.search_input.textChanged.connect(self.refresh_library)

        self.refresh_btn = QPushButton("重新整理")
        self.refresh_btn.clicked.connect(self.refresh_library)

        self.view_chapters_btn = QPushButton("檢視章節")
        self.view_chapters_btn.clicked.connect(self._on_view_chapters)

        self.export_btn = QPushButton("輸出 TXT")
        self.export_btn.setObjectName("PrimaryButton")
        self.export_btn.clicked.connect(self._on_export_book)

        self.delete_btn = QPushButton("從書庫移除")
        self.delete_btn.setObjectName("DangerButton")
        self.delete_btn.clicked.connect(self._on_delete_book)

        toolbar.addWidget(self.search_input, stretch=1)
        toolbar.addWidget(self.refresh_btn)
        toolbar.addWidget(self.view_chapters_btn)
        toolbar.addWidget(self.export_btn)
        toolbar.addWidget(self.delete_btn)
        layout.addLayout(toolbar)

        # Books table
        card = QFrame()
        card.setObjectName("Card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(10, 10, 10, 10)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["書名", "作者", "來源格式", "章節數", "總字數", "匯入時間"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.doubleClicked.connect(self._on_view_chapters)

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)

        card_layout.addWidget(self.table)
        layout.addWidget(card, stretch=1)

    def refresh_library(self) -> None:
        try:
            query = self.search_input.text().strip()
            self._books = self.db.list_books(search_query=query)
            stats = self.db.get_library_stats()
        except DatabaseError as exc:
            QMessageBox.critical(self, "資料庫錯誤", str(exc))
            return

        self.stats_label.setText(
            f"共 {stats['book_count']} 本書 ｜ {stats['chapter_count']:,} 章 ｜ 約 {stats['total_words']:,} 字"
        )

        self.table.setRowCount(len(self._books))
        for row_idx, book in enumerate(self._books):
            title_item = QTableWidgetItem(book.title)
            title_item.setData(Qt.ItemDataRole.UserRole, book.id)

            author_item = QTableWidgetItem(book.author)
            fmt_item = QTableWidgetItem(book.source_type.upper())
            fmt_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            ch_item = QTableWidgetItem(f"{book.chapter_count:,}")
            ch_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

            word_item = QTableWidgetItem(f"{book.total_words:,}")
            word_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

            time_item = QTableWidgetItem(book.created_at or "")
            time_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            self.table.setItem(row_idx, 0, title_item)
            self.table.setItem(row_idx, 1, author_item)
            self.table.setItem(row_idx, 2, fmt_item)
            self.table.setItem(row_idx, 3, ch_item)
            self.table.setItem(row_idx, 4, word_item)
            self.table.setItem(row_idx, 5, time_item)

    def _selected_book(self) -> Book | None:
        row = self.table.currentRow()
        if 0 <= row < len(self._books):
            return self._books[row]
        return None

    def _on_view_chapters(self) -> None:
        book = self._selected_book()
        if book is None or book.id is None:
            QMessageBox.information(self, "提示", "請先在書庫表格中點選一本書籍。")
            return
        self.open_chapters_requested.emit(book.id)

    def _on_export_book(self) -> None:
        book = self._selected_book()
        if book is None or book.id is None:
            QMessageBox.information(self, "提示", "請先在書庫表格中點選要輸出的書籍。")
            return
        self.export_book_requested.emit(book.id)

    def _on_delete_book(self) -> None:
        book = self._selected_book()
        if book is None or book.id is None:
            QMessageBox.information(self, "提示", "請先選擇要從書庫移除的書籍。")
            return

        reply = QMessageBox.question(
            self,
            "確認移除書籍",
            f"確定要從 NovelBox 書庫移除《{book.title}》嗎？\n\n"
            "（只會移除資料庫紀錄，不會刪除您電腦中的原始匯入檔案。）",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        try:
            self.db.delete_book(book.id)
        except DatabaseError as exc:
            QMessageBox.critical(self, "刪除失敗", str(exc))
            return

        self.refresh_library()
        self.library_changed.emit()
