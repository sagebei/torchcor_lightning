"""Pop-up windows and the tabs' close button: no stray boxes around them."""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QApplication, QComboBox, QLabel, QMenu, QToolTip, QWidget


def _corners_clear(widget: QWidget) -> bool:
    """See-through window, transparent corners, solid panel: nothing square behind the rounding."""
    image = widget.grab().toImage()
    return (widget.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            and image.pixelColor(0, 0).alpha() == 0
            and image.pixelColor(image.width() // 2, image.height() // 2).alpha() == 255)


def _shown(class_name: str) -> QWidget:
    return next(w for w in QApplication.topLevelWidgets() if w.inherits(class_name) and w.isVisible())


def test_tooltips_menus_and_drop_downs_have_no_box_behind_their_corners(themed, qtbot) -> None:  # noqa: ANN001
    host = QWidget()
    qtbot.addWidget(host)
    host.show()
    menu = QMenu(host)
    menu.addAction("Rename…")
    menu.popup(host.mapToGlobal(QPoint(10, 10)))
    qtbot.waitUntil(menu.isVisible)
    assert _corners_clear(menu)
    menu.close()

    QToolTip.showText(host.mapToGlobal(QPoint(20, 20)), "Close tab", host)
    qtbot.waitUntil(lambda: any(w.inherits("QTipLabel") and w.isVisible() for w in QApplication.topLevelWidgets()))
    assert _corners_clear(_shown("QTipLabel"))
    QToolTip.hideText()

    combo = QComboBox(host)
    combo.addItems(["cuda:0", "cpu"])
    combo.showPopup()
    qtbot.waitUntil(lambda: any(w.inherits("QComboBoxPrivateContainer") and w.isVisible()
                                for w in QApplication.topLevelWidgets()))
    assert _corners_clear(_shown("QComboBoxPrivateContainer"))
    combo.hidePopup()


def test_a_tabs_close_button_stays_inside_the_tab(themed, qtbot) -> None:  # noqa: ANN001
    from torchcor_studio.ui.workspace import Workspace, _CloseButton

    workspace = Workspace()
    qtbot.addWidget(workspace)
    workspace.add(QLabel("page"), "draft", "Atrial pacing", "ecg")
    workspace.show()
    button = next(b for b in workspace.findChildren(_CloseButton) if b.isVisible())
    tab_bar = button.parentWidget()
    assert (button.width(), button.height()) == (22, 18)  # not stretched to a button's height
    assert tab_bar.rect().contains(button.geometry())
    assert button.focusPolicy() == Qt.FocusPolicy.NoFocus
    assert "border-radius: 9px" in QApplication.instance().styleSheet().split("QToolButton#TabClose")[1]
