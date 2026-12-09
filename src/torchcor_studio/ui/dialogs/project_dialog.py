"""The project name window (create and rename): a borderless rounded card.

No window title bar: the card carries its own title and close button, a name field with a
folder icon at its start, an optional tip, and one rounded action button that wakes up once
a name is typed. Enter confirms, Escape or the close button cancels, and the card can be
dragged by any empty part of it.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QPoint, Qt
from PySide6.QtGui import QColor, QKeyEvent, QMouseEvent
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from torchcor_studio.ui import icons
from torchcor_studio.ui.theme import Palette, repolish, theme
from torchcor_studio.ui.widgets.basic import Button, IconButton

#: Shown under the field when a project is created.
CREATE_TIP = "Projects group related simulations in the sidebar; their files stay where they are."


class ProjectDialog(QDialog):
    """Ask for a project name; :meth:`ask` returns it, or ``None`` when cancelled."""

    def __init__(self, parent: QWidget | None, *, title: str, action: str, text: str = "",
                 tip: str | None = None, placeholder: str = "Fibrosis study"):
        super().__init__(parent)
        self.setWindowTitle(title)  # not drawn (no title bar), but named for assistive tech
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setModal(True)
        self._drag_from: QPoint | None = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 18, 24, 30)  # room for the shadow
        self.card = QFrame()
        self.card.setObjectName("ProjectCard")
        self.card.setFixedWidth(420)
        outer.addWidget(self.card)
        self._shadow = QGraphicsDropShadowEffect(self.card)
        self._shadow.setBlurRadius(40)
        self._shadow.setOffset(0, 12)
        self.card.setGraphicsEffect(self._shadow)

        lay = QVBoxLayout(self.card)
        lay.setContentsMargins(22, 16, 16, 20)
        lay.setSpacing(0)

        head = QHBoxLayout()
        head.setSpacing(8)
        self.title = QLabel(title)
        self.title.setObjectName("ProjectTitle")
        head.addWidget(self.title, 1)
        self.close_button = IconButton("x", "Close", size=28, icon_size=15, round=True, on_click=self.reject)
        head.addWidget(self.close_button, 0, Qt.AlignmentFlag.AlignVCenter)
        lay.addLayout(head)
        lay.addSpacing(14)

        label = QLabel("Project name")
        label.setObjectName("ProjectLabel")
        lay.addWidget(label)
        lay.addSpacing(7)

        # the field: a folder icon, a hairline, then the name
        self.field = QFrame()
        self.field.setObjectName("ProjectField")
        row = QHBoxLayout(self.field)
        row.setContentsMargins(0, 0, 6, 0)
        row.setSpacing(0)
        self.field_icon = QLabel()
        self.field_icon.setFixedWidth(40)
        self.field_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        row.addWidget(self.field_icon)
        rule = QFrame()
        rule.setObjectName("ProjectFieldRule")
        rule.setFixedWidth(1)
        row.addWidget(rule)
        self.edit = QLineEdit(text)
        self.edit.setObjectName("ProjectEdit")
        self.edit.setPlaceholderText(placeholder)
        self.edit.setAccessibleName("Project name")
        self.edit.setMaxLength(80)
        self.edit.selectAll()
        self.edit.installEventFilter(self)
        row.addWidget(self.edit, 1)
        label.setBuddy(self.edit)
        lay.addWidget(self.field)

        self.tip: QFrame | None = None
        if tip:
            lay.addSpacing(14)
            self.tip = QFrame()
            self.tip.setObjectName("ProjectTip")
            tip_row = QHBoxLayout(self.tip)
            tip_row.setContentsMargins(12, 10, 14, 10)
            tip_row.setSpacing(10)
            self.tip_icon = QLabel()
            self.tip_icon.setFixedSize(17, 17)
            tip_row.addWidget(self.tip_icon, 0, Qt.AlignmentFlag.AlignTop)
            tip_text = QLabel(tip)
            tip_text.setObjectName("ProjectTipText")
            tip_text.setWordWrap(True)
            tip_row.addWidget(tip_text, 1)
            lay.addWidget(self.tip)

        lay.addSpacing(18)
        foot = QHBoxLayout()
        foot.addStretch(1)
        self.ok = Button(action, variant="primary", on_click=self.accept)
        self.ok.setObjectName("ProjectAction")
        self.ok.setDefault(True)
        foot.addWidget(self.ok)
        lay.addLayout(foot)

        self.edit.textChanged.connect(self._update_action)
        self._update_action()
        theme().changed.connect(self._style)
        self._style(theme().palette)
        self.edit.setFocus()

    # ------------------------------------------------------------------ public
    @classmethod
    def ask(cls, parent: QWidget | None, **kwargs: object) -> str | None:
        dialog = cls(parent, **kwargs)
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        return dialog.name() if accepted and dialog.name() else None

    def name(self) -> str:
        return self.edit.text().strip()

    # ------------------------------------------------------------------ behaviour
    def _update_action(self) -> None:
        self.ok.setEnabled(bool(self.name()))

    def accept(self) -> None:
        if self.name():
            super().accept()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.accept()
            return
        super().keyPressEvent(event)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        # the field's outline follows the focus of the line edit inside it
        if watched is self.edit and event.type() in (QEvent.Type.FocusIn, QEvent.Type.FocusOut):
            self.field.setProperty("focused", event.type() == QEvent.Type.FocusIn)
            repolish(self.field)
        return super().eventFilter(watched, event)

    # no title bar to hold: drag the card by any empty part of it
    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_from = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_from is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_from)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._drag_from = None
        super().mouseReleaseEvent(event)

    # ------------------------------------------------------------------ look
    def _style(self, p: Palette) -> None:
        m = theme().metrics
        self._shadow.setColor(QColor(0, 0, 0, 150 if p.dark else 60))
        self.field_icon.setPixmap(icons.pixmap("folder", p.text2, 16))
        if self.tip is not None:
            self.tip_icon.setPixmap(icons.pixmap("lightbulb", p.text2, 17))
        self.setStyleSheet(f"""
            ProjectDialog {{ background: transparent; }}
            QFrame#ProjectCard {{
                background: {p.bg2}; border: 1px solid {p.line}; border-radius: 14px;
            }}
            QLabel#ProjectTitle {{
                font-size: {m.fs_lg + 2}px; font-weight: 600; letter-spacing: -0.2px; color: {p.text};
            }}
            QLabel#ProjectLabel {{ font-size: {m.fs_base}px; font-weight: 500; color: {p.text2}; }}
            QFrame#ProjectField {{
                background: {p.bg2}; border: 1px solid {p.line2}; border-radius: 10px;
                min-height: 38px; max-height: 38px;
            }}
            QFrame#ProjectField:hover {{ border-color: {p.text3}; }}
            QFrame#ProjectField[focused="true"] {{ border: 1px solid {p.accent}; }}
            QFrame#ProjectFieldRule {{ background: {p.line}; border: none; }}
            QLineEdit#ProjectEdit {{
                background: transparent; border: none; padding: 0 10px; min-height: 34px;
                font-size: {m.fs_md}px; color: {p.text};
            }}
            QFrame#ProjectTip {{ background: {p.soft("text", 0.06 if p.dark else 0.045)}; border: none; border-radius: 10px; }}
            QLabel#ProjectTipText {{ font-size: {m.fs_base}px; color: {p.text2}; }}
            QPushButton#ProjectAction {{
                min-height: 34px; max-height: 34px; padding: 0 16px; border-radius: 17px;
                font-size: {m.fs_base}px;
            }}
        """)
