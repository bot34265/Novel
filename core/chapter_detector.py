"""Automatic novel title, author, and chapter heading detection."""

from __future__ import annotations

import re
from pathlib import Path

from core.models import Chapter

# Patterns matching common Chinese and English novel chapter headings on their own line
_CHAPTER_HEADING_PATTERNS: tuple[re.Pattern[str], ...] = (
    # 第1章 / 第一百二十三章 標題 / 第十二回 ...
    re.compile(
        r"^\s*第\s*[零〇一二三四五六七八九十百千萬万两兩0-9]+\s*"
        r"[章回節节卷集部話话篇幕折]\s*(?:[：:．.\-—\s].{0,60})?$"
    ),
    # 卷一 標題 / 正文 卷二
    re.compile(
        r"^\s*(?:正文\s+)?卷\s*[零〇一二三四五六七八九十百0-9]+\s*(?:[：:．.\-—\s].{0,50})?$"
    ),
    # 楔子 / 序章 / 序言 / 引子 / 前言 / 尾聲 / 後記 / 番外
    re.compile(
        r"^\s*(?:楔子|序章|序言|序幕|前言|引子|尾聲|尾声|終章|终章|後記|后记|完本感言|番外(?:\s*[零一二三四五六七八九十0-9]+)?)"
        r"(?:\s*[：:．.\-—\s].{0,50})?$"
    ),
    # Chapter 1 / Chapter 12: Title / Prologue / Epilogue
    re.compile(
        r"^\s*(?:Chapter|CHAPTER|Ch\.)\s+[0-9IVXLCDM]+(?:\s*[:.\-—\s].{0,60})?$"
    ),
    re.compile(r"^\s*(?:Prologue|Epilogue|PROLOGUE|EPILOGUE)(?:\s*[:.\-—\s].{0,50})?$"),
)

_BOOK_TITLE_LINE_RE = re.compile(r"^\s*(?:書名|书名|作品|標題|标题)\s*[：:]\s*(.+?)\s*$")
_AUTHOR_LINE_RE = re.compile(r"^\s*(?:作者|著者|原著)\s*[：:]\s*(.+?)\s*$")
_DESC_LINE_RE = re.compile(r"^\s*(?:簡介|简介|內容簡介|内容简介|文案)\s*[：:]\s*(.+?)\s*$")
_FILENAME_AUTHOR_RE = re.compile(r"^(?P<title>.+?)\s*(?:作者[：:]?\s*|[-—_]\s*by\s+)(?P<author>.+)$", re.IGNORECASE)
_BRACKET_TITLE_RE = re.compile(r"^《(.+?)》(?:\s*(?:作者[：:]?\s*|[-—_]\s*)?(.*))?$")


def is_chapter_heading(line: str) -> bool:
    """Return True if a line looks like a standalone chapter heading."""
    stripped = line.strip()
    if not stripped or len(stripped) > 70:
        return False
    # Exclude normal dialogue or narrative sentences ending with full-width punctuation
    if stripped.endswith(("。", "？", "！", "」", "”", "；", "，")):
        return False
    return any(pattern.match(stripped) for pattern in _CHAPTER_HEADING_PATTERNS)


def extract_metadata_from_filename(file_path: Path | str) -> tuple[str, str]:
    """Infer (title, author) from a local filename stem."""
    stem = Path(file_path).stem.strip()
    if not stem:
        return "未命名小說", "未知作者"

    bracket_match = _BRACKET_TITLE_RE.match(stem)
    if bracket_match:
        title = bracket_match.group(1).strip()
        author = (bracket_match.group(2) or "").strip(" -_：:") or "未知作者"
        return title, author

    author_match = _FILENAME_AUTHOR_RE.match(stem)
    if author_match:
        title = author_match.group("title").strip("《》 -_")
        author = author_match.group("author").strip(" -_")
        return title or stem, author or "未知作者"

    return stem.strip("《》 "), "未知作者"


def extract_header_metadata(lines: list[str], default_title: str, default_author: str = "未知作者") -> tuple[str, str, str, int]:
    """Scan the leading lines of a text file for explicit title/author/description markers.

    Returns (title, author, description, consumed_line_index).
    """
    title = default_title
    author = default_author
    description = ""
    consumed_until = 0

    scan_limit = min(len(lines), 25)
    for idx in range(scan_limit):
        stripped = lines[idx].strip()
        if not stripped:
            continue
        if is_chapter_heading(stripped):
            break

        m_title = _BOOK_TITLE_LINE_RE.match(stripped)
        if m_title:
            candidate = m_title.group(1).strip("《》 ")
            if candidate:
                title = candidate
            consumed_until = idx + 1
            continue

        m_author = _AUTHOR_LINE_RE.match(stripped)
        if m_author:
            candidate = m_author.group(1).strip()
            if candidate:
                author = candidate
            consumed_until = idx + 1
            continue

        m_desc = _DESC_LINE_RE.match(stripped)
        if m_desc:
            description = m_desc.group(1).strip()
            consumed_until = idx + 1
            continue

        # A standalone 《書名》 on line 0
        if idx == 0 and stripped.startswith("《") and stripped.endswith("》") and len(stripped) <= 50:
            title = stripped.strip("《》 ").strip() or title
            consumed_until = idx + 1
            continue

    return title, author, description, consumed_until


def detect_chapters_from_text(text: str, fallback_title: str = "全文") -> list[Chapter]:
    """Split raw novel text into an ordered list of Chapter objects.

    If chapter headings are found, any non-empty preamble before the first heading
    is preserved as an introductory chapter ('前言／楔子') so no text is ever dropped.
    If no headings are found, the entire text becomes a single chapter.
    """
    normalized = (text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized:
        return []

    lines = normalized.split("\n")
    heading_positions: list[tuple[int, str]] = []
    for idx, line in enumerate(lines):
        if is_chapter_heading(line):
            heading_positions.append((idx, line.strip()))

    if not heading_positions:
        return [Chapter(chapter_index=1, title=fallback_title or "全文", content=normalized)]

    chapters: list[Chapter] = []

    # Preserve non-trivial preamble before the first detected chapter heading
    first_heading_idx = heading_positions[0][0]
    preamble = "\n".join(lines[:first_heading_idx]).strip()
    if preamble:
        chapters.append(Chapter(chapter_index=1, title="前言", content=preamble))

    for pos_idx, (line_idx, heading_title) in enumerate(heading_positions):
        next_line_idx = (
            heading_positions[pos_idx + 1][0]
            if pos_idx + 1 < len(heading_positions)
            else len(lines)
        )
        body = "\n".join(lines[line_idx + 1 : next_line_idx]).strip()
        chapters.append(
            Chapter(
                chapter_index=len(chapters) + 1,
                title=heading_title,
                content=body,
            )
        )

    # Re-index cleanly from 1
    for i, ch in enumerate(chapters, start=1):
        ch.chapter_index = i

    return chapters
