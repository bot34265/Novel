"""Local EPUB novel importer using EbookLib and BeautifulSoup4."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

import ebooklib
from bs4 import BeautifulSoup
from ebooklib import epub

from core.chapter_detector import extract_metadata_from_filename
from core.models import Book, Chapter
from parsers.base_parser import BaseParser, ParserError, ProgressCallback
from utils.logger import get_logger

logger = get_logger(__name__)

_SKIP_TITLE_KEYWORDS = {"cover", "封面", "目録", "目錄", "目录", "table of contents", "copyright", "版權頁", "版权页"}


def _flatten_toc(toc_items: Any, mapping: dict[str, str]) -> None:
    """Recursively map EPUB document hrefs (without fragment) to TOC titles."""
    if not toc_items:
        return
    for entry in toc_items:
        if isinstance(entry, epub.Link):
            href = (entry.href or "").split("#", 1)[0].lstrip("./")
            if href and entry.title:
                mapping.setdefault(href, entry.title.strip())
        elif isinstance(entry, epub.Section):
            href = (getattr(entry, "href", "") or "").split("#", 1)[0].lstrip("./")
            if href and entry.title:
                mapping.setdefault(href, entry.title.strip())
        elif isinstance(entry, (list, tuple)):
            if len(entry) >= 1 and isinstance(entry[0], (epub.Section, epub.Link)):
                _flatten_toc([entry[0]], mapping)
            if len(entry) >= 2 and isinstance(entry[1], (list, tuple)):
                _flatten_toc(entry[1], mapping)


def _get_dc_first(epub_book: epub.EpubBook, field_name: str, default: str = "") -> str:
    """Safely extract the first Dublin Core metadata string."""
    try:
        values = epub_book.get_metadata("DC", field_name)
        if values and values[0] and values[0][0]:
            return str(values[0][0]).strip()
    except Exception:
        pass
    return default


class EpubImporter(BaseParser):
    """Import local .epub ebook files using EbookLib."""

    name = "EpubImporter"
    description = "本機 EPUB 電子書匯入器"
    supported_extensions = (".epub",)

    def parse(
        self,
        source: Path | str,
        progress_callback: Optional[ProgressCallback] = None,
    ) -> Book:
        path = Path(source)
        if not path.exists() or not path.is_file():
            raise ParserError(f"找不到 EPUB 檔案：{path}")

        if progress_callback:
            progress_callback(15, f"正在讀取 EPUB 檔案：{path.name}...")

        try:
            epub_book = epub.read_epub(str(path), options={"ignore_ncx": False})
        except Exception as exc:
            logger.error("讀取 EPUB 失敗 (%s): %s", path.name, exc)
            raise ParserError(f"無法解析 EPUB 檔案「{path.name}」，請確認檔案未損毀且未受 DRM 加密：{exc}") from exc

        default_title, default_author = extract_metadata_from_filename(path)
        title = _get_dc_first(epub_book, "title", default_title) or default_title
        author = _get_dc_first(epub_book, "creator", default_author) or default_author
        description = _get_dc_first(epub_book, "description", "")
        language = _get_dc_first(epub_book, "language", "zh") or "zh"

        toc_map: dict[str, str] = {}
        _flatten_toc(getattr(epub_book, "toc", []), toc_map)

        # Collect document items in spine reading order
        ordered_items: list[epub.EpubItem] = []
        seen_ids: set[str] = set()
        for spine_entry in getattr(epub_book, "spine", []):
            item_id = spine_entry[0] if isinstance(spine_entry, tuple) else spine_entry
            if item_id in seen_ids:
                continue
            item = epub_book.get_item_with_id(item_id)
            if item is not None and item.get_type() == ebooklib.ITEM_DOCUMENT:
                ordered_items.append(item)
                seen_ids.add(item_id)

        # Fallback: include any ITEM_DOCUMENT not listed in spine
        if not ordered_items:
            for item in epub_book.get_items_of_type(ebooklib.ITEM_DOCUMENT):
                ordered_items.append(item)

        if not ordered_items:
            raise ParserError(f"EPUB 檔案「{path.name}」中找不到任何文字章節內容。")

        chapters: list[Chapter] = []
        total_items = len(ordered_items)

        for idx, item in enumerate(ordered_items, start=1):
            if progress_callback:
                pct = 20 + int((idx / max(total_items, 1)) * 65)
                progress_callback(pct, f"正在解析章節 ({idx}/{total_items})...")

            raw_content = item.get_content()
            head_snippet = raw_content[:200].lstrip() if isinstance(raw_content, (bytes, bytearray)) else raw_content[:200].lstrip().encode("utf-8", errors="ignore")
            is_xml_doc = head_snippet.startswith(b"<?xml") or b"xmlns" in head_snippet
            try:
                soup = BeautifulSoup(raw_content, "xml" if is_xml_doc else "lxml")
            except Exception:
                soup = BeautifulSoup(raw_content, "html.parser")

            # Skip EPUB3 navigation documents (<nav epub:type="toc">)
            if (soup.find("nav", attrs={"epub:type": "toc"}) or soup.find("nav", attrs={"type": "toc"})) and not soup.find("p"):
                continue

            for noise in soup.find_all(["script", "style", "noscript"]):
                noise.decompose()

            item_href = (item.get_name() or "").lstrip("./")
            item_basename = Path(item_href).name
            toc_title = toc_map.get(item_href) or toc_map.get(item_basename)

            heading = soup.find(["h1", "h2", "h3"])
            heading_text = heading.get_text(" ", strip=True) if heading else ""
            ch_title = toc_title or heading_text or f"第 {len(chapters) + 1} 章"

            # Remove heading from body copy so title isn't duplicated as the first line
            if heading and heading_text == ch_title:
                heading.decompose()

            body = soup.body if soup.body is not None else soup
            paragraphs = [
                p.get_text("\n", strip=True)
                for p in body.find_all(["p", "div", "blockquote"])
                if not p.find(["p", "div"]) and p.get_text(strip=True)
            ]
            if paragraphs:
                content = "\n\n".join(paragraphs).strip()
            else:
                lines = [ln.strip() for ln in body.get_text("\n").splitlines() if ln.strip()]
                content = "\n\n".join(lines).strip()

            if not content:
                continue

            # Skip pure cover/nav stubs with almost no text
            if ch_title.lower() in _SKIP_TITLE_KEYWORDS and len(content) < 40:
                continue

            chapters.append(
                Chapter(
                    chapter_index=len(chapters) + 1,
                    title=ch_title,
                    content=content,
                )
            )

        if not chapters:
            raise ParserError(f"無法從 EPUB「{path.name}」提取出有效章節文字。")

        book = Book(
            title=title,
            author=author,
            description=description,
            source_type="epub",
            source_path=str(path.resolve()),
            language=language,
            detected_encoding="utf-8",
            chapters=chapters,
        )
        book.recalculate_stats()

        if progress_callback:
            progress_callback(90, f"EPUB 解析完成：共 {book.chapter_count} 章。")

        logger.info(
            "EPUB 匯入解析完成：%s -> 《%s》（%d 章，%d 字）",
            path.name,
            book.title,
            book.chapter_count,
            book.total_words,
        )
        return book
