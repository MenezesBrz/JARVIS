"""Tema escuro técnico do JARVIS Desktop Command Center."""

STATUS_COLORS = {
    "online": "#22c55e",
    "connected": "#22c55e",
    "offline": "#64748b",
    "disconnected": "#64748b",
    "simulated": "#38bdf8",
    "connecting": "#f59e0b",
    "unavailable": "#94a3b8",
    "error": "#ef4444",
    "awaiting": "#eab308",
}

DARK_QSS = """
QMainWindow, QWidget {
    background-color: #0b1120;
    color: #e2e8f0;
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 10pt;
}
#Sidebar {
    background-color: #0f172a;
    border-right: 1px solid #1e293b;
}
#BrandTitle {
    background: transparent;
    color: #38bdf8;
    font-size: 16pt;
    font-weight: 700;
    letter-spacing: 3px;
}
#BrandSubtitle {
    background: transparent;
    color: #64748b;
    font-size: 8pt;
}
QListWidget#NavList {
    background: transparent;
    border: none;
    outline: none;
}
QListWidget#NavList::item {
    padding: 10px 14px;
    border-radius: 6px;
    margin: 2px 6px;
    color: #cbd5e1;
}
QListWidget#NavList::item:selected {
    background-color: #1e293b;
    color: #38bdf8;
    font-weight: 600;
}
QListWidget#NavList::item:hover {
    background-color: #162033;
}
QFrame.Card {
    background-color: #0f172a;
    border: 1px solid #1e293b;
    border-radius: 8px;
    padding: 10px;
}
QLabel.CardTitle {
    background: transparent;
    color: #94a3b8;
    font-size: 8.5pt;
    font-weight: 600;
    text-transform: uppercase;
}
QLabel.CardValue {
    background: transparent;
    color: #f8fafc;
    font-size: 13pt;
    font-weight: 600;
}
QPushButton {
    background-color: #1e293b;
    color: #e2e8f0;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 6px 14px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #334155;
    border-color: #38bdf8;
}
QPushButton:disabled {
    color: #475569;
    background-color: #0f172a;
    border-color: #1e293b;
}
QPushButton#PrimaryBtn {
    background-color: #0284c7;
    border-color: #0ea5e9;
    color: #ffffff;
}
QPushButton#PrimaryBtn:hover {
    background-color: #0369a1;
}
QPushButton#DangerBtn {
    background-color: #7f1d1d;
    border-color: #ef4444;
    color: #fecaca;
}
QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox {
    background-color: #020617;
    color: #e2e8f0;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 6px;
}
QTableWidget {
    background-color: #0f172a;
    gridline-color: #1e293b;
    border: 1px solid #1e293b;
    border-radius: 6px;
}
QHeaderView::section {
    background-color: #1e293b;
    color: #cbd5e1;
    padding: 6px;
    border: none;
    font-weight: 600;
}
QStatusBar {
    background-color: #0f172a;
    border-top: 1px solid #1e293b;
    color: #94a3b8;
}
"""
