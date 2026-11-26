"""A small terminal-style help box listing the keyboard controls."""

from __future__ import annotations

CONTROLS: tuple[tuple[str, str], ...] = (
    ("SPACE", "pause / resume"),
    ("UP / DOWN", "animation speed"),
    ("LEFT / RIGHT", "wind strength & direction"),
    ("S", "toggle snowfall"),
    ("F", "toggle fire"),
    ("G", "toggle fire glow"),
    ("M", "toggle moon"),
    ("1 / 2", "less / more snow"),
    ("3 / 4", "smaller / bigger fire"),
    ("5 / 6", "fewer / more fireflies"),
    ("F11", "fullscreen / window"),
    ("F12", "save screenshot"),
    ("R", "reset simulation"),
    ("H", "show / hide this help"),
    ("ESC", "quit"),
)


def help_lines() -> list[tuple[str, str]]:
    """Return (key, description) rows; the first row is the title."""
    return [("WINTERFALL", "controls")] + list(CONTROLS)


def help_box(width_limit: int) -> list[str]:
    """Render the help as a list of fixed-width lines framed with ASCII."""
    rows = help_lines()
    kw = max(len(k) for k, _ in rows)
    dw = max(len(d) for _, d in rows)
    inner = min(kw + dw + 5, max(10, width_limit - 4))
    bar = "+" + "-" * (inner + 2) + "+"
    lines = [bar]
    for i, (k, d) in enumerate(rows):
        text = f"{k.ljust(kw)}   {d}"[:inner]
        lines.append("| " + text.ljust(inner) + " |")
        if i == 0:
            lines.append("|" + " " * (inner + 2) + "|")
    lines.append(bar)
    return lines
