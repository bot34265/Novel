"""Persistent JSON configuration manager for NovelBox."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from utils.logger import get_logger
from utils.paths import get_config_path, get_default_output_dir

logger = get_logger(__name__)


@dataclass
class AppConfig:
    """User-configurable application settings."""

    output_dir: str = ""
    last_import_dir: str = ""
    overwrite_export: bool = False
    include_metadata_in_txt: bool = True

    def ensure_defaults(self, base_dir: Path | None = None) -> None:
        if not self.output_dir:
            self.output_dir = str(get_default_output_dir(base_dir))


class ConfigManager:
    """Load and save UTF-8 JSON application settings safely."""

    def __init__(self, config_path: Path | None = None, base_dir: Path | None = None) -> None:
        self.base_dir = base_dir
        self.config_path = config_path or get_config_path(base_dir)
        self.config = self.load()

    def load(self) -> AppConfig:
        cfg = AppConfig()
        if self.config_path.exists():
            try:
                raw = json.loads(self.config_path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    cfg = AppConfig(
                        output_dir=str(raw.get("output_dir", "")),
                        last_import_dir=str(raw.get("last_import_dir", "")),
                        overwrite_export=bool(raw.get("overwrite_export", False)),
                        include_metadata_in_txt=bool(raw.get("include_metadata_in_txt", True)),
                    )
            except (OSError, json.JSONDecodeError, ValueError) as exc:
                logger.warning("讀取設定檔失敗，改用預設值 (%s): %s", self.config_path, exc)

        cfg.ensure_defaults(self.base_dir)
        return cfg

    def save(self, config: AppConfig | None = None) -> None:
        if config is not None:
            self.config = config
        self.config.ensure_defaults(self.base_dir)
        try:
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            self.config_path.write_text(
                json.dumps(asdict(self.config), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            logger.info("已儲存系統設定至 %s", self.config_path)
        except OSError as exc:
            logger.error("儲存設定檔失敗 %s: %s", self.config_path, exc)
            raise OSError(f"無法儲存系統設定：{exc}") from exc

    def get_output_dir(self) -> Path:
        out_path = Path(self.config.output_dir) if self.config.output_dir else get_default_output_dir(self.base_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        return out_path

    def set_output_dir(self, path: str | Path) -> Path:
        resolved = Path(path).expanduser().resolve()
        resolved.mkdir(parents=True, exist_ok=True)
        self.config.output_dir = str(resolved)
        self.save()
        return resolved
