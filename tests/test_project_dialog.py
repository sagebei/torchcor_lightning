"""The project name window and the sidebar's round project button."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog

from torchcor_studio.ui.dialogs.project_dialog import CREATE_TIP, ProjectDialog
from torchcor_studio.ui.widgets.basic import IconButton


def test_create_waits_for_a_name(themed, qtbot) -> None:  # noqa: ANN001
    dialog = ProjectDialog(None, title="Create project", action="Create project", tip=CREATE_TIP)
    qtbot.addWidget(dialog)
    assert dialog.windowFlags() & Qt.WindowType.FramelessWindowHint  # no "New project" title bar
    assert dialog.title.text() == "Create project" and dialog.tip is not None
    assert not dialog.ok.isEnabled()
    dialog.edit.setText("   ")
    assert not dialog.ok.isEnabled()
    dialog.edit.setText("  Fibrosis study ")
    assert dialog.ok.isEnabled() and dialog.name() == "Fibrosis study"


def test_enter_confirms_and_rename_starts_from_the_name(themed, qtbot) -> None:  # noqa: ANN001
    dialog = ProjectDialog(None, title="Rename project", action="Rename", text="Pacing")
    qtbot.addWidget(dialog)
    assert dialog.edit.text() == "Pacing" and dialog.tip is None and dialog.ok.text() == "Rename"
    dialog.show()
    qtbot.keyClick(dialog.edit, Qt.Key.Key_Return)
    assert dialog.result() == QDialog.DialogCode.Accepted


def test_enter_does_nothing_without_a_name_and_close_cancels(themed, qtbot) -> None:  # noqa: ANN001
    dialog = ProjectDialog(None, title="Create project", action="Create project")
    qtbot.addWidget(dialog)
    dialog.show()
    qtbot.keyClick(dialog.edit, Qt.Key.Key_Return)
    assert dialog.isVisible()
    qtbot.mouseClick(dialog.close_button, Qt.MouseButton.LeftButton)
    assert dialog.result() == QDialog.DialogCode.Rejected and not dialog.isVisible()


def test_round_icon_button_shades_a_circle(themed, qtbot) -> None:  # noqa: ANN001
    button = IconButton("folder-plus", "New project", size=34, round=True)
    qtbot.addWidget(button)
    sheet = button.styleSheet()
    assert "border-radius: 17px" in sheet and "QToolButton:hover" in sheet
    plain = IconButton("folder-plus", "New project", size=34)
    qtbot.addWidget(plain)
    assert plain.styleSheet() == ""
