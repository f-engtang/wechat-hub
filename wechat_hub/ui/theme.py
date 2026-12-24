"""Colors, global stylesheet and inline SVG icons."""

from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

# Palette
BG = "#F3F6F4"
CARD = "#FFFFFF"
SIDEBAR = "#0F211B"
SIDEBAR_HOVER = "#18352B"
SIDEBAR_ACTIVE = "#1D4032"
SIDEBAR_TEXT = "#A9C2B7"
TEXT = "#16231D"
TEXT_SOFT = "#3D5148"
MUTED = "#72857C"
BORDER = "#E3ECE7"
ACCENT = "#07C160"
ACCENT_HOVER = "#06AD56"
ACCENT_SOFT = "#E8F8EF"
BLUE = "#2F6FED"
BLUE_SOFT = "#EAF1FE"
AMBER = "#D97706"
AMBER_SOFT = "#FEF3E2"
RED = "#DC3D43"
RED_SOFT = "#FDECEC"
PURPLE = "#7C5CFC"
PURPLE_SOFT = "#F0ECFF"

FONT_FAMILY = '"Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI", sans-serif'


def build_qss() -> str:
    return f"""
* {{
    font-family: {FONT_FAMILY};
    color: {TEXT};
    outline: none;
}}
QMainWindow, QWidget#Root, QDialog {{
    background: {BG};
}}
QWidget#Page {{
    background: {BG};
}}
QFrame#Sidebar {{
    background: {SIDEBAR};
    border: none;
}}
QLabel#BrandTitle {{
    color: #FFFFFF;
    font-size: 21px;
    font-weight: 700;
}}
QLabel#BrandSub {{
    color: #7FA394;
    font-size: 11px;
    letter-spacing: 1px;
}}
QLabel#SideSection {{
    color: #5F8274;
    font-size: 11px;
    font-weight: 600;
    padding-left: 14px;
}}
QPushButton#Nav {{
    background: transparent;
    color: {SIDEBAR_TEXT};
    text-align: left;
    padding: 0 14px;
    border: none;
    border-radius: 10px;
    font-size: 14px;
    min-height: 44px;
}}
QPushButton#Nav:hover {{
    background: {SIDEBAR_HOVER};
    color: #EAF7F1;
}}
QPushButton#Nav:checked {{
    background: {SIDEBAR_ACTIVE};
    color: #FFFFFF;
    font-weight: 600;
}}
QFrame#SideStatus {{
    background: #163027;
    border: 1px solid #21473A;
    border-radius: 12px;
}}
QLabel#SideStatusTitle {{
    color: #EAF7F1;
    font-size: 13px;
    font-weight: 600;
}}
QLabel#SideStatusSub {{
    color: #86A99B;
    font-size: 11px;
}}
QLabel#PageTitle {{
    font-size: 25px;
    font-weight: 700;
    color: {TEXT};
}}
QLabel#PageSub {{
    font-size: 13px;
    color: {MUTED};
}}
QLabel#SectionTitle {{
    font-size: 15px;
    font-weight: 700;
    color: {TEXT};
}}
QLabel#Muted {{
    color: {MUTED};
    font-size: 12px;
}}
QLabel#Soft {{
    color: {TEXT_SOFT};
    font-size: 13px;
}}
QFrame#Card {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 16px;
}}
QFrame#CardActive {{
    background: {CARD};
    border: 1px solid #8EDDB2;
    border-radius: 16px;
}}
QFrame#Notice {{
    background: {AMBER_SOFT};
    border: 1px solid #F6DDB5;
    border-radius: 12px;
}}
QFrame#NoticeGreen {{
    background: {ACCENT_SOFT};
    border: 1px solid #BFEBD2;
    border-radius: 12px;
}}
QFrame#NoticeBlue {{
    background: {BLUE_SOFT};
    border: 1px solid #CBDCFB;
    border-radius: 12px;
}}
QFrame#StatCard {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 14px;
}}
QLabel#StatLabel {{
    color: {MUTED};
    font-size: 12px;
}}
QLabel#StatValue {{
    color: {TEXT};
    font-size: 24px;
    font-weight: 700;
}}
QLabel#StatHint {{
    color: {MUTED};
    font-size: 11px;
}}
QPushButton {{
    border: none;
}}
QPushButton#Primary {{
    background: {ACCENT};
    color: #FFFFFF;
    border-radius: 10px;
    padding: 9px 18px;
    font-size: 13px;
    font-weight: 600;
    min-height: 20px;
}}
QPushButton#Primary:hover {{
    background: {ACCENT_HOVER};
}}
QPushButton#Primary:pressed {{
    background: #059A4C;
}}
QPushButton#Primary:disabled {{
    background: #BDE8D0;
    color: #F4FFF9;
}}
QPushButton#Ghost {{
    background: #FFFFFF;
    color: {TEXT_SOFT};
    border: 1px solid {BORDER};
    border-radius: 10px;
    padding: 8px 14px;
    font-size: 13px;
    font-weight: 500;
}}
QPushButton#Ghost:hover {{
    background: #F1F7F4;
    border-color: #CFE0D8;
    color: {TEXT};
}}
QPushButton#Ghost:disabled {{
    color: #A9B8B1;
    background: #F6F9F7;
}}
QPushButton#GhostGreen {{
    background: {ACCENT_SOFT};
    color: #058A43;
    border: 1px solid #BFEBD2;
    border-radius: 10px;
    padding: 8px 14px;
    font-size: 13px;
    font-weight: 600;
}}
QPushButton#GhostGreen:hover {{
    background: #D9F4E5;
}}
QPushButton#Danger {{
    background: {RED};
    color: #FFFFFF;
    border-radius: 10px;
    padding: 9px 18px;
    font-size: 13px;
    font-weight: 600;
}}
QPushButton#Danger:hover {{
    background: #C73338;
}}
QPushButton#Link {{
    background: transparent;
    color: {BLUE};
    font-size: 13px;
    padding: 4px 2px;
    text-align: left;
}}
QPushButton#Link:hover {{
    color: #1E56C9;
    text-decoration: underline;
}}
QPushButton#More {{
    background: transparent;
    border-radius: 8px;
    padding: 6px;
}}
QPushButton#More:hover {{
    background: #F0F5F2;
}}
QPushButton#IconBtn {{
    background: transparent;
    border-radius: 8px;
    padding: 7px;
}}
QPushButton#IconBtn:hover {{
    background: #EAF2EE;
}}
QPushButton#CloseBtn {{
    background: transparent;
    border-radius: 8px;
    font-size: 16px;
    color: {MUTED};
}}
QPushButton#CloseBtn:hover {{
    background: #EEF4F1;
    color: {TEXT};
}}
QLineEdit {{
    background: #FFFFFF;
    border: 1px solid #D7E4DE;
    border-radius: 9px;
    padding: 9px 12px;
    font-size: 13px;
    selection-background-color: {ACCENT};
}}
QLineEdit:focus {{
    border: 1px solid {ACCENT};
}}
QPlainTextEdit {{
    background: #0F1B17;
    color: #CFE3DA;
    border: 1px solid #1E332B;
    border-radius: 12px;
    padding: 12px;
    font-family: "Cascadia Mono", "Consolas", monospace;
    font-size: 12px;
    selection-background-color: #1D5B43;
}}
QScrollArea {{
    border: none;
    background: transparent;
}}
QScrollArea > QWidget > QWidget {{
    background: transparent;
}}
QScrollBar:vertical {{
    width: 9px;
    background: transparent;
    margin: 2px 0 2px 0;
}}
QScrollBar::handle:vertical {{
    background: #C8D8D1;
    border-radius: 4px;
    min-height: 36px;
}}
QScrollBar::handle:vertical:hover {{
    background: #AFC4BA;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
}}
QMenu {{
    background: #FFFFFF;
    border: 1px solid {BORDER};
    border-radius: 10px;
    padding: 6px;
}}
QMenu::item {{
    padding: 8px 26px 8px 12px;
    border-radius: 7px;
    font-size: 13px;
}}
QMenu::item:selected {{
    background: #EEF6F2;
    color: {TEXT};
}}
QMenu::separator {{
    height: 1px;
    background: {BORDER};
    margin: 5px 8px;
}}
QProgressBar {{
    border: none;
    background: #E4EFEA;
    border-radius: 4px;
    max-height: 8px;
    min-height: 8px;
}}
QProgressBar::chunk {{
    background: {ACCENT};
    border-radius: 4px;
}}
QToolTip {{
    background: #172A22;
    color: #FFFFFF;
    border: none;
    padding: 6px 9px;
    border-radius: 6px;
    font-size: 12px;
}}
QLabel#Badge {{
    border-radius: 9px;
    padding: 3px 9px;
    font-size: 11px;
    font-weight: 600;
}}
QLabel#Badge[tone="green"] {{
    background: {ACCENT_SOFT};
    color: #058A43;
}}
QLabel#Badge[tone="blue"] {{
    background: {BLUE_SOFT};
    color: #2259C7;
}}
QLabel#Badge[tone="amber"] {{
    background: {AMBER_SOFT};
    color: #B45F06;
}}
QLabel#Badge[tone="red"] {{
    background: {RED_SOFT};
    color: {RED};
}}
QLabel#Badge[tone="gray"] {{
    background: #EEF3F0;
    color: {MUTED};
}}
QLabel#Badge[tone="purple"] {{
    background: {PURPLE_SOFT};
    color: #5B3FE0;
}}
QLabel#DialogTitle {{
    font-size: 18px;
    font-weight: 700;
}}
QLabel#DialogText {{
    font-size: 13px;
    color: {TEXT_SOFT};
    line-height: 150%;
}}
QFrame#StepBox {{
    background: #F7FAF8;
    border: 1px solid #E8F0EC;
    border-radius: 12px;
}}
QLabel#StepNum {{
    background: {ACCENT_SOFT};
    color: #058A43;
    border-radius: 12px;
    font-size: 12px;
    font-weight: 700;
}}
QFrame#Divider {{
    background: {BORDER};
    max-height: 1px;
    min-height: 1px;
    border: none;
}}
"""


