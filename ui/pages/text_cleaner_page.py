"""Page 4: 文字整理 (Phase 1 UI framework for OpenCC conversion & noise cleanup)."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from database.db_manager import DatabaseManager


class TextCleanerPage(QWidget):
    """Phase 1 framework for Simplified-to-Traditional conversion and noise removal."""

    def __init__(self, db_manager: DatabaseManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.db = db_manager
        self._init_ui()
        self.refresh_books()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        title = QLabel("文字整理")
        title.setObjectName("PageTitle")
        subtitle = QLabel("提供簡體轉繁體中文（OpenCC）、清除多餘空行與指定雜訊字串之批次處理。")
        subtitle.setObjectName("PageSubtitle")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        banner = QFrame()
        banner.setObjectName("InfoBanner")
        banner_layout = QVBoxLayout(banner)
        banner_layout.setContentsMargins(16, 12, 16, 12)
        banner_label = QLabel(
            "第二階段即將啟用：本頁面目前為第一階段架構框架，已預先配置 `opencc-python-reimplemented` 套件相依性，"
            "將於第二階段串接簡繁轉換、空行整理與雜訊規則清理功能。"
        )
        banner_label.setWordWrap(True)
        banner_label.setStyleSheet("color: #1E40AF;")
        banner_layout.addWidget(banner_label)
        layout.addWidget(banner)

        card = QFrame()
        card.setObjectName("Card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(20, 18, 20, 18)
        card_layout.setSpacing(12)

        row = QHBoxLayout()
        row.addWidget(QLabel("目標書籍："))
        self.book_combo = QComboBox()
        self.book_combo.setMinimumWidth(280)
        row.addWidget(self.book_combo, stretch=1)
        card_layout.addLayout(row)

        self.s2tw_check = QCheckBox("簡體中文轉繁體中文（台灣常用詞彙 s2twp）")
        self.s2tw_check.setChecked(True)
        self.s2tw_check.setEnabled(False)
        card_layout.addWidget(self.s2tw_check)

        self.blank_lines_check = QCheckBox("清除多餘空行與段首異常空白")
        self.blank_lines_check.setChecked(True)
        self.blank_lines_check.setEnabled(False)
        card_layout.addWidget(self.blank_lines_check)

        card_layout.addWidget(QLabel("自訂移除雜訊關鍵字（每行一筆，第二階段啟用）："))
        self.noise_edit = QPlainTextEdit()
        self.noise_edit.setPlaceholderText("例如：\n求推薦票\n本章未完，請點擊下一頁繼續閱讀")
        self.noise_edit.setMaximumHeight(110)
        self.noise_edit.setEnabled(False)
        card_layout.addWidget(self.noise_edit)

        action_row = QHBoxLayout()
        action_row.addStretch(1)
        self.apply_btn = QPushButton("開始文字整理（第二階段啟用）")
        self.apply_btn.setObjectName("PrimaryButton")
        self.apply_btn.setEnabled(False)
        action_row.addWidget(self.apply_btn)
        card_layout.addLayout(action_row)

        layout.addWidget(card)
        layout.addStretch(1)

    def refresh_books(self) -> None:
        self.book_combo.clear()
        books = self.db.list_books()
        if not books:
            self.book_combo.addItem("（書庫尚無書籍）", None)
        else:
            for book in books:
                self.book_combo.addItem(f"《{book.title}》 — {book.author}", book.id)
