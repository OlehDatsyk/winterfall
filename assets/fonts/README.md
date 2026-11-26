# Fonts

Winterfall ships **without** a bundled font, so the repository contains no
third-party font files and no font licences to track. At start-up it picks the
first monospaced system font it finds, in this order:

Consolas (Windows) · Menlo / SF Mono (macOS) · DejaVu Sans Mono · Liberation Mono ·
Cascadia Mono · Ubuntu Mono · Courier New · Courier

## Using your own font

Drop a single `.ttf` or `.otf` **monospaced** font into this folder and it will
be used instead of the system font (the first file in alphabetical order wins).

Good free choices with redistribution-friendly licences:

| Font | Licence |
|------|---------|
| DejaVu Sans Mono | Bitstream Vera / DejaVu licence (free, redistributable) |
| JetBrains Mono | SIL Open Font License 1.1 |
| Fira Mono / Fira Code | SIL Open Font License 1.1 |
| IBM Plex Mono | SIL Open Font License 1.1 |
| Cascadia Mono | SIL Open Font License 1.1 |

Font files in this folder are ignored by Git (see `.gitignore`). If you decide
to commit one to your fork, also commit its licence file next to it and remove
the ignore rule.
