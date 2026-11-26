"""The one-line information bar at the bottom of the scene."""

from __future__ import annotations

from config import PALETTE, Settings

Segment = tuple[str, tuple[int, int, int]]


def status_text(settings: Settings, fps: float) -> str:
    """Plain-text version of the status bar (also used by tests)."""
    return "".join(text for text, _ in status_segments(settings, fps))


def status_segments(settings: Settings, fps: float, width: int | None = None) -> list[Segment]:
    """Coloured segments of the bar. If ``width`` is given and the full bar does
    not fit, a compact form with tighter separators is used instead."""
    full = _segments(settings, fps, " | ")
    if width is None or sum(len(t) for t, _ in full) <= width:
        return full
    return _segments(settings, fps, "|")


def _segments(settings: Settings, fps: float, sep: str) -> list[Segment]:
    s = settings
    title = "WINTER NIGHT" + (" (paused)" if s.paused else "")
    fields = [
        f"speed {s.speed:.2f}x",
        f"wind {s.wind:.1f}",
        f"snow {s.snow:.1f}" if s.snow_on else "snow off",
        f"fire {s.fire:.1f}" if s.fire_on else "fire off",
        f"flies {s.flies:.1f}",
        f"glow {'on' if s.glow_on else 'off'}",
        f"moon {'on' if s.moon_on else 'off'}",
        f"{int(round(fps))} fps",
        "(H)elp",
    ]
    out: list[Segment] = [(" " + title, PALETTE.ui_title)]
    for f in fields:
        out.append((sep, PALETTE.ui_dim))
        out.append((f, PALETTE.ui_text))
    return out
