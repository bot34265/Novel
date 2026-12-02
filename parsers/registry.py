"""Central parser registry for local importers and future website parsers."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from core.models import SiteStatus
from parsers.base_parser import BaseParser
from parsers.epub_importer import EpubImporter
from parsers.html_parser import HtmlParser
from parsers.txt_importer import TxtImporter


class ParserRegistry:
    """Manages registered local importers and site-specific parsers."""

    def __init__(self) -> None:
        self._parsers: list[BaseParser] = []
        self.register_default_parsers()

    def register_default_parsers(self) -> None:
        """Register Phase 1 built-in parsers."""
        self.register(TxtImporter())
        self.register(HtmlParser())
        self.register(EpubImporter())

    def register(self, parser: BaseParser) -> None:
        """Register a parser instance if its name is not already present."""
        if not any(existing.name == parser.name for existing in self._parsers):
            self._parsers.append(parser)

    @property
    def parsers(self) -> list[BaseParser]:
        return list(self._parsers)

    def get_supported_extensions(self) -> tuple[str, ...]:
        exts: list[str] = []
        for parser in self._parsers:
            for ext in parser.supported_extensions:
                if ext not in exts:
                    exts.append(ext)
        return tuple(exts)

    def get_parser_for_file(self, file_path: Path | str) -> Optional[BaseParser]:
        """Return the first registered parser that supports the local file."""
        for parser in self._parsers:
            if parser.can_handle_file(file_path):
                return parser
        return None

    def get_parser_for_url(self, url: str) -> Optional[BaseParser]:
        """Return a registered site parser that explicitly supports the given URL."""
        for parser in self._parsers:
            if parser.can_handle_url(url):
                return parser
        return None

    def check_url_support(self, url: str, timeout: int = 8) -> SiteStatus:
        """Check whether a public URL has a registered parser and is publicly reachable."""
        matched = self.get_parser_for_url(url)
        return BaseParser.check_url_reachability(
            url=url,
            parser_name=matched.name if matched else None,
            supported=matched is not None,
            timeout=timeout,
        )
