"""Abstract base parser and legal/public website support status checking.

Compliance Policy:
    NovelBox only supports publicly accessible, author-authorized, public-domain,
    or user-owned content that the user is legally entitled to preserve.
    DRM circumvention, paywall bypass, authentication bypass, access-control bypass,
    and anti-bot evasion are strictly prohibited.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import urlparse

import requests

from core.models import Book, SiteStatus
from utils.logger import get_logger

logger = get_logger(__name__)

ProgressCallback = Callable[[int, str], None]


class ParserError(RuntimeError):
    """Raised when parsing a local file or supported source fails."""


class BaseParser(ABC):
    """Abstract base class for all local importers and future web parsers."""

    name: str = "BaseParser"
    description: str = ""
    supported_extensions: tuple[str, ...] = ()
    supported_domains: tuple[str, ...] = ()
    requires_browser: bool = False

    def can_handle_file(self, file_path: Path | str) -> bool:
        """Return True if this parser handles the given local file extension."""
        suffix = Path(file_path).suffix.lower()
        return bool(suffix and suffix in self.supported_extensions)

    def can_handle_url(self, url: str) -> bool:
        """Return True if this parser explicitly supports the URL's domain."""
        if not self.supported_domains:
            return False
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
        if not host:
            return False
        return any(host == d or host.endswith(f".{d}") for d in self.supported_domains)

    @abstractmethod
    def parse(
        self,
        source: Path | str,
        progress_callback: Optional[ProgressCallback] = None,
    ) -> Book:
        """Parse the given source into a Book with populated chapters."""

    @staticmethod
    def check_url_reachability(
        url: str,
        parser_name: Optional[str] = None,
        supported: bool = False,
        timeout: int = 8,
    ) -> SiteStatus:
        """Perform a standard, transparent HTTP check on a public URL.

        Strictly checks normal public accessibility without any authentication,
        cookie spoofing, or anti-bot circumvention.
        """
        cleaned = (url or "").strip()
        parsed = urlparse(cleaned)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            return SiteStatus(
                url=cleaned,
                supported=False,
                reachable=False,
                message="網址格式無效，請輸入以 http:// 或 https:// 開頭的公開網址。",
            )

        headers = {
            "User-Agent": "NovelBox/0.1 (Personal Legal Reading Archiver)",
            "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
        }
        try:
            resp = requests.head(cleaned, headers=headers, timeout=timeout, allow_redirects=True)
            # Some public servers disallow HEAD (405) — fall back to a light GET
            if resp.status_code == 405:
                resp = requests.get(cleaned, headers=headers, timeout=timeout, stream=True)
                resp.close()

            code = resp.status_code
            if 200 <= code < 400:
                if supported:
                    msg = f"網站可正常公開存取（HTTP {code}），對應解析器：{parser_name}。"
                else:
                    msg = (
                        f"網站可正常公開存取（HTTP {code}），但目前第一階段尚未內建此網站專屬解析器。"
                        "您可將有權保存的頁面另存為本機 HTML 後，透過「本機檔案匯入」整理。"
                    )
                return SiteStatus(
                    url=cleaned,
                    supported=supported,
                    reachable=True,
                    status_code=code,
                    parser_name=parser_name,
                    message=msg,
                )

            if code in (401, 403):
                return SiteStatus(
                    url=cleaned,
                    supported=False,
                    reachable=False,
                    status_code=code,
                    parser_name=parser_name,
                    message=(
                        f"伺服器回應 HTTP {code}（需要登入驗證或拒絕公開存取）。"
                        "基於合規原則，NovelBox 不支援繞過登入、付費牆或存取限制。"
                    ),
                )

            return SiteStatus(
                url=cleaned,
                supported=supported,
                reachable=False,
                status_code=code,
                parser_name=parser_name,
                message=f"網站目前無法正常存取（HTTP {code}）。",
            )
        except requests.Timeout:
            logger.warning("檢查網站連線逾時：%s", cleaned)
            return SiteStatus(
                url=cleaned,
                supported=supported,
                reachable=False,
                parser_name=parser_name,
                message="連線逾時，請檢查網路連線或稍後再試。",
            )
        except requests.RequestException as exc:
            logger.warning("檢查網站狀態失敗 (%s): %s", cleaned, exc)
            return SiteStatus(
                url=cleaned,
                supported=supported,
                reachable=False,
                parser_name=parser_name,
                message=f"無法連線至指定網址：{exc}",
            )
