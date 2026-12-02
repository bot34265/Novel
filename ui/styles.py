"""Modern Windows-native inspired QSS theme for NovelBox."""

APP_STYLESHEET = """
QMainWindow {
    background-color: #F4F6F9;
}

QWidget {
    font-family: "Microsoft JhengHei UI", "Segoe UI", "PingFang TC", "Noto Sans CJK TC", sans-serif;
    font-size: 10pt;
    color: #1E293B;
}

/* Left Navigation Sidebar */
QFrame#Sidebar {
    background-color: #FFFFFF;
    border-right: 1px solid #E2E8F0;
}

QLabel#AppTitle {
    font-size: 16pt;
    font-weight: 700;
    color: #0F172A;
}

QLabel#AppSubtitle {
    font-size: 9pt;
    color: #64748B;
}

QListWidget#NavList {
    background-color: transparent;
    border: none;
    outline: none;
    padding: 6px 8px;
}

QListWidget#NavList::item {
    padding: 11px 14px;
    margin: 2px 0px;
    border-radius: 8px;
    color: #334155;
    font-weight: 500;
}

QListWidget#NavList::item:hover {
    background-color: #F1F5F9;
    color: #0F172A;
}

QListWidget#NavList::item:selected {
    background-color: #EFF6FF;
    color: #1D4ED8;
    font-weight: 700;
}

/* Cards & Panels */
QFrame#Card {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
}

QFrame#NoticeBanner {
    background-color: #FFFBEB;
    border: 1px solid #FDE68A;
    border-radius: 8px;
}

QFrame#InfoBanner {
    background-color: #EFF6FF;
    border: 1px solid #BFDBFE;
    border-radius: 8px;
}

QLabel#PageTitle {
    font-size: 15pt;
    font-weight: 700;
    color: #0F172A;
}

QLabel#PageSubtitle {
    font-size: 9.5pt;
    color: #64748B;
}

QLabel#SectionTitle {
    font-size: 11pt;
    font-weight: 700;
    color: #1E293B;
}

/* Buttons */
QPushButton {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 7px 14px;
    color: #1E293B;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #F8FAFC;
    border-color: #94A3B8;
}

QPushButton:pressed {
    background-color: #E2E8F0;
}

QPushButton:disabled {
    background-color: #F1F5F9;
    color: #94A3B8;
    border-color: #E2E8F0;
}

QPushButton#PrimaryButton {
    background-color: #2563EB;
    border: 1px solid #2563EB;
    color: #FFFFFF;
    font-weight: 600;
}

QPushButton#PrimaryButton:hover {
    background-color: #1D4ED8;
    border-color: #1D4ED8;
}

QPushButton#PrimaryButton:pressed {
    background-color: #1E40AF;
}

QPushButton#PrimaryButton:disabled {
    background-color: #93C5FD;
    border-color: #93C5FD;
    color: #FFFFFF;
}

QPushButton#DangerButton {
    background-color: #FFFFFF;
    border: 1px solid #FCA5A5;
    color: #DC2626;
}

QPushButton#DangerButton:hover {
    background-color: #FEF2F2;
    border-color: #EF4444;
}

/* Inputs */
QLineEdit, QComboBox, QTextEdit, QPlainTextEdit {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 6px 10px;
    selection-background-color: #DBEAFE;
    selection-color: #1E3A8A;
}

QLineEdit:focus, QComboBox:focus, QTextEdit:focus, QPlainTextEdit:focus {
    border-color: #2563EB;
}

/* Tables & Lists */
QTableWidget, QListWidget {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 8px;
    gridline-color: #F1F5F9;
}

QHeaderView::section {
    background-color: #F8FAFC;
    color: #475569;
    font-weight: 600;
    padding: 8px 10px;
    border: none;
    border-bottom: 1px solid #E2E8F0;
}

/* Progress Bar */
QProgressBar {
    background-color: #E2E8F0;
    border: none;
    border-radius: 6px;
    height: 16px;
    text-align: center;
    color: #0F172A;
    font-size: 9pt;
    font-weight: 600;
}

QProgressBar::chunk {
    background-color: #2563EB;
    border-radius: 6px;
}

/* Status Bar */
QStatusBar {
    background-color: #FFFFFF;
    border-top: 1px solid #E2E8F0;
    color: #475569;
}
"""
