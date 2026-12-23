"""Form building blocks. Layouts propagate height directly to the scrolling page."""

from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLineEdit,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .controls import number_input, text_input
from .primitives import btn, label, named
from .theme import DEFAULT


class Field:
    def __init__(self, title, control, hint=""):
        self.control = control
        self.caption = named(label(title), "subtitle")
        self.caption.setBuddy(control)
        control.setAccessibleName(title)
        control.setMinimumHeight(max(DEFAULT.control_height, control.minimumHeight()))
        self.hint = named(label(hint), "muted") if hint else None
        if hint:
            control.setAccessibleDescription(hint)

    def setVisible(self, visible):
        for part in (self.caption, self.control, self.hint):
            if part is not None:
                part.setVisible(visible)


class Fields(QVBoxLayout):
    """One flexible field, optionally followed by compact companion fields."""

    def __init__(self, *fields):
        super().__init__()
        # Qt can shrink a grid row below its styled minimum when the next
        # row wraps. Keep help text in the outer vertical layout.
        self.setSpacing(DEFAULT.field_gap)
        grid = QGridLayout()
        grid.setHorizontalSpacing(DEFAULT.section_gap)
        grid.setVerticalSpacing(DEFAULT.field_gap)
        grid.setColumnStretch(0, 1)
        self.addLayout(grid)
        for column, field in enumerate(fields):
            grid.addWidget(field.caption, 0, column)
            grid.addWidget(field.control, 1, column)
            if field.hint is not None:
                self.addWidget(field.hint)


def secret_input(placeholder):
    control = text_input(hint=placeholder)
    control.setEchoMode(QLineEdit.Password)
    return control


def port_input(value):
    control = named(number_input("Port"), "portInput")
    control.setButtonSymbols(QSpinBox.NoButtons)
    control.setRange(1, 65535)
    control.setValue(value)
    control.setMinimumWidth(108)
    return control


class Steps(QHBoxLayout):
    def __init__(self, titles, current=0):
        super().__init__()
        self.setSpacing(DEFAULT.section_gap)
        self.items = []
        for i, title in enumerate(titles):
            item = label(f"{i + 1:02}    {title}")
            self.addWidget(item, 1)
            self.items.append(item)
        self.show_step(current)

    def show_step(self, index):
        for i, item in enumerate(self.items):
            item.setVisible(index is not None)
            role = "activeStep" if i == index else "flowStep"
            if item.objectName() != role:
                item.setObjectName(role)
                item.style().unpolish(item)
                item.style().polish(item)
                item.updateGeometry()
                item.update()


class Stepper(QWidget):
    """Keyboard-editable number with accessible Kambium step buttons."""

    def __init__(self, title):
        super().__init__()
        self.input = number_input(title)
        self.input.setButtonSymbols(QSpinBox.NoButtons)
        self.setFocusProxy(self.input)
        line = QHBoxLayout(self)
        line.setContentsMargins(0, 0, 0, 0)
        line.addWidget(self.input, 1)
        self.buttons = []
        for icon, text, fn in [
            ("minus", "Verringern", self.input.stepDown),
            ("plus", "Erhöhen", self.input.stepUp),
        ]:
            b = btn("", fn, icon, "action")
            b.setAccessibleName(title + " · " + text)
            b.setToolTip(text)
            b.setAutoRepeat(True)
            line.addWidget(b)
            self.buttons.append(b)
        self.input.valueChanged.connect(self.update_limits)
        self.update_limits()

    def update_limits(self):
        self.buttons[0].setEnabled(self.input.value() > self.input.minimum())
        self.buttons[1].setEnabled(self.input.value() < self.input.maximum())
