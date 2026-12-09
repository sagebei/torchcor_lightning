"""The New menu: the kinds of simulation in a list, each with its icon, its name and a line
on what it simulates. A click on New (or Ctrl+N) drops it down under the button, as menus
do everywhere; a second click on the button, Escape or a click elsewhere closes it, and
choosing a kind starts a simulation of that kind."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import (
    QEasingCurve,
    QObject,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import QFont, QFontMetrics, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QWidget

from torchcor_studio.core.simulations import specs
from torchcor_studio.ui import kinds
from torchcor_studio.ui.theme import theme

FADE_MS = 110  # the menu fades in: it appears, rather than blinks into place


def _font(px: int, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    font = QFont()
    font.setPixelSize(px)
    font.setWeight(weight)
    return font


class NewMenu(QWidget):
    """The popup list, painted (one widget). Up and Down move between the kinds, Enter or a
    click chooses one; Escape, a click elsewhere or on the button that opened it closes it."""

    chosen = Signal(str)  # kind

    PAD, HEAD, ROW, WIDTH = 6, 30, 54, 456  # wide enough for every kind's line

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.setAccessibleName("New simulation")
        self.kinds = [(str(s.kind), s.title, f"{s.tagline}.", s.badge) for s in specs()]
        self._current = -1  # the row under the pointer or chosen with the arrow keys
        self._trigger: QWidget | None = None
        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(FADE_MS)
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)
        self._fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.setFixedSize(self.WIDTH, 2 * self.PAD + self.HEAD + self.ROW * len(self.kinds))

    def popup(self, trigger: QWidget, at: QPoint, *, keyboard: bool = False) -> None:
        """Open with its top-left at ``at`` (kept on the screen) for ``trigger``, a click on
        which closes it again. ``keyboard``: the first kind is current."""
        self._trigger = trigger
        self._current = 0 if keyboard else -1
        screen = QGuiApplication.screenAt(at) or trigger.screen()
        area = screen.availableGeometry()
        self.move(max(area.left(), min(at.x(), area.right() - self.width() + 1)),
                  max(area.top(), min(at.y(), area.bottom() - self.height() + 1)))
        self.setWindowOpacity(0.0)
        self.show()
        self._fade.start()
        self.setFocus(Qt.FocusReason.PopupFocusReason)

    def current(self) -> str | None:
        """The kind under the pointer or chosen with the arrow keys."""
        return self.kinds[self._current][0] if self._current >= 0 else None

    # ------------------------------------------------------------------ geometry
    def _row(self, i: int) -> QRectF:
        return QRectF(self.PAD, self.PAD + self.HEAD + i * self.ROW, self.width() - 2 * self.PAD, self.ROW)

    def _index_at(self, pos: QPointF) -> int:
        return next((i for i in range(len(self.kinds)) if self._row(i).contains(pos)), -1)

    def _on_trigger(self, pos: QPoint) -> bool:
        trigger = self._trigger
        return trigger is not None and trigger.isVisible() and trigger.rect().contains(trigger.mapFromGlobal(pos))

    # ------------------------------------------------------------------ painting
    def paintEvent(self, _event) -> None:  # noqa: N802
        p = theme().palette
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(p.qcolor("line2"), 1))
        painter.setBrush(p.qcolor("bg2"))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 12, 12)
        eyebrow = _font(11, QFont.Weight.DemiBold)
        eyebrow.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.8)
        painter.setFont(eyebrow)
        painter.setPen(p.qcolor("text3"))
        painter.drawText(QRectF(self.PAD + 12, self.PAD, self.width(), self.HEAD),
                         Qt.AlignmentFlag.AlignVCenter, "NEW SIMULATION")
        title_font, line_font, badge_font = (_font(13, QFont.Weight.DemiBold), _font(12),
                                             _font(11, QFont.Weight.DemiBold))
        for i, (kind, title, line, badge) in enumerate(self.kinds):
            row = self._row(i)
            if i == self._current:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(p.qcolor("bg4"))
                painter.drawRoundedRect(row, 8, 8)
            tile = QRectF(row.x() + 10, row.center().y() - 17, 34, 34)
            kinds.paint_tile(painter, tile, kind)
            fm = QFontMetrics(badge_font)
            pill = QRectF(row.right() - 12 - fm.horizontalAdvance(badge) - 12, row.center().y() - 9,
                          fm.horizontalAdvance(badge) + 12, 18)
            painter.setPen(QPen(p.qcolor("line2"), 1))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(pill.adjusted(0.5, 0.5, -0.5, -0.5), 9, 9)
            painter.setFont(badge_font)
            painter.setPen(p.qcolor("text3"))
            painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, badge)
            left = tile.right() + 12
            room = int(pill.left() - 10 - left)
            painter.setFont(title_font)
            painter.setPen(p.qcolor("text"))
            painter.drawText(QRectF(left, row.y() + 8, room, 19), Qt.AlignmentFlag.AlignVCenter,
                             QFontMetrics(title_font).elidedText(title, Qt.TextElideMode.ElideRight, room))
            painter.setFont(line_font)
            painter.setPen(p.qcolor("text2"))
            painter.drawText(QRectF(left, row.y() + 27, room, 18), Qt.AlignmentFlag.AlignVCenter,
                             QFontMetrics(line_font).elidedText(line, Qt.TextElideMode.ElideRight, room))

    # ------------------------------------------------------------------ input
    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        index = self._index_at(event.position())
        if index != self._current and (index >= 0 or self.rect().contains(event.position().toPoint())):
            self._current = index
            self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if self.rect().contains(event.position().toPoint()):
            event.accept()
            return
        # Outside: it closes and the press goes on to what is there, except on the button
        # that opened it, which the press would only open again: there it just closes.
        self.setAttribute(Qt.WidgetAttribute.WA_NoMouseReplay, self._on_trigger(event.globalPosition().toPoint()))
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        index = self._index_at(event.position())
        if index >= 0 and event.button() == Qt.MouseButton.LeftButton:
            self._choose(index)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        key, count = event.key(), len(self.kinds)
        if key in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            step = 1 if key == Qt.Key.Key_Down else -1
            self._current = (self._current + step) % count if self._current >= 0 else (0 if step > 0 else count - 1)
            self.update()
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space) and self._current >= 0:
            self._choose(self._current)
        elif key == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)

    def leaveEvent(self, _event) -> None:  # noqa: N802
        if self._current >= 0:
            self._current = -1
            self.update()

    def hideEvent(self, event) -> None:  # noqa: N802
        self._fade.stop()
        super().hideEvent(event)

    def _choose(self, index: int) -> None:
        kind = self.kinds[index][0]
        self.close()
        self.chosen.emit(kind)


class NewMenuButton(QObject):
    """Opens a :class:`NewMenu` from ``trigger``: on a click and from :meth:`open` (Ctrl+N).
    ``place(size)``: where the menu's top-left goes, in global coordinates."""

    chosen = Signal(str)  # kind

    def __init__(self, trigger: QAbstractButton, place: Callable[[QSize], QPoint]) -> None:
        super().__init__(trigger)
        self.trigger = trigger
        self.menu = NewMenu(trigger)
        self.menu.chosen.connect(self.chosen.emit)
        self._place = place
        trigger.clicked.connect(lambda *_: self.open())

    def open(self, *, keyboard: bool = False) -> None:
        """Open the menu (``keyboard``: with its first kind current)."""
        if not self.menu.isVisible() and self.trigger.isVisible():
            self.menu.popup(self.trigger, self._place(self.menu.size()), keyboard=keyboard)
