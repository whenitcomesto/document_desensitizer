"""
Lightweight toast / snackbar notification system.

Usage:
    ToastManager.init(parent_window)        # once at startup
    ToastManager.show("Saved!", "success")  # anywhere in the app
"""

from PyQt6.QtWidgets import QWidget, QHBoxLayout, QLabel, QGraphicsOpacityEffect
from PyQt6.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve, QPoint
from PyQt6.QtGui import QColor

from ui.styles import PALETTE

_ICONS = {
    "info":    "ℹ",
    "success": "✓",
    "warning": "⚠",
    "error":   "✕",
}
_BORDER_COLORS = {
    "info":    "#6366F1",
    "success": "#10B981",
    "warning": "#F59E0B",
    "error":   "#EF4444",
}


class _Toast(QWidget):
    """Single toast bubble — overlaid on the parent window."""

    def __init__(self, message: str, kind: str, parent: QWidget, duration: int):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        # Keep as a child widget (overlay), NOT a separate window
        self.setAutoFillBackground(True)

        border = _BORDER_COLORS.get(kind, "#6366F1")
        icon   = _ICONS.get(kind, "ℹ")

        self.setStyleSheet(
            f"QWidget {{ background-color: {PALETTE['bg_surface']}; "
            f"border: 1.5px solid {border}; border-radius: 10px; }}"
        )

        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(10)

        icon_lbl = QLabel(icon)
        icon_lbl.setStyleSheet(
            f"QLabel {{ border: none; font-size: 16px; color: {border}; }}"
        )
        lay.addWidget(icon_lbl)

        msg_lbl = QLabel(message)
        msg_lbl.setWordWrap(True)
        msg_lbl.setMaximumWidth(300)
        msg_lbl.setStyleSheet(
            f"QLabel {{ border: none; font-size: 13px; color: {PALETTE['text_primary']}; }}"
        )
        lay.addWidget(msg_lbl)

        self.adjustSize()

        # Fade-out effect
        self._effect = QGraphicsOpacityEffect(self)
        self._effect.setOpacity(1.0)
        self.setGraphicsEffect(self._effect)

        self._anim = QPropertyAnimation(self._effect, b"opacity", self)
        self._anim.setDuration(400)
        self._anim.setStartValue(1.0)
        self._anim.setEndValue(0.0)
        self._anim.setEasingCurve(QEasingCurve.Type.InCubic)
        self._anim.finished.connect(self.close)

        QTimer.singleShot(max(duration - 400, 200), self._start_fade)

    def _start_fade(self):
        self._anim.start()


class ToastManager:
    """
    Singleton-style manager.  Call ``ToastManager.init(window)`` once,
    then ``ToastManager.show(msg, kind)`` from anywhere.
    """

    _parent: "QWidget | None" = None
    _active: list = []

    @classmethod
    def init(cls, parent: QWidget) -> None:
        cls._parent = parent

    @classmethod
    def show(cls, message: str, kind: str = "info", duration: int = 3000) -> None:
        if cls._parent is None:
            return
        toast = _Toast(message, kind, cls._parent, duration)
        cls._active.append(toast)

        def _on_destroyed():
            if toast in cls._active:
                cls._active.remove(toast)
            cls._reposition()

        toast.destroyed.connect(_on_destroyed)
        toast.show()
        cls._reposition()

    @classmethod
    def _reposition(cls) -> None:
        if not cls._parent:
            return
        margin  = 18
        spacing = 8
        pw, ph  = cls._parent.width(), cls._parent.height()
        bottom  = ph - margin
        for t in reversed([t for t in cls._active if t.isVisible()]):
            x = pw - t.width() - margin
            y = bottom - t.height()
            t.move(x, y)
            bottom = y - spacing
