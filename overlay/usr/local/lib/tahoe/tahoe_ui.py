"""Shared v8 Real Live-Blur Liquid Glass design tokens, KWindowEffects/LayerShellQt bridge, single-instance IPC, smooth animations, and vector glyphs for TahoeOS 26."""
from __future__ import annotations

import ctypes
import json
import math
import os
import subprocess
import threading
from pathlib import Path
from typing import Callable, Dict

from PyQt6.QtCore import (
    QEasingCurve,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    QTimer,
)
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QFont,
    QGuiApplication,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QRadialGradient,
)
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import QWidget

try:
    from PyQt6 import sip as _sip
except Exception:
    _sip = None

CONFIG_DIR = Path.home() / ".config" / "tahoe"
CACHE_DIR = Path.home() / ".cache" / "tahoe"
STATE_FILE = CONFIG_DIR / "state.json"

ASSETS_DIR = Path("/usr/share/tahoe-assets")
WALLPAPER_LIGHT = ASSETS_DIR / "tahoe-26-light-wave.png"
WALLPAPER_LIGHT_1080 = ASSETS_DIR / "tahoe-26-light-wave-1080p.png"
WALLPAPER_DARK = ASSETS_DIR / "tahoe-26-dark-wave.png"
WALLPAPER_DARK_1080 = ASSETS_DIR / "tahoe-26-dark-wave-1080p.png"
PHOTO_MOUNTAIN = ASSETS_DIR / "tahoe-photo-mountain.png"
MENU_EMBLEM = ASSETS_DIR / "tahoe-menu-emblem.svg"
MENU_EMBLEM_DARK = ASSETS_DIR / "tahoe-menu-emblem-dark.svg"
FOLDERS_DIR = ASSETS_DIR / "folders"

# LayerShellQt constants (mirror tahoe_glass.cpp)
LAYER_BACKGROUND = 0
LAYER_BOTTOM = 1
LAYER_TOP = 2
LAYER_OVERLAY = 3

ANCHOR_TOP = 1
ANCHOR_BOTTOM = 2
ANCHOR_LEFT = 4
ANCHOR_RIGHT = 8

KB_NONE = 0
KB_EXCLUSIVE = 1
KB_ON_DEMAND = 2

DEFAULT_CONTROL_CENTER_LAYOUT = {
    "show_now_playing": True,
    "show_focus": True,
    "show_stage_manager": True,
    "show_mirroring": True,
    "show_display": True,
    "show_sound": True,
    "quick_toggles": ["theme", "calc", "timer", "capture"],
    "show_empty_slots": False,  # Compact height <=560px by default so CC never hits Dock!
}

DEFAULT_STATE = {
    "mode": "light",
    "theme": "light",
    "tint": "default",
    "icon_tint": "default",
    "glass_mode": "smooth_vm",
    "glass_style": "liquid",
    "refraction": 1.0,
    "dispersion": 0.5,
    "clarity": 0.85,
    "specular": 1.0,
    "accent": "#007AFF",
    "focus": False,
    "focus_label": "Personal",
    "airdrop": True,
    "stage_manager": False,
    "mirroring": False,
    "city": "San Francisco",
    "widget_photo": str(PHOTO_MOUNTAIN),
    "dock_size": 58,
    "control_center_edit": False,
    "control_center_layout": dict(DEFAULT_CONTROL_CENTER_LAYOUT),
}

# Pure translucent QPixmap cache (tiny memory footprint, 0 position keys, LRU-trimmed!)
_SURFACE_CACHE: Dict[tuple, QPixmap] = {}
_CACHE_MAX_ENTRIES = 128
_STATE_CACHE_MTIME: int = -1
_STATE_CACHE_DATA: Dict = {}

# ---------------------------------------------------------------------------
# Native C++/Qt6 Real Live Blur & LayerShellQt Bridge (libtahoe_glass.so)
# ---------------------------------------------------------------------------

_GLASS_LIB = None
_GLASS_LIB_LOADED = False


def _load_glass_lib():
    global _GLASS_LIB, _GLASS_LIB_LOADED
    if _GLASS_LIB_LOADED:
        return _GLASS_LIB
    _GLASS_LIB_LOADED = True
    if is_offscreen():
        return None
    for cand in (
        "/usr/local/lib/tahoe/libtahoe_glass.so",
        str(Path(__file__).resolve().parent / "libtahoe_glass.so"),
    ):
        if Path(cand).is_file():
            try:
                lib = ctypes.CDLL(cand)
                lib.tahoe_glass_has_layer_shell.restype = ctypes.c_int
                lib.tahoe_enable_blur.argtypes = [
                    ctypes.c_void_p, ctypes.c_int,
                    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                ]
                lib.tahoe_enable_blur_rects.argtypes = [
                    ctypes.c_void_p, ctypes.POINTER(ctypes.c_int), ctypes.c_int,
                ]
                lib.tahoe_set_layer_shell.argtypes = [
                    ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                    ctypes.c_int, ctypes.c_int, ctypes.c_char_p,
                ]
                lib.tahoe_set_layer_shell.restype = ctypes.c_int
                _GLASS_LIB = lib
                return lib
            except Exception:
                pass
    return None


def _unwrap_qwindow(widget: QWidget) -> int:
    if _sip is None:
        return 0
    try:
        # Ensure native QWindow handle exists
        _ = widget.winId()
        qwin = widget.windowHandle()
        if qwin is None:
            return 0
        return int(_sip.unwrapinstance(qwin))
    except Exception:
        return 0


def has_native_glass() -> bool:
    return _load_glass_lib() is not None


def enable_blur_behind(widget: QWidget, rect: tuple[int, int, int, int, int] | None = None) -> bool:
    """Enable REAL live KWin compositor blur-behind (org_kde_kwin_blur_manager on Wayland, _KDE_NET_WM_BLUR_BEHIND_REGION on X11)."""
    lib = _load_glass_lib()
    if lib is None:
        return False
    ptr = _unwrap_qwindow(widget)
    if not ptr:
        return False
    try:
        if rect is None:
            lib.tahoe_enable_blur(ctypes.c_void_p(ptr), 1, 0, 0, widget.width(), widget.height(), 24)
        else:
            x, y, w, h, r = [int(v) for v in rect]
            lib.tahoe_enable_blur(ctypes.c_void_p(ptr), 1, x, y, w, h, r)
        return True
    except Exception:
        return False


def enable_blur_rects(widget: QWidget, rects: list[tuple[int, int, int, int, int]]) -> bool:
    """Enable REAL live KWin blur strictly behind each floating rounded tile (zero haze in gaps!)."""
    lib = _load_glass_lib()
    if lib is None or not rects:
        return False
    ptr = _unwrap_qwindow(widget)
    if not ptr:
        return False
    try:
        flat: list[int] = []
        for x, y, w, h, r in rects:
            if w > 0 and h > 0:
                flat.extend([int(x), int(y), int(w), int(h), int(r)])
        count = len(flat) // 5
        if count <= 0:
            lib.tahoe_enable_blur_rects(ctypes.c_void_p(ptr), None, 0)
            return True
        arr = (ctypes.c_int * len(flat))(*flat)
        lib.tahoe_enable_blur_rects(ctypes.c_void_p(ptr), arr, count)
        return True
    except Exception:
        return False


def set_layer_shell(
    widget: QWidget,
    *,
    layer: int = LAYER_TOP,
    anchors: int = ANCHOR_TOP | ANCHOR_RIGHT,
    margin_top: int = 12,
    margin_right: int = 14,
    margin_bottom: int = 0,
    margin_left: int = 0,
    keyboard_mode: int = KB_NONE,
    exclusive_zone: int = 0,
    scope: str = "tahoe-overlay",
) -> bool:
    """Anchor overlay natively on Wayland via LayerShellQt (call BEFORE widget.show()!)."""
    if is_offscreen():
        return False
    lib = _load_glass_lib()
    if lib is None:
        return False
    ptr = _unwrap_qwindow(widget)
    if not ptr:
        return False
    try:
        return bool(lib.tahoe_set_layer_shell(
            ctypes.c_void_p(ptr),
            int(layer), int(anchors),
            int(margin_top), int(margin_right), int(margin_bottom), int(margin_left),
            int(keyboard_mode), int(exclusive_zone),
            scope.encode("utf-8"),
        ))
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Single-Instance IPC / Toggle (fixes stacked duplicate CC/Spotlight bug!)
# ---------------------------------------------------------------------------

