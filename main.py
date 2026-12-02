"""NovelBox desktop application entry point."""

from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMessageBox

from database.db_manager import DatabaseManager
from parsers.registry import ParserRegistry
from ui.main_window import MainWindow
from ui.styles import APP_STYLESHEET
from utils.config import ConfigManager
from utils.logger import get_logger, setup_logging
from utils.paths import APP_NAME, APP_VERSION


def create_application(argv: list[str] | None = None) -> QApplication:
    """Create and configure a High-DPI QApplication instance."""
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication.instance()
    if app is None:
        app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setStyleSheet(APP_STYLESHEET)
    return app


def main(argv: list[str] | None = None) -> int:
    """Initialize logging, configuration, SQLite database, and start the PySide6 GUI."""
    setup_logging()
    logger = get_logger("main")
    logger.info("正在啟動 %s v%s...", APP_NAME, APP_VERSION)

    app = create_application(argv)

    try:
        config_manager = ConfigManager()
        db_manager = DatabaseManager()
        registry = ParserRegistry()
        window = MainWindow(db_manager=db_manager, config_manager=config_manager, registry=registry)
        window.show()
    except Exception as exc:
        logger.exception("啟動 NovelBox 時發生嚴重錯誤")
        QMessageBox.critical(None, f"{APP_NAME} 啟動失敗", f"初始化應用程式時發生錯誤：\n{exc}")
        return 1

    exit_code = app.exec()
    logger.info("%s 已正常結束（exit_code=%d）。", APP_NAME, exit_code)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
