"""Page 7: 系統設定 (custom output folder, defaults, and system diagnostics)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from database.db_manager import DatabaseManager
from utils.config import ConfigManager
from utils.paths import APP_NAME, APP_VERSION, get_default_output_dir, get_logs_dir


class SettingsPage(QWidget):
    """Application settings page supporting custom export directory and diagnostics."""

    settings_saved = Signal()

    def __init__(
        self,
        config_manager: ConfigManager,
        db_manager: DatabaseManager,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.config_manager = config_manager
        self.db = db_manager
        self._init_ui()
        self._load_values()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        title = QLabel("系統設定")
        title.setObjectName("PageTitle")
        subtitle = QLabel("管理預設輸出資料夾、輸出行為與系統檔案路徑。")
        subtitle.setObjectName("PageSubtitle")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        # Output directory settings card
        card = QFrame()
        card.setObjectName("Card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(20, 18, 20, 18)
        card_layout.setSpacing(12)

        sec_title = QLabel("輸出與檔案設定")
        sec_title.setObjectName("SectionTitle")
        card_layout.addWidget(sec_title)

        dir_row = QHBoxLayout()
        dir_row.setSpacing(8)
        self.output_dir_edit = QLineEdit()
        self.browse_btn = QPushButton("瀏覽...")
        self.browse_btn.clicked.connect(self._on_browse)
        self.reset_btn = QPushButton("重設預設路徑")
        self.reset_btn.clicked.connect(self._on_reset_output_dir)
        dir_row.addWidget(QLabel("預設輸出資料夾："))
        dir_row.addWidget(self.output_dir_edit, stretch=1)
        dir_row.addWidget(self.browse_btn)
        dir_row.addWidget(self.reset_btn)
        card_layout.addLayout(dir_row)

        self.include_meta_check = QCheckBox("預設於輸出 TXT 開頭包含書名與作者標頭")
        self.overwrite_check = QCheckBox("預設覆蓋同名輸出檔案（取消則自動加上序號避免覆蓋）")
        card_layout.addWidget(self.include_meta_check)
        card_layout.addWidget(self.overwrite_check)

        save_row = QHBoxLayout()
        save_row.addStretch(1)
        self.save_btn = QPushButton("儲存設定")
        self.save_btn.setObjectName("PrimaryButton")
        self.save_btn.clicked.connect(self._on_save)
        save_row.addWidget(self.save_btn)
        card_layout.addLayout(save_row)

        layout.addWidget(card)

        # System info card
        info_card = QFrame()
        info_card.setObjectName("Card")
        info_layout = QVBoxLayout(info_card)
        info_layout.setContentsMargins(20, 18, 20, 18)
        info_layout.setSpacing(10)

        info_title = QLabel("系統與資料路徑資訊")
        info_title.setObjectName("SectionTitle")
        info_layout.addWidget(info_title)

        form = QFormLayout()
        form.setSpacing(8)
        form.addRow("軟體版本：", QLabel(f"{APP_NAME} v{APP_VERSION}（第一階段 MVP）"))
        form.addRow("SQLite 書庫位置：", QLabel(str(self.db.db_path)))
        form.addRow("操作日誌資料夾：", QLabel(str(get_logs_dir())))
        form.addRow("原始檔案保護原則：", QLabel("所有匯入均以唯讀模式讀取，絕不修改或覆蓋原始檔案。"))
        info_layout.addLayout(form)

        layout.addWidget(info_card)
        layout.addStretch(1)

    def _load_values(self) -> None:
        self.output_dir_edit.setText(str(self.config_manager.get_output_dir()))
        self.include_meta_check.setChecked(self.config_manager.config.include_metadata_in_txt)
        self.overwrite_check.setChecked(self.config_manager.config.overwrite_export)

    def _on_browse(self) -> None:
        current = self.output_dir_edit.text().strip() or str(self.config_manager.get_output_dir())
        chosen = QFileDialog.getExistingDirectory(self, "選擇預設輸出資料夾", current)
        if chosen:
            self.output_dir_edit.setText(chosen)

    def _on_reset_output_dir(self) -> None:
        self.output_dir_edit.setText(str(get_default_output_dir(self.config_manager.base_dir)))

    def _on_save(self) -> None:
        raw_dir = self.output_dir_edit.text().strip()
        if not raw_dir:
            QMessageBox.warning(self, "設定無效", "輸出資料夾路徑不可為空。")
            return

        try:
            resolved = Path(raw_dir).expanduser().resolve()
            resolved.mkdir(parents=True, exist_ok=True)
            self.config_manager.config.output_dir = str(resolved)
            self.config_manager.config.include_metadata_in_txt = self.include_meta_check.isChecked()
            self.config_manager.config.overwrite_export = self.overwrite_check.isChecked()
            self.config_manager.save()
        except OSError as exc:
            QMessageBox.critical(self, "儲存設定失敗", f"無法建立或儲存輸出資料夾設定：{exc}")
            return

        self.output_dir_edit.setText(str(resolved))
        self.settings_saved.emit()
        QMessageBox.information(self, "設定已儲存", "系統設定已成功儲存。")