def send_single_instance_msg(app_id: str, message: str = "toggle", timeout_ms: int = 250) -> bool:
    """Return True if an existing instance received `message` (caller should exit 0)."""
    sock = QLocalSocket()
    sock.connectToServer(f"tahoe-os-{app_id}")
    if sock.waitForConnected(timeout_ms):
        try:
            sock.write(message.encode("utf-8"))
            sock.flush()
            sock.waitForBytesWritten(timeout_ms)
        except Exception:
            pass
        sock.disconnectFromServer()
        return True
    return False


class SingleInstanceServer:
    """Lightweight QLocalServer so re-clicking CC/Spotlight toggles the existing window."""

    def __init__(self, app_id: str, on_message: Callable[[str], None]) -> None:
        self.name = f"tahoe-os-{app_id}"
        self.on_message = on_message
        self.server = QLocalServer()
        QLocalServer.removeServer(self.name)
        self.server.listen(self.name)
        self.server.newConnection.connect(self._handle_conn)

    def _handle_conn(self) -> None:
        sock = self.server.nextPendingConnection()
        if sock is None:
            return
        if sock.waitForReadyRead(200):
            msg = bytes(sock.readAll()).decode("utf-8", errors="ignore").strip()
            if msg:
                try:
                    self.on_message(msg)
                except Exception:
                    pass
        sock.disconnectFromServer()
        sock.deleteLater()

    def close(self) -> None:
        try:
            self.server.close()
            QLocalServer.removeServer(self.name)
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Zero-Smear Backing Buffer Clear + Smooth 60fps Open/Close Animations
# ---------------------------------------------------------------------------

def clear_transparent(painter: QPainter, rect: QRectF | None = None) -> None:
    """Explicitly clear transparent backing buffer so moving/updating never leaves smear trails."""
    target = rect if rect is not None else QRectF(painter.viewport())
    painter.save()
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
    painter.fillRect(target, Qt.GlobalColor.transparent)
    painter.restore()


def animate_open(widget: QWidget, duration_ms: int = 280) -> None:
    if is_offscreen():
        widget.setWindowOpacity(1.0)
        widget.show()
        return
    try:
        anim = getattr(widget, "_tahoe_fade_anim", None)
        if anim is not None:
            anim.stop()
        widget.setWindowOpacity(0.0)
        widget.show()
        anim = QPropertyAnimation(widget, b"windowOpacity", widget)
        anim.setDuration(duration_ms)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutQuint)
        widget._tahoe_fade_anim = anim  # type: ignore[attr-defined]
        anim.start()
    except Exception:
        widget.setWindowOpacity(1.0)
        widget.show()


def animate_close(widget: QWidget, duration_ms: int = 180, quit_app: bool = False) -> None:
    if is_offscreen():
        widget.close()
        return
    try:
        if getattr(widget, "_tahoe_closing", False):
            return
        widget._tahoe_closing = True  # type: ignore[attr-defined]
        anim = getattr(widget, "_tahoe_fade_anim", None)
        if anim is not None:
            anim.stop()
        anim = QPropertyAnimation(widget, b"windowOpacity", widget)
        anim.setDuration(duration_ms)
        anim.setStartValue(float(widget.windowOpacity()))
        anim.setEndValue(0.0)
        anim.setEasingCurve(QEasingCurve.Type.InCubic)
        widget._tahoe_fade_anim = anim  # type: ignore[attr-defined]

        def _done() -> None:
            widget._tahoe_closing = False  # type: ignore[attr-defined]
            if quit_app:
                from PyQt6.QtWidgets import QApplication
                app = QApplication.instance()
                if app:
                    app.quit()
                    return
            widget.close()

        anim.finished.connect(_done)
        anim.start()
    except Exception:
        widget.close()


# ---------------------------------------------------------------------------
# State, Config & Async Helpers
# ---------------------------------------------------------------------------

def clear_surface_cache() -> None:
    _SURFACE_CACHE.clear()


def _normalize_mode(val: str | None) -> str:
    if not val:
        return "light"
    return "dark" if str(val).strip().lower() == "dark" else "light"


def state_mtime_ns() -> int:
    try:
        return STATE_FILE.stat().st_mtime_ns if STATE_FILE.exists() else 0
    except Exception:
        return 0


def load_state() -> Dict:
    global _STATE_CACHE_MTIME, _STATE_CACHE_DATA
    mt = state_mtime_ns()
    if mt > 0 and mt == _STATE_CACHE_MTIME and _STATE_CACHE_DATA:
        out = dict(_STATE_CACHE_DATA)
        out["control_center_layout"] = dict(_STATE_CACHE_DATA.get("control_center_layout", DEFAULT_CONTROL_CENTER_LAYOUT))
        return out

    data = dict(DEFAULT_STATE)
    data["control_center_layout"] = dict(DEFAULT_CONTROL_CENTER_LAYOUT)
    try:
        if STATE_FILE.exists():
            raw = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                if "theme" in raw and "mode" not in raw:
                    raw["mode"] = raw["theme"]
                elif "mode" in raw and "theme" not in raw:
                    raw["theme"] = raw["mode"]
                if "icon_tint" in raw and "tint" not in raw:
                    raw["tint"] = raw["icon_tint"]
                elif "tint" in raw and "icon_tint" not in raw:
                    raw["icon_tint"] = raw["tint"]
                layout_raw = raw.pop("control_center_layout", None)
                data.update(raw)
                if isinstance(layout_raw, dict):
                    merged = dict(DEFAULT_CONTROL_CENTER_LAYOUT)
                    merged.update(layout_raw)
                    data["control_center_layout"] = merged
    except Exception:
        pass
    data["mode"] = _normalize_mode(data.get("theme") or data.get("mode"))
    data["theme"] = data["mode"]
    _STATE_CACHE_MTIME = mt
    _STATE_CACHE_DATA = dict(data)
    _STATE_CACHE_DATA["control_center_layout"] = dict(data["control_center_layout"])
    return data


def save_state(updates: Dict) -> Dict:
    global _STATE_CACHE_MTIME, _STATE_CACHE_DATA
    data = load_state()
    u = dict(updates)
    if "theme" in u:
        m = _normalize_mode(u["theme"])
        u["theme"] = m
        u["mode"] = m
    elif "mode" in u:
        m = _normalize_mode(u["mode"])
        u["mode"] = m
        u["theme"] = m
    if "icon_tint" in u:
        u["tint"] = u["icon_tint"]
    elif "tint" in u:
        u["icon_tint"] = u["tint"]
    if "control_center_layout" in u and isinstance(u["control_center_layout"], dict):
        merged = dict(data.get("control_center_layout", DEFAULT_CONTROL_CENTER_LAYOUT))
        merged.update(u["control_center_layout"])
        u["control_center_layout"] = merged
    data.update(u)
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        tmp = STATE_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        tmp.replace(STATE_FILE)
        _STATE_CACHE_MTIME = state_mtime_ns()
        _STATE_CACHE_DATA = dict(data)
    except Exception:
        pass
    return data


def get_optics(state: Dict | None = None) -> tuple[str, float, float, float, float]:
    st = state if state is not None else load_state()
    return (
        str(st.get("glass_style", "liquid")),
        round(float(st.get("refraction", 1.0)), 2),
        round(float(st.get("dispersion", 0.5)), 2),
        round(float(st.get("clarity", 0.85)), 2),
        round(float(st.get("specular", 1.0)), 2),
    )


def current_mode(mode: str | None = None) -> str:
    return _normalize_mode(mode or load_state().get("theme", "light"))


def run_cmd(cmd: list[str], timeout: float = 2.0) -> str:
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
        return (res.stdout or "").strip()
    except Exception:
        return ""


def run_cmd_async(cmd: list[str], timeout: float = 3.0, on_done: Callable[[str], None] | None = None) -> None:
    def _worker() -> None:
        out = run_cmd(cmd, timeout=timeout)
        if on_done:
            try:
                on_done(out)
            except Exception:
                pass
    threading.Thread(target=_worker, daemon=True).start()


def launch_detached(cmd: list[str]) -> None:
    try:
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except Exception:
        pass


