"""Export the animation as an image sequence and, if ffmpeg exists, an MP4.

Recording runs offscreen at any resolution, so a 1080p laptop can still
produce a smooth 4K video of the scene.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pygame


class Recorder:
    def __init__(self, folder: Path, fps: int) -> None:
        self.folder = Path(folder)
        self.frames_dir = self.folder / "frames"
        self.frames_dir.mkdir(parents=True, exist_ok=True)
        for old in self.frames_dir.glob("frame_*.png"):    # start clean
            old.unlink()
        self.fps = fps
        self.count = 0

    def add(self, surface: pygame.Surface) -> None:
        pygame.image.save(surface, str(self.frames_dir / f"frame_{self.count:05d}.png"))
        self.count += 1

    def finish(self) -> Path | None:
        """Encode ``winterfall.mp4`` with ffmpeg when it is installed."""
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg is None or self.count == 0:
            return None
        out = self.folder / "winterfall.mp4"
        cmd = [ffmpeg, "-y", "-loglevel", "error", "-framerate", str(self.fps),
               "-i", str(self.frames_dir / "frame_%05d.png"),
               "-c:v", "libx264", "-preset", "slow", "-crf", "16",
               "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)]
        try:
            subprocess.run(cmd, check=True)
        except (OSError, subprocess.CalledProcessError):
            return None
        return out
