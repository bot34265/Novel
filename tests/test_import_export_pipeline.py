"""End-to-end automated tests for TXT/HTML/EPUB import, SQLite storage, and UTF-8 TXT export."""

from __future__ import annotations

from pathlib import Path

import pytest
from ebooklib import epub

from core.browser_engine import PlaywrightBrowserPlaceholder
from core.exporter_service import ExporterService
from core.importer_service import ImporterService
from database.db_manager import DatabaseManager
from parsers.registry import ParserRegistry
from utils.logger import setup_logging


def _create_sample_epub(target_path: Path) -> Path:
    """Create a valid sample EPUB file using EbookLib for import verification."""
    book = epub.EpubBook()
    book.set_identifier("novelbox-test-epub-001")
    book.set_title("星海漂流記")
    book.set_language("zh-TW")
    book.add_author("林星河")
    book.add_metadata("DC", "description", "一段跨越星際的奇幻旅程。")

    c1 = epub.EpubHtml(title="第一章 啟航之夜", file_name="chap_01.xhtml", lang="zh-TW")
    c1.content = (
        "<html><body><h1>第一章 啟航之夜</h1>"
        "<p>星艦緩緩離開軌道港口，窗外是無盡的銀色星海。</p>"
        "<p>船長看著航線圖，露出了堅定的微笑。</p></body></html>"
    )

    c2 = epub.EpubHtml(title="第二章 迷霧星雲", file_name="chap_02.xhtml", lang="zh-TW")
    c2.content = (
        "<html><body><h1>第二章 迷霧星雲</h1>"
        "<p>雷達螢幕忽然閃爍起微弱的訊號，前方出現一片紫色的星雲。</p>"
        "<p>全員立刻進入警戒狀態，準備穿越未知空域。</p></body></html>"
    )

    book.add_item(c1)
    book.add_item(c2)
    book.toc = (epub.Link("chap_01.xhtml", "第一章 啟航之夜", "c1"), epub.Link("chap_02.xhtml", "第二章 迷霧星雲", "c2"))
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    book.spine = ["nav", c1, c2]

    epub.write_epub(str(target_path), book)
    return target_path


@pytest.fixture
def env(tmp_path: Path):
    """Provide isolated SQLite DB, ImporterService, ExporterService, and output dir."""
    setup_logging(log_dir=tmp_path / "logs")
    db = DatabaseManager(db_path=tmp_path / "data" / "test_novelbox.db")
    registry = ParserRegistry()
    importer = ImporterService(db_manager=db, registry=registry)
    exporter = ExporterService(db_manager=db)
    out_dir = tmp_path / "custom_output"
    return {
        "tmp_path": tmp_path,
        "db": db,
        "registry": registry,
        "importer": importer,
        "exporter": exporter,
        "out_dir": out_dir,
    }


def test_import_utf8_txt_and_export_txt(env) -> None:
    src = env["tmp_path"] / "劍影江湖.txt"
    original_content = (
        "書名：劍影江湖\n"
        "作者：沈長風\n"
        "簡介：少年持劍走天涯的故事。\n\n"
        "第一章 初入長安\n"
        "秋風捲起落葉，少年背負長劍走入長安城門。\n"
        "城中酒旗招展，熱鬧非凡。\n\n"
        "第二章 客棧奇遇\n"
        "夜色漸深，客棧二樓傳來清脆的古琴聲。\n"
        "一名白衣老者舉杯邀飲。\n"
    )
    src.write_text(original_content, encoding="utf-8")
    original_bytes = src.read_bytes()

    result = env["importer"].import_file(src)
    assert result.success is True
    assert result.book_id is not None
    assert result.detected_encoding == "utf-8"

    # Original file must never be modified
    assert src.read_bytes() == original_bytes

    stored = env["db"].get_book(result.book_id, include_chapters=True)
    assert stored is not None
    assert stored.title == "劍影江湖"
    assert stored.author == "沈長風"
    assert stored.chapter_count == 2
    assert [c.title for c in stored.chapters] == ["第一章 初入長安", "第二章 客棧奇遇"]

    # Duplicate import must be rejected gracefully
    dup_result = env["importer"].import_file(src)
    assert dup_result.success is False
    assert dup_result.is_duplicate is True

    # Export to custom directory as UTF-8 TXT
    export_res = env["exporter"].export_txt(result.book_id, env["out_dir"], include_metadata=True, overwrite=False)
    assert export_res.success is True
    assert export_res.output_path is not None and export_res.output_path.exists()
    assert export_res.output_path.parent == env["out_dir"].resolve()

    exported_text = export_res.output_path.read_text(encoding="utf-8")
    assert "書名：劍影江湖" in exported_text
    assert "作者：沈長風" in exported_text
    assert "第一章 初入長安" in exported_text
    assert "一名白衣老者舉杯邀飲。" in exported_text

    # Second export without overwrite creates a unique numbered file instead of clobbering
    export_res_2 = env["exporter"].export_txt(result.book_id, env["out_dir"], overwrite=False)
    assert export_res_2.success is True
    assert export_res_2.output_path != export_res.output_path
    assert "(1)" in export_res_2.output_path.name