def palette(mode: str | None = None) -> Dict[str, str]:
    m = current_mode(mode)
    if m == "dark":
        return {
            "mode": "dark",
            "glass_bg": "rgba(18, 28, 48, 192)",
            "glass_card": "rgba(255, 255, 255, 24)",
            "glass_card_hover": "rgba(255, 255, 255, 42)",
            "glass_border": "rgba(255, 255, 255, 86)",
            "glass_inner": "rgba(255, 255, 255, 40)",
            "text": "#F5F8FF",
            "text_muted": "rgba(232, 240, 255, 190)",
            "accent": "#0A84FF",
            "accent_soft": "rgba(10, 132, 255, 232)",
            "input_bg": "rgba(255, 255, 255, 26)",
            "pill_off": "rgba(255, 255, 255, 30)",
            "pill_on": "#0A84FF",
            "pill_on_text": "#FFFFFF",
            "slider_track": "rgba(255, 255, 255, 46)",
            "danger": "#FF453A",
            "drawer_bg": "rgba(24, 38, 66, 200)",
        }
    return {
        "mode": "light",
        "glass_bg": "rgba(232, 244, 255, 210)",
        "glass_card": "rgba(255, 255, 255, 134)",
        "glass_card_hover": "rgba(255, 255, 255, 186)",
        "glass_border": "rgba(255, 255, 255, 215)",
        "glass_inner": "rgba(255, 255, 255, 165)",
        "text": "#0F172A",
        "text_muted": "rgba(15, 23, 42, 168)",
        "accent": "#007AFF",
        "accent_soft": "rgba(0, 122, 255, 236)",
        "input_bg": "rgba(255, 255, 255, 182)",
        "pill_off": "rgba(255, 255, 255, 128)",
        "pill_on": "#007AFF",
        "pill_on_text": "#FFFFFF",
        "slider_track": "rgba(15, 23, 42, 34)",
        "danger": "#FF3B30",
        "drawer_bg": "rgba(164, 204, 238, 198)",
    }


def font_family() -> str:
    return "Inter"


def ui_font(size: int = 10, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    f = QFont(font_family(), size)
    f.setStyleHint(QFont.StyleHint.SansSerif)
    f.setWeight(weight)
    return f


def base_qss(mode: str | None = None) -> str:
    p = palette(mode)
    return f"""
    QWidget {{
        font-family: "Inter", "SF Pro Display", "Noto Sans", "Segoe UI", sans-serif;
        color: {p['text']};
        font-size: 13px;
    }}
    QFrame#GlassRoot {{
        background-color: {p['glass_bg']};
        border: 1.5px solid {p['glass_border']};
        border-radius: 24px;
    }}
    QFrame#GlassCard {{
        background-color: {p['glass_card']};
        border: 1px solid {p['glass_inner']};
        border-radius: 18px;
    }}
    QFrame#GlassCard:hover {{
        background-color: {p['glass_card_hover']};
    }}
    QPushButton#PillBtn {{
        background-color: {p['pill_off']};
        border: 1px solid {p['glass_inner']};
        border-radius: 18px;
        padding: 7px 14px;
        font-weight: 600;
        color: {p['text']};
    }}
    QPushButton#PillBtn:hover {{
        background-color: {p['glass_card_hover']};
    }}
    QPushButton#PillBtn[active="true"] {{
        background-color: {p['pill_on']};
        border: 1px solid rgba(255, 255, 255, 165);
        color: {p['pill_on_text']};
    }}
    QPushButton#CircleBtn {{
        background-color: {p['pill_off']};
        border: 1px solid {p['glass_inner']};
        border-radius: 20px;
        font-size: 14px;
        font-weight: 600;
        color: {p['text']};
    }}
    QPushButton#CircleBtn:hover {{
        background-color: {p['glass_card_hover']};
    }}
    QPushButton#CircleBtn[active="true"] {{
        background-color: {p['pill_on']};
        border: 1px solid rgba(255, 255, 255, 175);
        color: {p['pill_on_text']};
    }}
    QLineEdit, QTextEdit {{
        background-color: {p['input_bg']};
        border: 1px solid {p['glass_border']};
        border-radius: 16px;
        padding: 8px 12px;
        color: {p['text']};
        selection-background-color: {p['accent']};
        selection-color: white;
    }}
    QSlider::groove:horizontal {{
        height: 8px;
        border-radius: 4px;
        background: {p['slider_track']};
    }}
    QSlider::sub-page:horizontal {{
        height: 8px;
        border-radius: 4px;
        background: {p['accent_soft']};
    }}
    QSlider::handle:horizontal {{
        width: 20px;
        height: 14px;
        margin: -3px 0;
        border-radius: 7px;
        background: #FFFFFF;
        border: 1px solid rgba(0, 0, 0, 26);
    }}
    QScrollBar:vertical {{
        width: 6px;
        background: transparent;
        margin: 4px 0;
    }}
    QScrollBar::handle:vertical {{
        background: rgba(100, 120, 150, 105);
        border-radius: 3px;
        min-height: 24px;
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}
    QListWidget {{
        background: transparent;
        border: none;
        outline: none;
    }}
    QListWidget::item {{
        padding: 8px 12px;
        border-radius: 12px;
        margin: 2px 0;
    }}
    QListWidget::item:selected {{
        background-color: {p['accent_soft']};
        color: #FFFFFF;
    }}
    QListWidget::item:hover:!selected {{
        background-color: {p['glass_card_hover']};
    }}
    QToolTip {{
        background-color: rgba(24, 38, 62, 236);
        color: #FFFFFF;
        border: 1px solid rgba(255, 255, 255, 118);
        border-radius: 8px;
        padding: 4px 8px;
        font-size: 11px;
    }}
    """


def apply_shadow(widget: QWidget, blur: int = 34, y: int = 12, alpha: int = 75) -> None:
    _ = (widget, blur, y, alpha)


def apply_overlay_flags(widget: QWidget, layer: str = "top", accepts_focus: bool = True) -> None:
    """Apply clean Wayland-safe frameless translucent flags (NO WA_NoSystemBackground smear bug!)."""
    flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
    if layer == "bottom":
        flags |= Qt.WindowType.WindowStaysOnBottomHint
    elif layer in ("top", "popup"):
        flags |= Qt.WindowType.WindowStaysOnTopHint
    if not accepts_focus:
        flags |= Qt.WindowType.WindowDoesNotAcceptFocus
    widget.setWindowFlags(flags)
    widget.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
    # Explicitly keep WA_NoSystemBackground FALSE so Qt clears transparent backing buffer each frame!
    widget.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, False)


def set_prop(widget: QWidget, name: str, value) -> None:
    widget.setProperty(name, value)
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


def is_offscreen() -> bool:
    return os.environ.get("QT_QPA_PLATFORM", "").lower() in ("offscreen", "minimal")


def ensure_overlay_platform() -> None:
    """v8: Run NATIVE Wayland first so KWindowEffects live blur & LayerShellQt work natively!

    Does NOT force XWayland (xcb) on Wayland sessions. Preserves explicit QT_QPA_PLATFORM.
    """
    return


def is_vm_env() -> bool:
    if os.environ.get("TAHOE_IS_VM") == "1":
        return True
    try:
        for p in ("/sys/class/dmi/id/sys_vendor", "/sys/class/dmi/id/product_name"):
            if Path(p).is_file():
                txt = Path(p).read_text(encoding="utf-8", errors="ignore").lower()
                if any(k in txt for k in ("innotek", "virtualbox", "oracle", "vmware", "qemu", "kvm", "bochs")):
                    return True
    except Exception:
        pass
    return False


def set_interactive_cursor(widget: QWidget) -> None:
    if is_vm_env() or os.environ.get("QT_QPA_PLATFORM", "").lower() == "xcb":
        widget.setCursor(QCursor(Qt.CursorShape.ArrowCursor))
    else:
        widget.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))


def get_screen_bounds(widget: QWidget | None = None) -> tuple[int, int, int, int]:
    """Pure non-blocking Qt screen bounds (ZERO xrandr subprocess calls!)."""
    screen = None
    try:
        screen = QGuiApplication.screenAt(QCursor.pos())
    except Exception:
        pass
    if screen is None and widget is not None:
        try:
            screen = widget.screen()
        except Exception:
            pass
    if screen is None:
        screen = QGuiApplication.primaryScreen()

    if screen is not None:
        geo = screen.availableGeometry()
        if 320 <= geo.width() <= 7680 and 240 <= geo.height() <= 4320:
            return geo.left(), geo.top(), geo.width(), geo.height()
        full = screen.geometry()
        if 320 <= full.width() <= 7680 and 240 <= full.height() <= 4320:
            return full.left(), full.top(), full.width(), full.height()
    return 0, 0, 1280, 800


