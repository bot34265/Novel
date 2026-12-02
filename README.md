# NovelBox — 個人小說收藏與下載管理器

NovelBox 是一套以 **Python 3.12 + PySide6** 開發的 Windows 原生桌面應用程式，協助使用者將自己依法有權保存的網路小說與本機電子書整理為乾淨的 **UTF-8 TXT** 與 **EPUB** 格式，方便於手機、iPad、平板與各類電子書閱讀器離線閱讀。

> **法規與合規聲明**  
> 本工具僅支援合法公開、作者授權、公版作品，或使用者依法有權存取及保存之內容。  
> 嚴禁且不實作任何破解 DRM、繞過付費牆、登入驗證、網站存取限制或反爬蟲機制之功能。

---

## 第一階段（MVP）已完成功能

- **Windows 原生繁體中文桌面介面**（PySide6、高 DPI 縮放支援、左側導覽列 + 右側 7 大工作區）
- **本機檔案匯入**：
  - 支援 `.txt`（自動偵測 **UTF-8 / UTF-8-SIG / GBK / GB18030 / Big5** 編碼）
  - 支援 `.html` / `.htm` / `.xhtml`（`BeautifulSoup4 + lxml` 清理網頁雜訊並提取章節）
  - 支援 `.epub`（`EbookLib` 依閱讀順序讀取目錄與章節）
  - 自動辨識小說書名、作者與章節結構
  - 保留原始檔案（唯讀讀取，絕不覆蓋）
  - 透過檔案 SHA-256 雜湊與書名／作者比對，防止重複匯入
- **SQLite 個人書庫**（`data/novelbox.db`）：支援書籍清單檢視、關鍵字搜尋、統計資訊、章節預覽與移除書庫紀錄
- **UTF-8 TXT 輸出**：支援自訂輸出資料夾、選擇是否加入書名作者標頭與自動防覆蓋編號
- **模組化解析器架構**：包含 `BaseParser`、`TxtImporter`、`HtmlParser`、`EpubImporter`、`ParserRegistry` 與公開網站支援狀態檢查，並預留 Playwright 公開動態網頁介面（第一階段不安裝瀏覽器核心）
- **完整操作日誌與自動化打包**：操作日誌寫入 `logs/novelbox.log`，附 `run.bat`、`NovelBox.spec` 與 GitHub Actions Windows EXE 自動編譯流程

### 後續開發規劃（第二階段）
- 章節排序（上移／下移）、標題與內文編輯、章節合併與刪除
- 簡體中文轉繁體中文（`opencc-python-reimplemented`）
- 清除多餘空行與自訂雜訊文字規則
- EPUB 電子書製作與輸出（`EbookLib`）

---

## 專案目錄結構

```text
Novel/
├── main.py                              # 應用程式進入點
├── run.bat                              # Windows 快速啟動腳本
├── NovelBox.spec                        # PyInstaller Windows EXE 打包設定
├── requirements.txt                     # 執行期相依套件
├── requirements-dev.txt                 # 開發、測試與打包相依套件
├── README.md                            # 專案說明文件
├── .github/workflows/build-windows.yml  # GitHub Actions 自動編譯 Windows EXE
├── core/                                # 核心領域模型與業務服務
│   ├── models.py                        # Book / Chapter / ImportResult / ExportResult / SiteStatus
│   ├── chapter_detector.py              # 書名、作者與章節自動辨識
│   ├── importer_service.py              # 匯入流程控制與防重複檢查
│   ├── exporter_service.py              # UTF-8 TXT 輸出（與第二階段 EPUB 介面）
│   └── browser_engine.py                # Playwright 公開動態網頁預留介面
├── database/
│   └── db_manager.py                    # SQLite 書庫管理模組
├── parsers/                             # 解析器與本機匯入器模組
│   ├── base_parser.py                   # BaseParser 基底類別與合規網站狀態檢查
│   ├── txt_importer.py                  # TXT 匯入器（UTF-8 / GBK / Big5）
│   ├── html_parser.py                   # HTML 通用解析器
│   ├── epub_importer.py                 # EPUB 匯入器
│   └── registry.py                      # 解析器註冊表與分派中心
├── ui/                                  # PySide6 桌面介面
│   ├── main_window.py                   # 主視窗與左側導覽列
│   ├── styles.py                        # 現代化 Windows 介面樣式表
│   ├── workers.py                       # 背景執行緒（匯入／輸出／網站檢查）
│   └── pages/                           # 7 大主要頁面
│       ├── download_page.py             # 1. 小說下載（框架與網站狀態檢查）
│       ├── import_page.py               # 2. 本機檔案匯入
│       ├── chapter_page.py              # 3. 章節管理
│       ├── text_cleaner_page.py         # 4. 文字整理
│       ├── export_page.py               # 5. 電子書輸出
│       ├── library_page.py              # 6. 我的書庫
│       └── settings_page.py             # 7. 系統設定
├── utils/                               # 共用工具模組
│   ├── config.py                        # JSON 系統設定管理
│   ├── encoding.py                      # UTF-8 / GBK / Big5 編碼自動偵測
│   ├── file_hash.py                     # SHA-256 檔案雜湊計算
│   ├── logger.py                        # 輪轉 UTF-8 日誌（logs/novelbox.log）
│   └── paths.py                         # 跨平台路徑與 Windows 安全檔名處理
└── tests/                               # pytest 自動化測試套件
```

---

## 在 Windows 本機執行

### 方式一：使用啟動腳本（推薦）
1. 安裝 **Python 3.12+**（安裝時請勾選 **Add Python to PATH**）。
2. 下載或 `git clone` 本專案至 Windows 電腦。
3. （選用）在專案根目錄建立虛擬環境：
   ```powershell
   python -m venv .venv
   .venv\Scripts\pip install -r requirements.txt
   ```
4. 直接雙擊 **`run.bat`** 即可啟動 NovelBox（若未安裝套件，`run.bat` 會自動執行 `pip install -r requirements.txt`）。

### 方式二：手動指令啟動
```powershell
pip install -r requirements.txt
python main.py
```

---

## 透過 GitHub Actions 下載 Windows EXE

本專案已內建 `.github/workflows/build-windows.yml`，每次推送程式碼至 `main` 分支（或手動觸發）時，GitHub Actions 會在 `windows-latest` 環境中自動執行測試並使用 PyInstaller 編譯獨立執行檔：

1. 前往 GitHub 專案頁面的 **Actions** 分頁。
2. 點選最新一筆成功的 **Build Windows EXE** 工作流程（或點選右側 **Run workflow** 手動觸發）。
3. 捲動至頁面最下方的 **Artifacts** 區塊。
4. 下載 **`NovelBox-Windows-EXE`** 壓縮檔，解壓縮後直接雙擊 **`NovelBox.exe`** 即可在 Windows 執行，無須安裝 Python。

---

## 執行自動化測試

在開發或無螢幕 Linux CI 環境下，可透過以下指令執行完整測試套件（含 GUI 頁面切換與 TXT/HTML/EPUB 匯入匯出驗證）：

```bash
QT_QPA_PLATFORM=offscreen pytest -v
```