def test_import_gbk_and_big5_txt_encoding_detection(env) -> None:
    # GBK (Simplified Chinese)
    gbk_path = env["tmp_path"] / "风云录.txt"
    gbk_text = (
        "书名：风云录\n"
        "作者：陆青\n\n"
        "第1章 山雨欲来\n"
        "这一夜乌云密布，山谷之中风声呼啸，众人都在等待黎明到来。\n\n"
        "第2章 破晓时分\n"
        "东方泛起微光，剑光划破长空，新的旅程就此展开。\n"
    )
    gbk_path.write_bytes(gbk_text.encode("gbk"))

    gbk_res = env["importer"].import_file(gbk_path)
    assert gbk_res.success is True
    assert gbk_res.detected_encoding in ("gbk", "gb18030")
    gbk_book = env["db"].get_book(gbk_res.book_id)
    assert gbk_book.title == "风云录"
    assert gbk_book.chapter_count == 2
    assert "山谷之中风声呼啸" in gbk_book.chapters[0].content

    # Big5 (Traditional Chinese)
    big5_path = env["tmp_path"] / "蓬萊仙蹤.txt"
    big5_text = (
        "書名：蓬萊仙蹤\n"
        "作者：蘇明月\n\n"
        "第一回 雲海問道\n"
        "清晨的雲霧繚繞山巔，少年沿著石階緩步而上，心中滿懷期待。\n\n"
        "第二回 古殿傳承\n"
        "推開沉重的青銅古門，大殿深處靜靜懸浮著一卷玉簡。\n"
    )
    big5_path.write_bytes(big5_text.encode("big5"))

    big5_res = env["importer"].import_file(big5_path)
    assert big5_res.success is True
    assert big5_res.detected_encoding == "big5"
    big5_book = env["db"].get_book(big5_res.book_id)
    assert big5_book.title == "蓬萊仙蹤"
    assert big5_book.chapter_count == 2
    assert "清晨的雲霧繚繞山巔" in big5_book.chapters[0].content


def test_import_local_html_and_export_txt(env) -> None:
    html_path = env["tmp_path"] / "海濱咖啡館物語.html"
    html_content = """<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="utf-8" />
  <meta name="author" content="陳小雨" />
  <meta name="description" content="關於海風與咖啡香的溫馨短篇。" />
  <title>海濱咖啡館物語</title>
  <style>body { font-family: sans-serif; }</style>
</head>
<body>
  <nav>首頁 | 分類 | 廣告連結</nav>
  <script>console.log("noise script should be removed");</script>
  <main>
    <section class="chapter">
      <h2>第一章 潮汐與手沖</h2>
      <p>清晨六點，海浪輕拍著防波堤，咖啡館裡飄出第一縷烘焙香氣。</p>
      <p>第一位客人推開木門，風鈴發出清脆聲響。</p>
    </section>
    <section class="chapter">
      <h2>第二章 午後雷陣雨</h2>
      <p>夏日的雲層迅速聚集，豆大的雨點敲打在玻璃窗上。</p>
    </section>
  </main>
  <footer>Copyright Example</footer>
</body>
</html>"""
    html_path.write_text(html_content, encoding="utf-8")

    res = env["importer"].import_file(html_path)
    assert res.success is True
    book = env["db"].get_book(res.book_id)
    assert book is not None
    assert book.title == "海濱咖啡館物語"
    assert book.author == "陳小雨"
    assert book.source_type == "html"
    assert book.chapter_count == 2
    assert "noise script" not in book.chapters[0].content
    assert "廣告連結" not in book.chapters[0].content
    assert "咖啡館裡飄出第一縷烘焙香氣" in book.chapters[0].content

    export_res = env["exporter"].export_txt(book.id, env["out_dir"])
    assert export_res.success is True
    exported = export_res.output_path.read_text(encoding="utf-8")
    assert "第一章 潮汐與手沖" in exported
    assert "第二章 午後雷陣雨" in exported


