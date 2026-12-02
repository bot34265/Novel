"""Reserved Playwright browser engine interface for future phases.

Phase 1 Policy:
- Only defines the abstract interface and placeholder stub.
- Does NOT install or invoke browser binaries in Phase 1.
- Strictly limited to publicly accessible, author-authorized, public-domain,
  or legally permitted web pages. Circumventing DRM, paywalls, authentication,
  access controls, or anti-bot mechanisms is strictly prohibited.
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class BaseBrowserEngine(ABC):
    """Abstract interface for rendering normal public dynamic web pages."""

    @abstractmethod
    def is_available(self) -> bool:
        """Return True if the underlying browser runtime is installed and ready."""

    @abstractmethod
    def fetch_public_html(self, url: str, timeout_ms: int = 15000) -> str:
        """Fetch rendered HTML for a publicly accessible URL."""


class PlaywrightBrowserPlaceholder(BaseBrowserEngine):
    """Phase 1 placeholder implementation for Playwright integration."""

    def is_available(self) -> bool:
        return False

    def fetch_public_html(self, url: str, timeout_ms: int = 15000) -> str:
        raise NotImplementedError(
            "Playwright 動態網頁渲染引擎僅於第一階段預留介面，將於後續階段支援公開網頁瀏覽。"
        )