def get_full_screen_size(widget: QWidget | None = None) -> tuple[int, int, int, int]:
    return get_screen_bounds(widget)


def widget_screen_origin(widget: QWidget) -> tuple[int, int]:
    return 0, 0


def place_window(
    widget: QWidget,
    anchor: str,
    margin_x: int = 16,
    margin_y: int = 12,
    top_bar_min: int = 42,
) -> tuple[int, int]:
    left, top, sw, sh = get_screen_bounds(widget)
    eff_top = max(top + margin_y, top_bar_min)
    w = max(1, widget.width())
    h = max(1, widget.height())

    if anchor == "top_left":
        x, y = left + margin_x, eff_top
    elif anchor == "top_right":
        x, y = left + sw - w - margin_x, eff_top
    elif anchor == "top_center":
        x, y = left + (sw - w) // 2, max(top + 8, margin_y)
    elif anchor == "upper_center":
        x, y = left + (sw - w) // 2, max(eff_top, top + int(sh * 0.14))
    elif anchor == "game_hud":
        x, y = left + sw - w - margin_x, max(eff_top + 16, top + 56)
    else:
        x, y = left + (sw - w) // 2, top + (sh - h) // 2

    x = max(left, min(x, left + max(0, sw - w)))
    y = max(top, min(y, top + max(0, sh - h)))
    widget.move(int(x), int(y))
    return int(x), int(y)


def skip_taskbar(widget: QWidget) -> None:
    if is_offscreen() or os.environ.get("QT_QPA_PLATFORM", "").lower() != "xcb":
        return
    try:
        wid = int(widget.winId())
        if wid > 0:
            run_cmd_async(["wmctrl", "-i", "-r", hex(wid), "-b", "add,skip_taskbar,skip_pager"], timeout=1.5)
    except Exception:
        pass


# ===========================================================================
# v8 True Translucent Liquid Glass Surface Painter
# ZERO fake opaque wallpaper stickers! Real live compositor blur happens
# underneath via KWindowEffects::enableBlurBehind!
# ===========================================================================

def clear_scrim_colors(mode: str | None = None, hovered: bool = False, active_tint: bool = False) -> tuple[QColor, QColor]:
    """Luminous crystal Liquid Glass tint for v9.0 (paired with kwin-effects-glass real GLSL refraction!).

    NO heavy matte dark-slate wash — crisp whisper-clear glass over desktop & vivid adaptive sheen.
    """
    m = current_mode(mode)
    bump = 18 if hovered else 0
    if m == "dark":
        if active_tint:
            return QColor(36, 98, 178, 72 + bump), QColor(18, 62, 134, 84 + bump)
        return QColor(28, 38, 56, 56 + bump), QColor(18, 26, 42, 68 + bump)
    if active_tint:
        return QColor(255, 255, 255, 62 + bump), QColor(216, 238, 255, 44 + bump)
    return QColor(255, 255, 255, 38 + bump), QColor(224, 240, 255, 26 + bump)


def draw_hover_glint(p: QPainter, rect: QRectF, radius: float, rel_x: float = 0.5, rel_y: float = 0.25, alpha: int = 48) -> None:
    p.save()
    clip = QPainterPath()
    clip.addRoundedRect(rect, radius, radius)
    p.setClipPath(clip)
    cx = rect.left() + rect.width() * max(0.0, min(1.0, rel_x))
    cy = rect.top() + rect.height() * max(0.0, min(1.0, rel_y))
    rad = max(rect.width(), rect.height()) * 0.72
    g = QRadialGradient(QPointF(cx, cy), rad)
    g.setColorAt(0.0, QColor(255, 255, 255, alpha))
    g.setColorAt(0.45, QColor(220, 240, 255, int(alpha * 0.35)))
    g.setColorAt(1.0, QColor(255, 255, 255, 0))
    p.fillRect(rect, g)
    p.restore()