# ---------------------------------------------------------------------------
# Icons (inline SVG, stroke-based)
# ---------------------------------------------------------------------------
_PATHS: dict[str, str] = {
    "users": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "bolt": '<path d="M13 2 4.5 13.5H11l-1 8.5 9-12h-6.5L13 2z"/>',
    "sliders": '<path d="M4 6h9"/><path d="M17 6h3"/><circle cx="15" cy="6" r="2"/><path d="M4 12h3"/><path d="M11 12h9"/><circle cx="9" cy="12" r="2"/><path d="M4 18h11"/><path d="M19 18h1"/><circle cx="17" cy="18" r="2"/>',
    "logs": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/><path d="M8 13h8"/><path d="M8 17h5"/>',
    "plus": '<path d="M12 5v14"/><path d="M5 12h14"/>',
    "refresh": '<path d="M21 12a9 9 0 1 1-2.64-6.36"/><path d="M21 3v6h-6"/>',
    "more": '<circle cx="5" cy="12" r="1.6" fill="currentColor" stroke="none"/><circle cx="12" cy="12" r="1.6" fill="currentColor" stroke="none"/><circle cx="19" cy="12" r="1.6" fill="currentColor" stroke="none"/>',
    "play": '<path d="M7 4.5v15l12-7.5-12-7.5z"/>',
    "swap": '<path d="M4 7h14"/><path d="m15 3 4 4-4 4"/><path d="M20 17H6"/><path d="m9 13-4 4 4 4"/>',
    "qr": '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><path d="M14 14h3v3h-3z"/><path d="M20 14v0"/><path d="M14 20h3"/><path d="M20 17v4"/><path d="M17 20h4"/>',
    "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7z"/>',
    "shield": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/>',
    "check": '<path d="m5 12 4 4L19 6"/>',
    "x": '<path d="M6 6l12 12"/><path d="M18 6 6 18"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5"/><path d="M12 8h.01"/>',
    "warning": '<path d="M10.3 3.7 2.4 17.2A2 2 0 0 0 4.1 20h15.8a2 2 0 0 0 1.7-2.8L13.7 3.7a2 2 0 0 0-3.4 0z"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "power": '<path d="M12 2v10"/><path d="M18.4 6.6a9 9 0 1 1-12.77.04"/>',
    "trash": '<path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="M19 6l-1 14H6L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/>',
    "edit": '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"/>',
    "lock": '<rect x="4" y="10" width="16" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>',
    "monitor": '<rect x="2" y="3" width="20" height="14" rx="2"/><path d="M8 21h8"/><path d="M12 17v4"/>',
    "wechat": '<path d="M9.5 4C5.4 4 2 6.7 2 10c0 1.9 1.1 3.6 2.9 4.7L4 17.5l3.1-1.6c.8.2 1.6.3 2.4.3"/><path d="M15.5 8.5c3.6 0 6.5 2.3 6.5 5.2 0 1.6-.9 3-2.4 4l.6 2.3-2.7-1.3c-.7.2-1.3.2-2 .2-3.6 0-6.5-2.3-6.5-5.2s2.9-5.2 6.5-5.2z"/>',
    "sparkle": '<path d="m12 3 1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3z"/><path d="M19 16v4"/><path d="M17 18h4"/>',
    "arrow-right": '<path d="M5 12h14"/><path d="m13 6 6 6-6 6"/>',
    "chevron-down": '<path d="m6 9 6 6 6-6"/>',
    "key": '<circle cx="8" cy="15" r="4"/><path d="m11 12 8-8"/><path d="m16 7 3 3"/><path d="m19 4 2 2"/>',
}


def _svg(name: str, color: str, stroke: float = 1.8) -> bytes:
    body = _PATHS.get(name, _PATHS["info"]).replace("currentColor", color)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" '
        f'fill="none" stroke="{color}" stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round">'
        f"{body}</svg>"
    )
    return svg.encode("utf-8")


@lru_cache(maxsize=256)
def pixmap(name: str, color: str = TEXT, size: int = 20, stroke: float = 1.8) -> QPixmap:
    renderer = QSvgRenderer(QByteArray(_svg(name, color, stroke)))
    pm = QPixmap(QSize(size, size))
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(painter)
    painter.end()
    return pm


def icon(name: str, color: str = TEXT, size: int = 20, stroke: float = 1.8) -> QIcon:
    return QIcon(pixmap(name, color, size, stroke))


def tint(color: str, alpha: float = 1.0) -> QColor:
    c = QColor(color)
    c.setAlphaF(max(0.0, min(1.0, alpha)))
    return c
