"""Central design tokens. Use dataclasses.replace(DEFAULT, ...) to preview a variant."""

import re
from dataclasses import dataclass

from .styles import BASE, COMPONENTS


@dataclass(frozen=True)
class Theme:
    accent: str = "#104b32"
    rail: str = "#153f32"
    rail_end: str = "#0a3329"
    ink: str = "#213c31"
    muted: str = "#63736a"
    paper: str = "#ffffff"
    canvas: str = "#fcfcf9"
    line: str = "#dce4de"
    tint: str = "#e1efe5"
    heading: str = '"Georgia","Liberation Serif"'
    body_size: int = 13
    radius: int = 10
    gutter: int = 32
    row: int = 44
    section_gap: int = 14
    field_gap: int = 6
    control_height: int = 40
    warning: str = "#963d2c"


DEFAULT = Theme()


def stylesheet(theme=DEFAULT):
    source = BASE + COMPONENTS
    return re.sub(r"@\{([a-z_]+)\}", lambda m: str(getattr(theme, m[1])), source)


def install(window, theme=DEFAULT):
    from .interaction import Interaction

    if not hasattr(window, "interactions"):
        window.interactions = Interaction(window)
    window.setStyleSheet(stylesheet(theme))
