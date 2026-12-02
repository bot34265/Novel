"""Main desktop window assembling left navigation sidebar and 7 workspace pages."""

from __future__ import annotations

from PySide6.QtCore import QSize
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QStackedWidget,
    QStatusBar,
    QStyle,
    QVBoxLayout,
    QWidget,
)

from core.exporter_service import ExporterService
from core.importer_service import ImporterService
from database.db_manager import DatabaseManager
from parsers.registry import ParserRegistry
from ui.pages.chapter_page import ChapterManagerPage
from ui.pages.download_page import DownloadPage
from ui.pages.export_page import ExportPage
from ui.pages.import_page import ImportPage
from ui.pages.library_page import LibraryPage
from ui.pages.settings_page import SettingsPage
from ui.pages.text_cleaner_page import TextCleanerPage
from utils.config import ConfigManager
from utils.logger import get_logger
from utils.paths import APP_NAME, APP_VERSION

logger = get_logger(__name__)


class MainWindow(QMainWindow):
    """NovelBox primary Windows desktop window."""

    PAGE_DOWNLOAD = 0
    PAGE_IMPORT = 1
    PAGE_CHAPTERS = 2
    PAGE_CLEANER = 3
    PAGE_EXPORT = 4
    PAGE_LIBRARY = 5
    PAGE_SETTINGS = 6

    def __init__(
        self,
        db_manager: DatabaseManager,
        config_manager: ConfigManager,
        registry: ParserRegistry | None = None,
    ) -> None:
        super().__init__()
        self.db = db_manager
        self.config_manager = config_manager
        self.registry = registry or ParserRegistry()
        self.importer = ImporterService(self.db, self.registry)
        self.exporter = ExporterService(self.db)

        self.setWindowTitle(f"{APP_NAME} — 個人小說收藏與下載管理器 v{APP_VERSION}")
        self.resize(1120, 740)
        self.setMinimumSize(920, 620)

        self._init_ui()
        self._connect_signals()
        self.nav_list.setCurrentRow(self.PAGE_IMPORT)
        logger.info("NovelBox 主視窗初始化完成。")

    def _init_ui(self) -> None:
        central = QWidget(self)
        self.setCentralWidget(central)

        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # Left navigation sidebar
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(220)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(0, 18, 0, 14)
        sidebar_layout.setSpacing(6)

        brand_box = QVBoxLayout()
        brand_box.setContentsMargins(18, 0, 18, 12)
        brand_box.setSpacing(2)
        app_title = QLabel(APP_NAME)
        app_title.setObjectName("AppTitle")
        app_subtitle = QLabel("個人小說收藏與整理工具")
        app_subtitle.setObjectName("AppSubtitle")
        brand_box.addWidget(app_title)
        brand_box.addWidget(app_subtitle)
        sidebar_layout.addLayout(brand_box)

        self.nav_list = QListWidget()
        self.nav_list.setObjectName("NavList")
        self.nav_list.setIconSize(QSize(18, 18))

        style = self.style()
        nav_items = [
            ("小說下載", QStyle.StandardPixmap.SP_DriveNetIcon),
            ("本機檔案匯入", QStyle.StandardPixmap.SP_DialogOpenButton),
            ("章節管理", QStyle.StandardPixmap.SP_FileDialogDetailedView),
            ("文字整理", QStyle.StandardPixmap.SP_FileDialogContentsView),
            ("電子書輸出", QStyle.StandardPixmap.SP_DialogSaveButton),
            ("我的書庫", QStyle.StandardPixmap.SP_DirHomeIcon),
            ("系統設定", QStyle.StandardPixmap.SP_ComputerIcon),
        ]
        for text, icon_enum in nav_items:
            item = QListWidgetItem(style.standardIcon(icon_enum), text)
            self.nav_list.addItem(item)

        sidebar_layout.addWidget(self.nav_list, stretch=1)

        version_label = QLabel(f"版本 v{APP_VERSION}（第一階段）")
        version_label.setStyleSheet("color: #94A3B8; font-size: 8.5pt; padding-left: 18px;")
        sidebar_layout.addWidget(version_label)

        root_layout.addWidget(sidebar)

        # Right workspace stack
        self.stack = QStackedWidget()
        self.download_page = DownloadPage(self.registry)
        self.import_page = ImportPage(self.importer, self.config_manager)
        self.chapter_page = ChapterManagerPage(self.db)
        self.cleaner_page = TextCleanerPage(self.db)
        self.export_page = ExportPage(self.db, self.exporter, self.config_manager)
        self.library_page = LibraryPage(self.db)
        self.settings_page = SettingsPage(self.config_manager, self.db)

        self.stack.addWidget(self.download_page)
        self.stack.addWidget(self.import_page)
        self.stack.addWidget(self.chapter_page)
        self.stack.addWidget(self.cleaner_page)
        self.stack.addWidget(self.export_page)
        self.stack.addWidget(self.library_page)
        self.stack.addWidget(self.settings_page)

        root_layout.addWidget(self.stack, stretch=1)

        # Status bar
        status_bar = QStatusBar(self)
        self.setStatusBar(status_bar)
        self._update_status_bar()

    def _connect_signals(self) -> None:
        self.nav_list.currentRowChanged.connect(self._on_page_changed)
        self.import_page.library_changed.connect(self.refresh_all_views)
        self.library_page.library_changed.connect(self.refresh_all_views)
        self.library_page.open_chapters_requested.connect(self._open_book_chapters)
        self.library_page.export_book_requested.connect(self._open_book_export)
        self.settings_page.settings_saved.connect(self.export_page.sync_output_dir)

    def _on_page_changed(self, index: int) -> None:
        if 0 <= index < self.stack.count():
            self.stack.setCurrentIndex(index)
            page_name = self.nav_list.item(index).text() if self.nav_list.item(index) else ""
            self._update_status_bar(page_name)

    def _open_book_chapters(self, book_id: int) -> None:
        self.chapter_page.select_book(book_id)
        self.nav_list.setCurrentRow(self.PAGE_CHAPTERS)

    def _open_book_export(self, book_id: int) -> None:
        self.export_page.select_book(book_id)
        self.nav_list.setCurrentRow(self.PAGE_EXPORT)

    def refresh_all_views(self) -> None:
        """Refresh book lists across all pages after library mutations."""
        self.library_page.refresh_library()
        self.chapter_page.refresh_books()
        self.cleaner_page.refresh_books()
        self.export_page.refresh_books()
        self._update_status_bar()

    def _update_status_bar(self, current_page: str = "") -> None:
        try:
            stats = self.db.get_library_stats()
            stats_text = f"書庫：{stats['book_count']} 本書 / {stats['chapter_count']:,} 章"
        except Exception:
            stats_text = "書庫狀態未就緒"
        prefix = f"目前頁面：{current_page} ｜ " if current_page else ""
        self.statusBar().showMessage(f"{prefix}{stats_text}")