def render_glass_pixmap(
    w: int,
    h: int,
    radius: float = 24.0,
    top_color: QColor | None = None,
    bottom_color: QColor | None = None,
    border_top: QColor | None = None,
    border_bottom: QColor | None = None,
    sheen_alpha: int = 38,
    shadow_pad: int = 0,
    shadow_alpha: int = 42,
    dpr: float = 1.0,
    *,
    widget: QWidget | None = None,
    screen_pos: tuple[int, int] | None = None,
    variant: str = "clear",
    optical: bool = True,
    mode: str | None = None,
) -> QPixmap:
    """Render a TRUE semi-transparent Liquid Glass overlay surface (cached, <0.2ms, zero smear!).

    Real background blur (Konsole, Firefox, Wallpaper) is provided LIVE by KWin compositor
    via `enable_blur_behind()` / `enable_blur_rects()`!
    """
    _ = (widget, screen_pos, optical, mode)
    tc = top_color or QColor(255, 255, 255, 38 if variant == "clear" else 192)
    bc = bottom_color or QColor(225, 240, 255, 24 if variant == "clear" else 172)
    bt = border_top or QColor(255, 255, 255, 224)
    bb = border_bottom or QColor(255, 255, 255, 118)

    key = (
        w, h, round(radius, 1),
        tc.rgba(), bc.rgba(), bt.rgba(), bb.rgba(),
        sheen_alpha, shadow_pad, shadow_alpha, round(dpr, 2), variant,
    )
    cached = _SURFACE_CACHE.get(key)
    if cached is not None:
        return cached

    # Evict only oldest entry instead of nuking the entire cache (prevents freeze spikes!)
    if len(_SURFACE_CACHE) >= _CACHE_MAX_ENTRIES:
        try:
            _SURFACE_CACHE.pop(next(iter(_SURFACE_CACHE)))
        except Exception:
            _SURFACE_CACHE.clear()

    total_w = max(1, int(round((w + shadow_pad * 2) * dpr)))
    total_h = max(1, int(round((h + shadow_pad * 2) * dpr)))
    pm = QPixmap(total_w, total_h)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)

    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

    rect = QRectF(shadow_pad + 0.75, shadow_pad + 0.75, max(1.0, w - 1.5), max(1.0, h - 1.5))
    r = min(radius, rect.width() / 2.0, rect.height() / 2.0)

    # Soft physical contact drop shadow baked around the glass rim
    if shadow_pad > 0 and shadow_alpha > 0:
        steps = min(5, max(2, shadow_pad // 2))
        for i in range(steps, 0, -1):
            frac = i / steps
            spread = shadow_pad * frac * 0.68
            y_off = shadow_pad * frac * 0.28
            alpha = int(shadow_alpha * ((1.0 - frac * 0.78) ** 1.5) / steps * 2.0)
            sr = rect.adjusted(-spread, -spread + y_off, spread, spread + y_off)
            sp = QPainterPath()
            sp.addRoundedRect(sr, r + spread * 0.65, r + spread * 0.65)
            p.fillPath(sp, QColor(4, 20, 52, max(2, min(68, alpha))))

    path = QPainterPath()
    path.addRoundedRect(rect, r, r)

    # TRUE semi-transparent tint fill (never opaque blue sticker!)
    grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
    grad.setColorAt(0.0, tc)
    grad.setColorAt(1.0, bc)
    p.fillPath(path, grad)

    # Delicate upper-left specular liquid sheen + inner prism hairline
    p.save()
    p.setClipPath(path)
    if sheen_alpha > 0:
        sheen = QLinearGradient(rect.topLeft(), QPointF(rect.left(), rect.top() + rect.height() * 0.45))
        sheen.setColorAt(0.0, QColor(255, 255, 255, sheen_alpha))
        sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.fillRect(rect, sheen)
    # Subtle chromatic cyan/violet inner bevel hairline along rim
    pg = QLinearGradient(rect.topLeft(), rect.bottomRight())
    pg.setColorAt(0.0, QColor(186, 232, 255, 88))
    pg.setColorAt(0.5, QColor(255, 255, 255, 18))
    pg.setColorAt(1.0, QColor(216, 198, 255, 76))
    p.setPen(QPen(QBrush(pg), 1.0))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(rect.adjusted(1.25, 1.25, -1.25, -1.25), max(0.0, r - 1.25), max(0.0, r - 1.25))
    p.restore()

    # Dual-lobe directional specular Fresnel rim (-45° bright catchlight + +135° bounce)
    bgrad = QLinearGradient(rect.topLeft(), rect.bottomRight())
    bgrad.setColorAt(0.0, bt)
    bgrad.setColorAt(0.42, QColor(bt.red(), bt.green(), bt.blue(), 42))
    bgrad.setColorAt(0.58, QColor(bb.red(), bb.green(), bb.blue(), 36))
    bgrad.setColorAt(1.0, bb)
    p.setPen(QPen(QBrush(bgrad), 1.3))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(path)

    p.end()
    _SURFACE_CACHE[key] = pm
    return pm


def draw_rounded_pixmap(p: QPainter, target: QRectF, pix: QPixmap, radius: float) -> None:
    if pix.isNull():
        return
    p.save()
    clip = QPainterPath()
    clip.addRoundedRect(target, radius, radius)
    p.setClipPath(clip)
    scaled = pix.scaled(
        int(max(1, target.width())),
        int(max(1, target.height())),
        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
        Qt.TransformationMode.SmoothTransformation,
    )
    sx = (scaled.width() - target.width()) / 2.0
    sy = (scaled.height() - target.height()) / 2.0
    p.drawPixmap(target.topLeft() - QPointF(sx, sy), scaled)
    p.restore()


# ---------------------------------------------------------------------------
# Crisp Painted Vector Glyphs (ZERO font/glyph-missing tofu issues!)
# ---------------------------------------------------------------------------

def draw_glyph(p: QPainter, kind: str, rect: QRectF, color: QColor, stroke: float = 1.9) -> None:
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    cx, cy = rect.center().x(), rect.center().y()
    s = min(rect.width(), rect.height())
    u = s / 24.0
    pen = QPen(color, max(1.0, stroke * u), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    if kind == "wifi":
        for r_u, start, span in [(8.5, 45, 90), (5.5, 45, 90), (2.6, 45, 90)]:
            r = r_u * u
            p.drawArc(QRectF(cx - r, cy + 4.5 * u - r, r * 2, r * 2), start * 16, span * 16)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawEllipse(QPointF(cx, cy + 5.2 * u), 1.65 * u, 1.65 * u)
    elif kind == "bluetooth":
        path = QPainterPath()
        path.moveTo(cx - 3.6 * u, cy - 3.8 * u)
        path.lineTo(cx + 4.0 * u, cy + 3.6 * u)
        path.lineTo(cx, cy + 7.5 * u)
        path.lineTo(cx, cy - 7.5 * u)
        path.lineTo(cx + 4.0 * u, cy - 3.6 * u)
        path.lineTo(cx - 3.6 * u, cy + 3.8 * u)
        p.drawPath(path)
    elif kind == "airdrop":
        for r_u in (7.5, 4.9, 2.3):
            r = r_u * u
            p.drawArc(QRectF(cx - r, cy - r, r * 2, r * 2), -42 * 16, 264 * 16)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawEllipse(QPointF(cx, cy + 1.0 * u), 1.35 * u, 1.35 * u)
    elif kind == "focus_person":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawEllipse(QPointF(cx, cy - 3.2 * u), 3.0 * u, 3.0 * u)
        body = QPainterPath()
        body.moveTo(cx - 5.5 * u, cy + 6.4 * u)
        body.quadTo(cx - 5.0 * u, cy + 0.8 * u, cx, cy + 0.8 * u)
        body.quadTo(cx + 5.0 * u, cy + 0.8 * u, cx + 5.5 * u, cy + 6.4 * u)
        body.closeSubpath()
        p.drawPath(body)
    elif kind == "moon":
        outer = QPainterPath()
        outer.addEllipse(QPointF(cx, cy), 6.8 * u, 6.8 * u)
        cut = QPainterPath()
        cut.addEllipse(QPointF(cx + 3.2 * u, cy - 2.6 * u), 5.6 * u, 5.6 * u)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawPath(outer.subtracted(cut))
    elif kind == "sun":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawEllipse(QPointF(cx, cy), 4.4 * u, 4.4 * u)
        p.setPen(pen)
        for i in range(8):
            ang = i * math.pi / 4.0
            p.drawLine(
                QPointF(cx + math.cos(ang) * 6.5 * u, cy + math.sin(ang) * 6.5 * u),
                QPointF(cx + math.cos(ang) * 8.6 * u, cy + math.sin(ang) * 8.6 * u),
            )
    elif kind == "sun_filled":
        p.setPen(Qt.PenStyle.NoPen)
        g = QRadialGradient(QPointF(cx - 1.5 * u, cy - 1.5 * u), 7.5 * u)
        g.setColorAt(0.0, QColor("#FFF275"))
        g.setColorAt(0.7, QColor("#FFD60A"))
        g.setColorAt(1.0, QColor("#FF9F0A"))
        p.setBrush(g)
        p.drawEllipse(QPointF(cx, cy), 6.2 * u, 6.2 * u)
    elif kind == "wind":
        p.drawLine(QPointF(cx - 6.8 * u, cy - 2.2 * u), QPointF(cx + 4.0 * u, cy - 2.2 * u))
        p.drawArc(QRectF(cx + 1.8 * u, cy - 6.2 * u, 4.2 * u, 4.0 * u), -90 * 16, 210 * 16)
        p.drawLine(QPointF(cx - 6.8 * u, cy + 1.6 * u), QPointF(cx + 6.0 * u, cy + 1.6 * u))
        p.drawLine(QPointF(cx - 4.2 * u, cy + 5.2 * u), QPointF(cx + 2.6 * u, cy + 5.2 * u))
        p.drawArc(QRectF(cx + 0.8 * u, cy + 5.2 * u, 3.6 * u, 3.4 * u), -110 * 16, 200 * 16)
    elif kind == "cloud":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawEllipse(QPointF(cx - 3.6 * u, cy + 1.0 * u), 3.6 * u, 3.2 * u)
        p.drawEllipse(QPointF(cx + 0.2 * u, cy - 1.8 * u), 4.6 * u, 4.2 * u)
        p.drawEllipse(QPointF(cx + 4.0 * u, cy + 1.2 * u), 3.3 * u, 2.9 * u)
        p.drawRoundedRect(QRectF(cx - 6.8 * u, cy + 0.6 * u, 13.8 * u, 3.8 * u), 2.0 * u, 2.0 * u)
    elif kind == "rain":
        draw_glyph(p, "cloud", rect.adjusted(0, -2.2 * u, 0, -2.2 * u), color, stroke)
        p.setPen(pen)
        for dx in (-3.2, 0.2, 3.4):
            p.drawLine(QPointF(cx + dx * u, cy + 4.5 * u), QPointF(cx + (dx - 1.0) * u, cy + 7.2 * u))
    elif kind == "stage_manager":
        for dy in (-4.4, 0.0, 4.4):
            p.drawRoundedRect(QRectF(cx - 7.6 * u, cy + dy * u - 1.3 * u, 3.0 * u, 2.6 * u), 0.9 * u, 0.9 * u)
        p.drawRoundedRect(QRectF(cx - 2.4 * u, cy - 5.8 * u, 9.8 * u, 11.6 * u), 2.2 * u, 2.2 * u)
    elif kind == "mirroring":
        p.drawRoundedRect(QRectF(cx - 7.2 * u, cy - 5.6 * u, 10.6 * u, 8.2 * u), 1.8 * u, 1.8 * u)
        p.drawRoundedRect(QRectF(cx - 2.8 * u, cy - 2.0 * u, 10.0 * u, 7.6 * u), 1.8 * u, 1.8 * u)
    elif kind == "prev":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        for ox in (-5.0, 0.8):
            tri = QPainterPath()
            tri.moveTo(cx + ox * u, cy)
            tri.lineTo(cx + (ox + 5.6) * u, cy - 4.2 * u)
            tri.lineTo(cx + (ox + 5.6) * u, cy + 4.2 * u)
            tri.closeSubpath()
            p.drawPath(tri)
    elif kind == "next":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        for ox in (-5.6, 0.2):
            tri = QPainterPath()
            tri.moveTo(cx + (ox + 5.6) * u, cy)
            tri.lineTo(cx + ox * u, cy - 4.2 * u)
            tri.lineTo(cx + ox * u, cy + 4.2 * u)
            tri.closeSubpath()
            p.drawPath(tri)
    elif kind == "play":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        tri = QPainterPath()
        tri.moveTo(cx - 3.8 * u, cy - 5.8 * u)
        tri.lineTo(cx + 6.0 * u, cy)
        tri.lineTo(cx - 3.8 * u, cy + 5.8 * u)
        tri.closeSubpath()
        p.drawPath(tri)
    elif kind == "pause":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawRoundedRect(QRectF(cx - 4.6 * u, cy - 5.4 * u, 3.2 * u, 10.8 * u), 1.1 * u, 1.1 * u)
        p.drawRoundedRect(QRectF(cx + 1.4 * u, cy - 5.4 * u, 3.2 * u, 10.8 * u), 1.1 * u, 1.1 * u)
    elif kind == "speaker_low":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        sp = QPainterPath()
        sp.moveTo(cx - 3.6 * u, cy - 2.6 * u)
        sp.lineTo(cx - 1.2 * u, cy - 2.6 * u)
        sp.lineTo(cx + 2.4 * u, cy - 5.8 * u)
        sp.lineTo(cx + 2.4 * u, cy + 5.8 * u)
        sp.lineTo(cx - 1.2 * u, cy + 2.6 * u)
        sp.lineTo(cx - 3.6 * u, cy + 2.6 * u)
        sp.closeSubpath()
        p.drawPath(sp)
    elif kind == "speaker_high":
        draw_glyph(p, "speaker_low", rect.adjusted(-2 * u, 0, -2 * u, 0), color, stroke)
        p.setPen(pen)
        p.drawArc(QRectF(cx - 0.5 * u, cy - 3.2 * u, 4.4 * u, 6.4 * u), -52 * 16, 104 * 16)
        p.drawArc(QRectF(cx - 1.8 * u, cy - 5.6 * u, 8.2 * u, 11.2 * u), -52 * 16, 104 * 16)
    elif kind == "airplay":
        p.drawArc(QRectF(cx - 7.0 * u, cy - 5.6 * u, 14.0 * u, 11.2 * u), -52 * 16, 284 * 16)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        tri = QPainterPath()
        tri.moveTo(cx, cy + 1.2 * u)
        tri.lineTo(cx - 4.4 * u, cy + 6.4 * u)
        tri.lineTo(cx + 4.4 * u, cy + 6.4 * u)
        tri.closeSubpath()
        p.drawPath(tri)
    elif kind == "contrast":
        p.drawEllipse(QPointF(cx, cy), 6.8 * u, 6.8 * u)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawPie(QRectF(cx - 6.8 * u, cy - 6.8 * u, 13.6 * u, 13.6 * u), 90 * 16, 180 * 16)
    elif kind == "calculator":
        p.drawRoundedRect(QRectF(cx - 5.8 * u, cy - 7.2 * u, 11.6 * u, 14.4 * u), 2.4 * u, 2.4 * u)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawRoundedRect(QRectF(cx - 3.6 * u, cy - 5.0 * u, 7.2 * u, 3.0 * u), 1.0 * u, 1.0 * u)
        for ry in (0.4, 3.4):
            for rx in (-2.5, 0.0, 2.5):
                p.drawEllipse(QPointF(cx + rx * u, cy + ry * u), 0.9 * u, 0.9 * u)
    elif kind == "timer":
        p.drawEllipse(QPointF(cx, cy + 1.0 * u), 6.2 * u, 6.2 * u)
        p.drawLine(QPointF(cx - 2.2 * u, cy - 7.2 * u), QPointF(cx + 2.2 * u, cy - 7.2 * u))
        p.drawLine(QPointF(cx, cy - 7.2 * u), QPointF(cx, cy - 5.2 * u))
        p.drawLine(QPointF(cx, cy + 1.0 * u), QPointF(cx + 2.8 * u, cy - 1.6 * u))
    elif kind == "capture":
        o, ln = 6.6 * u, 3.2 * u
        for sx_d in (-1, 1):
            for sy_d in (-1, 1):
                px, py = cx + sx_d * o, cy + sy_d * o
                p.drawLine(QPointF(px, py), QPointF(px - sx_d * ln, py))
                p.drawLine(QPointF(px, py), QPointF(px, py - sy_d * ln))
        p.drawEllipse(QPointF(cx, cy), 2.9 * u, 2.9 * u)
    elif kind == "camera":
        p.drawRoundedRect(QRectF(cx - 7.6 * u, cy - 4.4 * u, 15.2 * u, 10.6 * u), 2.4 * u, 2.4 * u)
        p.drawLine(QPointF(cx - 3.0 * u, cy - 4.4 * u), QPointF(cx - 1.8 * u, cy - 6.8 * u))
        p.drawLine(QPointF(cx - 1.8 * u, cy - 6.8 * u), QPointF(cx + 1.8 * u, cy - 6.8 * u))
        p.drawLine(QPointF(cx + 1.8 * u, cy - 6.8 * u), QPointF(cx + 3.0 * u, cy - 4.4 * u))
        p.drawEllipse(QPointF(cx, cy + 1.0 * u), 3.0 * u, 3.0 * u)
    elif kind == "waveform":
        for i, h_u in enumerate([2.6, 5.4, 7.6, 4.4, 2.4]):
            x = cx + (i - 2) * 3.2 * u
            p.drawLine(QPointF(x, cy - h_u * u), QPointF(x, cy + h_u * u))
    elif kind == "ai_knot":
        pen.setWidthF(max(1.3, 1.85 * u))
        p.setPen(pen)
        for i in range(6):
            p.save()
            p.translate(cx, cy)
            p.rotate(i * 60.0)
            path = QPainterPath()
            path.moveTo(0, -1.8 * u)
            path.cubicTo(4.2 * u, -2.0 * u, 5.6 * u, -6.2 * u, 0.8 * u, -7.2 * u)
            path.cubicTo(-2.6 * u, -7.6 * u, -4.4 * u, -4.2 * u, -2.2 * u, -1.2 * u)
            p.drawPath(path)
            p.restore()
    elif kind == "search":
        p.drawEllipse(QPointF(cx - 1.5 * u, cy - 1.5 * u), 5.6 * u, 5.6 * u)
        p.drawLine(QPointF(cx + 2.6 * u, cy + 2.6 * u), QPointF(cx + 7.2 * u, cy + 7.2 * u))
    elif kind == "apps":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        for r_i in (-4.4, 0.0, 4.4):
            for c_i in (-4.4, 0.0, 4.4):
                p.drawEllipse(QPointF(cx + c_i * u, cy + r_i * u), 1.45 * u, 1.45 * u)
    elif kind == "folder":
        f = QPainterPath()
        f.moveTo(cx - 7.4 * u, cy - 3.6 * u)
        f.lineTo(cx - 7.4 * u, cy - 5.2 * u)
        f.quadTo(cx - 7.4 * u, cy - 6.6 * u, cx - 5.8 * u, cy - 6.6 * u)
        f.lineTo(cx - 1.8 * u, cy - 6.6 * u)
        f.lineTo(cx - 0.2 * u, cy - 4.4 * u)
        f.lineTo(cx + 5.8 * u, cy - 4.4 * u)
        f.quadTo(cx + 7.4 * u, cy - 4.4 * u, cx + 7.4 * u, cy - 2.8 * u)
        f.lineTo(cx + 7.4 * u, cy + 5.0 * u)
        f.quadTo(cx + 7.4 * u, cy + 6.6 * u, cx + 5.8 * u, cy + 6.6 * u)
        f.lineTo(cx - 5.8 * u, cy + 6.6 * u)
        f.quadTo(cx - 7.4 * u, cy + 6.6 * u, cx - 7.4 * u, cy + 5.0 * u)
        f.closeSubpath()
        p.drawPath(f)
    elif kind == "actions":
        p.drawPolygon(QPolygonF([
            QPointF(cx, cy - 6.6 * u), QPointF(cx + 7.0 * u, cy - 2.6 * u),
            QPointF(cx, cy + 1.2 * u), QPointF(cx - 7.0 * u, cy - 2.6 * u),
        ]))
        p.drawLine(QPointF(cx - 7.0 * u, cy + 1.6 * u), QPointF(cx, cy + 5.4 * u))
        p.drawLine(QPointF(cx + 7.0 * u, cy + 1.6 * u), QPointF(cx, cy + 5.4 * u))
    elif kind == "clipboard":
        p.drawRoundedRect(QRectF(cx - 5.4 * u, cy - 5.2 * u, 10.8 * u, 12.6 * u), 2.0 * u, 2.0 * u)
        p.drawRoundedRect(QRectF(cx - 2.6 * u, cy - 7.0 * u, 5.2 * u, 3.0 * u), 1.0 * u, 1.0 * u)
        p.drawLine(QPointF(cx - 2.8 * u, cy - 0.5 * u), QPointF(cx + 2.8 * u, cy - 0.5 * u))
        p.drawLine(QPointF(cx - 2.8 * u, cy + 3.0 * u), QPointF(cx + 2.0 * u, cy + 3.0 * u))
    elif kind == "minus":
        p.drawLine(QPointF(cx - 4.4 * u, cy), QPointF(cx + 4.4 * u, cy))
    elif kind == "plus":
        p.drawLine(QPointF(cx - 4.4 * u, cy), QPointF(cx + 4.4 * u, cy))
        p.drawLine(QPointF(cx, cy - 4.4 * u), QPointF(cx, cy + 4.4 * u))
    elif kind == "note":
        p.drawRoundedRect(QRectF(cx - 6.0 * u, cy - 6.4 * u, 12.0 * u, 12.8 * u), 2.2 * u, 2.2 * u)
        p.drawLine(QPointF(cx - 3.0 * u, cy - 2.2 * u), QPointF(cx + 3.0 * u, cy - 2.2 * u))
        p.drawLine(QPointF(cx - 3.0 * u, cy + 1.2 * u), QPointF(cx + 1.6 * u, cy + 1.2 * u))
    elif kind == "bulb":
        p.drawEllipse(QPointF(cx, cy - 1.8 * u), 4.8 * u, 4.8 * u)
        p.drawLine(QPointF(cx - 2.2 * u, cy + 4.6 * u), QPointF(cx + 2.2 * u, cy + 4.6 * u))
        p.drawLine(QPointF(cx - 1.6 * u, cy + 6.8 * u), QPointF(cx + 1.6 * u, cy + 6.8 * u))
    elif kind == "video":
        p.drawRoundedRect(QRectF(cx - 7.4 * u, cy - 4.6 * u, 10.6 * u, 9.2 * u), 2.2 * u, 2.2 * u)
        p.drawPolygon(QPolygonF([
            QPointF(cx + 3.4 * u, cy - 1.6 * u), QPointF(cx + 7.6 * u, cy - 4.0 * u),
            QPointF(cx + 7.6 * u, cy + 4.0 * u), QPointF(cx + 3.4 * u, cy + 1.6 * u),
        ]))
    elif kind == "mic":
        p.drawRoundedRect(QRectF(cx - 2.8 * u, cy - 6.6 * u, 5.6 * u, 8.6 * u), 2.8 * u, 2.8 * u)
        p.drawArc(QRectF(cx - 5.2 * u, cy - 2.2 * u, 10.4 * u, 7.6 * u), 180 * 16, 180 * 16)
        p.drawLine(QPointF(cx, cy + 5.4 * u), QPointF(cx, cy + 7.8 * u))
    elif kind == "screen":
        p.drawRoundedRect(QRectF(cx - 7.2 * u, cy - 5.4 * u, 14.4 * u, 9.8 * u), 2.0 * u, 2.0 * u)
        p.drawLine(QPointF(cx - 3.0 * u, cy + 6.6 * u), QPointF(cx + 3.0 * u, cy + 6.6 * u))
    elif kind == "music_shazam":
        p.drawArc(QRectF(cx - 4.8 * u, cy - 5.6 * u, 7.4 * u, 7.4 * u), 45 * 16, 190 * 16)
        p.drawArc(QRectF(cx - 2.6 * u, cy - 1.8 * u, 7.4 * u, 7.4 * u), -135 * 16, 190 * 16)
    elif kind == "alarm":
        p.drawEllipse(QPointF(cx, cy + 0.8 * u), 5.6 * u, 5.6 * u)
        p.drawLine(QPointF(cx, cy - 2.2 * u), QPointF(cx, cy + 1.0 * u))
        p.drawLine(QPointF(cx, cy + 1.0 * u), QPointF(cx + 2.4 * u, cy + 2.4 * u))
        p.drawLine(QPointF(cx - 5.8 * u, cy - 5.0 * u), QPointF(cx - 3.4 * u, cy - 6.8 * u))
        p.drawLine(QPointF(cx + 5.8 * u, cy - 5.0 * u), QPointF(cx + 3.4 * u, cy - 6.8 * u))
    elif kind == "send":
        p.drawPolygon(QPolygonF([
            QPointF(cx - 6.4 * u, cy - 0.6 * u), QPointF(cx + 6.8 * u, cy - 6.2 * u),
            QPointF(cx + 1.0 * u, cy + 6.8 * u), QPointF(cx - 0.8 * u, cy + 1.2 * u),
        ]))
    elif kind == "photo":
        p.drawRoundedRect(QRectF(cx - 6.6 * u, cy - 5.2 * u, 13.2 * u, 10.4 * u), 2.0 * u, 2.0 * u)
        p.drawEllipse(QPointF(cx - 2.8 * u, cy - 1.8 * u), 1.4 * u, 1.4 * u)
        p.drawLine(QPointF(cx - 5.4 * u, cy + 4.0 * u), QPointF(cx - 1.0 * u, cy - 0.2 * u))
        p.drawLine(QPointF(cx - 1.0 * u, cy - 0.2 * u), QPointF(cx + 1.8 * u, cy + 2.4 * u))
        p.drawLine(QPointF(cx + 1.8 * u, cy + 2.4 * u), QPointF(cx + 4.0 * u, cy + 0.6 * u))
        p.drawLine(QPointF(cx + 4.0 * u, cy + 0.6 * u), QPointF(cx + 5.6 * u, cy + 4.0 * u))
    elif kind == "rocket":
        p.drawPolygon(QPolygonF([
            QPointF(cx, cy - 7.4 * u), QPointF(cx + 3.8 * u, cy - 1.6 * u),
            QPointF(cx + 3.2 * u, cy + 4.0 * u), QPointF(cx - 3.2 * u, cy + 4.0 * u),
            QPointF(cx - 3.8 * u, cy - 1.6 * u),
        ]))
        p.drawEllipse(QPointF(cx, cy - 1.6 * u), 1.4 * u, 1.4 * u)
        p.drawLine(QPointF(cx - 3.2 * u, cy + 2.0 * u), QPointF(cx - 6.0 * u, cy + 5.2 * u))
        p.drawLine(QPointF(cx + 3.2 * u, cy + 2.0 * u), QPointF(cx + 6.0 * u, cy + 5.2 * u))
    elif kind == "controller":
        p.drawRoundedRect(QRectF(cx - 7.8 * u, cy - 4.0 * u, 15.6 * u, 8.6 * u), 4.2 * u, 4.2 * u)
        p.drawLine(QPointF(cx - 4.6 * u, cy), QPointF(cx - 2.0 * u, cy))
        p.drawLine(QPointF(cx - 3.3 * u, cy - 1.3 * u), QPointF(cx - 3.3 * u, cy + 1.3 * u))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawEllipse(QPointF(cx + 2.8 * u, cy - 0.8 * u), 0.9 * u, 0.9 * u)
        p.drawEllipse(QPointF(cx + 4.6 * u, cy + 0.8 * u), 0.9 * u, 0.9 * u)
    elif kind == "butterfly":
        p.setPen(Qt.PenStyle.NoPen)
        lw = QPainterPath()
        lw.moveTo(cx, cy)
        lw.cubicTo(cx - 7.2 * u, cy - 8.2 * u, cx - 9.2 * u, cy + 1.0 * u, cx - 2.2 * u, cy + 1.4 * u)
        lw.cubicTo(cx - 7.6 * u, cy + 3.2 * u, cx - 4.8 * u, cy + 8.6 * u, cx, cy + 3.2 * u)
        lw.closeSubpath()
        lg = QLinearGradient(cx - 8 * u, cy - 6 * u, cx, cy + 6 * u)
        lg.setColorAt(0.0, QColor("#A855F7"))
        lg.setColorAt(0.55, QColor("#6366F1"))
        lg.setColorAt(1.0, QColor("#3B82F6"))
        p.fillPath(lw, lg)
        rw = QPainterPath()
        rw.moveTo(cx, cy)
        rw.cubicTo(cx + 7.2 * u, cy - 8.2 * u, cx + 9.2 * u, cy + 1.0 * u, cx + 2.2 * u, cy + 1.4 * u)
        rw.cubicTo(cx + 7.6 * u, cy + 3.2 * u, cx + 4.8 * u, cy + 8.6 * u, cx, cy + 3.2 * u)
        rw.closeSubpath()
        rg = QLinearGradient(cx + 8 * u, cy - 6 * u, cx, cy + 6 * u)
        rg.setColorAt(0.0, QColor("#F472B6"))
        rg.setColorAt(0.55, QColor("#FB7185"))
        rg.setColorAt(1.0, QColor("#FB923C"))
        p.fillPath(rw, rg)
    elif kind == "sparkle_orb":
        g = QLinearGradient(rect.topLeft(), rect.bottomRight())
        g.setColorAt(0.0, QColor("#38BDF8"))
        g.setColorAt(0.35, QColor("#A855F7"))
        g.setColorAt(0.7, QColor("#EC4899"))
        g.setColorAt(1.0, QColor("#FB923C"))
        p.setPen(QPen(QBrush(g), max(1.6, 2.4 * u)))
        p.drawEllipse(QPointF(cx, cy), 6.2 * u, 6.2 * u)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        star = QPainterPath()
        star.moveTo(cx, cy - 3.6 * u)
        star.quadTo(cx + 0.6 * u, cy - 0.6 * u, cx + 3.6 * u, cy)
        star.quadTo(cx + 0.6 * u, cy + 0.6 * u, cx, cy + 3.6 * u)
        star.quadTo(cx - 0.6 * u, cy + 0.6 * u, cx - 3.6 * u, cy)
        star.quadTo(cx - 0.6 * u, cy - 0.6 * u, cx, cy - 3.6 * u)
        p.drawPath(star)
    elif kind == "tahoe_logo":
        p.setPen(Qt.PenStyle.NoPen)
        bg = QLinearGradient(rect.topLeft(), rect.bottomRight())
        bg.setColorAt(0.0, QColor("#93C5FD"))
        bg.setColorAt(0.5, QColor("#2563EB"))
        bg.setColorAt(1.0, QColor("#06B6D4"))
        p.setBrush(bg)
        p.drawRoundedRect(rect.adjusted(1.5 * u, 1.5 * u, -1.5 * u, -1.5 * u), 5.6 * u, 5.6 * u)
        wave = QPainterPath()
        wave.moveTo(rect.left() + 1.5 * u, cy + 3.5 * u)
        wave.cubicTo(cx - 3 * u, cy - 3.5 * u, cx + 2 * u, cy + 5.0 * u, rect.right() - 1.5 * u, cy - 2.0 * u)
        wave.lineTo(rect.right() - 1.5 * u, rect.bottom() - 1.5 * u)
        wave.lineTo(rect.left() + 1.5 * u, rect.bottom() - 1.5 * u)
        wave.closeSubpath()
        p.setBrush(QColor(255, 255, 255, 92))
        p.drawPath(wave)
        p.setPen(QPen(QColor(255, 255, 255, 190), 1.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(rect.adjusted(1.5 * u, 1.5 * u, -1.5 * u, -1.5 * u), 5.6 * u, 5.6 * u)
    p.restore()


def paint_mountain_fallback(w: int, h: int, radius: float = 22.0) -> QPixmap:
    pm = QPixmap(w, h)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(0, 0, w, h), radius, radius)
    p.setClipPath(clip)
    sky = QLinearGradient(0, 0, 0, h * 0.58)
    sky.setColorAt(0.0, QColor("#6EA4D6"))
    sky.setColorAt(0.55, QColor("#A9C8E4"))
    sky.setColorAt(1.0, QColor("#D5E4F0"))
    p.fillRect(0, 0, w, h, sky)
    p.setPen(Qt.PenStyle.NoPen)
    for cx, cy, rw, rh, alpha in [(0.28, 0.24, 0.42, 0.16, 175), (0.66, 0.18, 0.52, 0.18, 195)]:
        g = QRadialGradient(QPointF(w * cx, h * cy), w * rw * 0.5)
        g.setColorAt(0.0, QColor(255, 255, 255, alpha))
        g.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setBrush(g)
        p.drawEllipse(QRectF(w * (cx - rw / 2), h * (cy - rh / 2), w * rw, h * rh))
    mid = QPainterPath()
    mid.moveTo(0, h * 0.66)
    mid.quadraticCurveTo(w * 0.28, h * 0.46, w * 0.54, h * 0.40)
    mid.quadraticCurveTo(w * 0.78, h * 0.45, w, h * 0.64)
    mid.lineTo(w, h)
    mid.lineTo(0, h)
    mid.closeSubpath()
    mg = QLinearGradient(0, h * 0.38, w * 0.3, h)
    mg.setColorAt(0.0, QColor("#36504B"))
    mg.setColorAt(1.0, QColor("#182B24"))
    p.fillPath(mid, mg)
    p.end()
    return pm


def paint_mac_folder(size: int, top_hex: str = "#5EC2FF", bottom_hex: str = "#1C86EE", symbol: str = "", rainbow: bool = False) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    u = float(size) / 64.0
    tab = QPainterPath()
    tab.moveTo(5 * u, 16 * u)
    tab.quadTo(5 * u, 11 * u, 10 * u, 11 * u)
    tab.lineTo(24 * u, 11 * u)
    tab.quadTo(27 * u, 11 * u, 29 * u, 14 * u)
    tab.lineTo(32 * u, 18 * u)
    tab.lineTo(54 * u, 18 * u)
    tab.quadTo(59 * u, 18 * u, 59 * u, 23 * u)
    tab.lineTo(59 * u, 48 * u)
    tab.quadTo(59 * u, 53 * u, 54 * u, 53 * u)
    tab.lineTo(10 * u, 53 * u)
    tab.quadTo(5 * u, 53 * u, 5 * u, 48 * u)
    tab.closeSubpath()
    if rainbow:
        tg = QLinearGradient(5 * u, 12 * u, 59 * u, 12 * u)
        tg.setColorAt(0.0, QColor("#0284C7"))
        tg.setColorAt(0.5, QColor("#EAB308"))
        tg.setColorAt(1.0, QColor("#DC2626"))
        p.fillPath(tab, tg)
    else:
        p.fillPath(tab, QColor(bottom_hex).darker(118))
    body = QPainterPath()
    body.addRoundedRect(QRectF(5 * u, 21 * u, 54 * u, 33 * u), 6.5 * u, 6.5 * u)
    if rainbow:
        bg = QLinearGradient(5 * u, 21 * u, 59 * u, 54 * u)
        bg.setColorAt(0.0, QColor("#38BDF8"))
        bg.setColorAt(0.35, QColor("#4ADE80"))
        bg.setColorAt(0.68, QColor("#FACC15"))
        bg.setColorAt(1.0, QColor("#F43F5E"))
        p.fillPath(body, bg)
    else:
        bg = QLinearGradient(0, 21 * u, 0, 54 * u)
        bg.setColorAt(0.0, QColor(top_hex))
        bg.setColorAt(1.0, QColor(bottom_hex))
        p.fillPath(body, bg)
    p.setPen(QPen(QColor(255, 255, 255, 165), max(1.0, 1.3 * u)))
    p.drawLine(QPointF(11 * u, 22.2 * u), QPointF(53 * u, 22.2 * u))
    if symbol:
        p.setFont(QFont("Noto Color Emoji", int(18 * u)))
        p.setPen(QColor(255, 255, 255, 228))
        p.drawText(QRectF(5 * u, 23 * u, 54 * u, 30 * u), Qt.AlignmentFlag.AlignCenter, symbol)
    p.end()
    return pm


def make_tahoe_size(w: int, h: int) -> QSize:
    return QSize(max(1, int(w)), max(1, int(h)))
