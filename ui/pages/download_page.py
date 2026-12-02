"""Page 1: 小說下載 (Phase 1 framework, compliance notice, and public site status check)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.models import SiteStatus
from parsers.registry import ParserRegistry
from ui.workers import SiteStatusWorker


class DownloadPage(QWidget):
    """Novel download workspace (Phase 1 framework + legal compliance & site status check)."""

    def __init__(self, registry: ParserRegistry, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.registry = registry
        self._worker: SiteStatusWorker | None = None
        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        # Header
        title = QLabel("小說下載")
        title.setObjectName("PageTitle")
        subtitle = QLabel("檢查公開小說網站支援狀態；各網站專屬公開解析器將於後續階段逐步擴充。")
        subtitle.setObjectName("PageSubtitle")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        # Legal & Compliance Banner
        notice_frame = QFrame()
        notice_frame.setObjectName("NoticeBanner")
        notice_layout = QVBoxLayout(notice_frame)
        notice_layout.setContentsMargins(16, 12, 16, 12)
        notice_layout.setSpacing(6)

        notice_title = QLabel("法規與合規使用聲明")
        notice_title.setStyleSheet("font-weight: 700; color: #92400E;")
        notice_body = QLabel(
            "NovelBox 僅支援合法公開、作者授權、公版作品，或使用者依法有權存取及個人離線保存之內容。\n"
            "本軟體嚴格禁止且不實作任何破解 DRM、繞過付費牆、破解登入驗證、規避網站存取限制或反爬蟲機制之功能。"
        )
        notice_body.setWordWrap(True)
        notice_body.setStyleSheet("color: #78350F;")
        notice_layout.addWidget(notice_title)
        notice_layout.addWidget(notice_body)
        layout.addWidget(notice_frame)

        # URL Support Check Card
        card = QFrame()
        card.setObjectName("Card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(20, 18, 20, 18)
        card_layout.setSpacing(12)

        section_title = QLabel("網站支援狀態檢查")
        section_title.setObjectName("SectionTitle")
        card_layout.addWidget(section_title)

        url_row = QHBoxLayout()
        url_row.setSpacing(10)
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("請輸入公開小說網址（例如 https://example.com/novel/123）")
        self.check_btn = QPushButton("檢查網站支援狀態")
        self.check_btn.setObjectName("PrimaryButton")
        self.check_btn.clicked.connect(self._on_check_site)

        self.download_btn = QPushButton("開始下載（後續階段）")
        self.download_btn.setEnabled(False)
        self.download_btn.setToolTip("第一階段尚未啟用網站專屬下載器，請先使用「本機檔案匯入」。")

        url_row.addWidget(self.url_input, stretch=1)
        url_row.addWidget(self.check_btn)
        url_row.addWidget(self.download_btn)
        card_layout.addLayout(url_row)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        card_layout.addWidget(self.progress_bar)

        self.status_output = QTextEdit()
        self.status_output.setReadOnly(True)
        self.status_output.setMinimumHeight(130)
        self.status_output.setPlaceholderText(
            "檢查結果將顯示於此。\n"
            "目前第一階段已內建 BaseParser、HTML 通用解析器、TXT 與 EPUB 本機匯入器，"
            "並預留 Playwright 公開動態網頁介面（暫未安裝瀏覽器核心）。"
        )
        card_layout.addWidget(self.status_output)
        layout.addWidget(card)

        # Registered parsers overview card
        info_card = QFrame()
        info_card.setObjectName("InfoBanner")
        info_layout = QVBoxLayout(info_card)
        info_layout.setContentsMargins(16, 12, 16, 12)
        info_layout.setSpacing(6)

        info_title = QLabel("目前已註冊之解析器模組（第一階段）")
        info_title.setStyleSheet("font-weight: 700; color: #1E40AF;")
        parser_lines = [
            f"• {p.name}：{p.description or '無說明'}" for p in self.registry.parsers
        ]
        parser_lines.append("• Playwright 公開網頁引擎：已於 core/browser_engine.py 預留介面（尚未安裝瀏覽器核心）")
        info_body = QLabel("\n".join(parser_lines))
        info_body.setWordWrap(True)
        info_body.setStyleSheet("color: #1E3A8A;")
        info_layout.addWidget(info_title)
        info_layout.addWidget(info_body)
        layout.addWidget(info_card)

        layout.addStretch(1)

    def _on_check_site(self) -> None:
        url = self.url_input.text().strip()
        if not url:
            QMessageBox.information(self, "提示", "請先輸入要檢查的公開網址。")
            return

        if self._worker is not None and self._worker.isRunning():
            return

        self.check_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0)  # Indeterminate progress
        self.status_output.setPlainText(f"正在檢查公開存取與解析器支援狀態：{url} ...")

        self._worker = SiteStatusWorker(self.registry, url)
        self._worker.finished_check.connect(self._on_check_finished)
        self._worker.start()

    def _on_check_finished(self, status: SiteStatus) -> None:
        self.check_btn.setEnabled(True)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100)

        support_text = "支援" if status.supported else "尚未內建專屬解析器"
        reach_text = "可公開存取" if status.reachable else "無法存取 / 受限"
        code_text = str(status.status_code) if status.status_code is not None else "無"

        lines = [
            f"目標網址：{status.url}",
            f"連線狀態：{reach_text}（HTTP 狀態碼：{code_text}）",
            f"解析器狀態：{support_text}",
            f"說明：{status.message}",
        ]
        self.status_output.setPlainText("\n".join(lines))
        self.progress_bar.setVisible(False)
        self._worker = None
