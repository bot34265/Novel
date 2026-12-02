"""Headless PySide6 GUI tests verifying MainWindow startup and all 7 page transitions."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

# Ensure headless execution even if caller forgets QT_QPA_PLATFORM
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from database.db_manager import DatabaseManager
from main import create_application
from parsers.registry import ParserRegistry
from ui.main_window import MainWindow
from utils.config import ConfigManager


@pytest.fixture(scope="module")
def qt_app():
    app = create_application(["novelbox-test"])
    yield app


def test_main_window_startup_and_all_7_pages(qt_app, tmp_path: Path) -> None:
    db = DatabaseManager(db_path=tmp_path / "data" / "gui_test.db")
    cfg = ConfigManager(config_path=tmp_path / "data" / "config.json", base_dir=tmp_path)
    registry = ParserRegistry()

    window = MainWindow(db_manager=db, config_manager=cfg, registry=registry)
    window.show()
    qt_app.processEvents()

    expected_nav_labels = [
        "小說下載",
        "本機檔案匯入",
        "章節管理",
        "文字整理",
        "電子書輸出",
        "我的書庫",
        "系統設定",
    ]
    assert window.nav_list.count() == 7
    assert window.stack.count() == 7
    actual_labels = [window.nav_list.item(i).text() for i in range(window.nav_list.count())]
    assert actual_labels == expected_nav_labels

    # Switch through every page and ensure UI responds without error
    for idx in range(7):
        window.nav_list.setCurrentRow(idx)
        qt_app.processEvents()
        assert window.stack.currentIndex() == idx

    # Import a sample TXT via service and confirm Library / Chapter / Export pages sync cleanly
    sample_txt = tmp_path / "測試小說.txt"
    sample_txt.write_text(
        "書名：雲端測試奇緣\n作者：測試員\n\n第一章 啟動測試\n這是第一段測試內文。\n\n第二章 頁面切換\n這是第二段測試內文。\n",
        encoding="utf-8",
    )
    import_res = window.importer.import_file(sample_txt)
    assert import_res.success is True

    window.refresh_all_views()
    qt_app.processEvents()

    # Check LibraryPage table
    window.nav_list.setCurrentRow(MainWindow.PAGE_LIBRARY)
    qt_app.processEvents()
    assert window.library_page.table.rowCount() == 1
    assert window.library_page.table.item(0, 0).text() == "雲端測試奇緣"

    # Check ChapterManagerPage preview
    window.chapter_page.select_book(import_res.book_id)
    window.nav_list.setCurrentRow(MainWindow.PAGE_CHAPTERS)
    qt_app.processEvents()
    assert window.chapter_page.chapter_list.count() == 2
    assert "這是第一段測試內文" in window.chapter_page.chapter_preview.toPlainText()

    # Check ExportPage readiness
    window.export_page.select_book(import_res.book_id)
    window.nav_list.setCurrentRow(MainWindow.PAGE_EXPORT)
    qt_app.processEvents()
    assert window.export_page.export_btn.isEnabled() is True

    window.close()
    qt_app.processEvents()