def test_import_local_epub_and_export_txt(env) -> None:
    epub_path = _create_sample_epub(env["tmp_path"] / "星海漂流記.epub")

    res = env["importer"].import_file(epub_path)
    assert res.success is True
    book = env["db"].get_book(res.book_id)
    assert book is not None
    assert book.title == "星海漂流記"
    assert book.author == "林星河"
    assert book.source_type == "epub"
    assert book.chapter_count == 2
    assert book.chapters[0].title == "第一章 啟航之夜"
    assert "無盡的銀色星海" in book.chapters[0].content
    assert book.chapters[1].title == "第二章 迷霧星雲"

    export_res = env["exporter"].export_txt(book.id, env["out_dir"])
    assert export_res.success is True
    exported = export_res.output_path.read_text(encoding="utf-8")
    assert "星海漂流記" in exported
    assert "第二章 迷霧星雲" in exported

    # Verify library stats & search & deletion
    stats = env["db"].get_library_stats()
    assert stats["book_count"] == 1
    assert stats["chapter_count"] == 2
    assert len(env["db"].list_books("星海")) == 1
    assert env["db"].delete_book(book.id) is True
    assert env["db"].get_book(book.id) is None
    assert epub_path.exists()  # Deleting DB record never removes original file


def test_parser_site_status_validation_and_playwright_placeholder(env) -> None:
    invalid_status = env["registry"].check_url_support("not-a-valid-url")
    assert invalid_status.supported is False
    assert invalid_status.reachable is False
    assert "網址格式無效" in invalid_status.message

    browser = PlaywrightBrowserPlaceholder()
    assert browser.is_available() is False
    with pytest.raises(NotImplementedError):
        browser.fetch_public_html("https://example.com")

    # Verify logs were written under logs/
    log_file = env["tmp_path"] / "logs" / "novelbox.log"
    assert log_file.exists()
    assert log_file.stat().st_size > 0


def test_error_handling_and_windows_safe_filenames(env) -> None:
    # Missing file
    missing_res = env["importer"].import_file(env["tmp_path"] / "does_not_exist.txt")
    assert missing_res.success is False

    # Unsupported extension
    bad_ext = env["tmp_path"] / "archive.zip"
    bad_ext.write_bytes(b"PK\x03\x04")
    ext_res = env["importer"].import_file(bad_ext)
    assert ext_res.success is False
    assert "不支援" in ext_res.message

    # Corrupt EPUB file must fail gracefully without crashing
    bad_epub = env["tmp_path"] / "broken.epub"
    bad_epub.write_bytes(b"not a valid epub zip archive")
    epub_res = env["importer"].import_file(bad_epub)
    assert epub_res.success is False
    assert "EPUB" in epub_res.message

    # Heading-based HTML with Windows illegal filename characters in title
    html_path = env["tmp_path"] / "special_title.html"
    html_path.write_text(
        """<html><head><title>異世界:傳說/篇*?</title></head><body>
        <h1>異世界:傳說/篇*?</h1>
        <h2>序章 起始</h2><p>故事從一個雨夜開始。</p>
        <h2>第一章 相遇</h2><p>兩人在古橋上擦肩而過。</p>
        </body></html>""",
        encoding="utf-8",
    )
    html_res = env["importer"].import_file(html_path)
    assert html_res.success is True

    exp_res = env["exporter"].export_txt(html_res.book_id, env["out_dir"])
    assert exp_res.success is True
    assert exp_res.output_path is not None and exp_res.output_path.exists()
    # Ensure Windows illegal filename characters were sanitized
    for illegal in '<>:"/\\|?*':
        assert illegal not in exp_res.output_path.name

