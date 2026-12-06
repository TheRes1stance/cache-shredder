"""Generate Cache Shredder icons: a sheet of paper going into a shredder.

Writes SVG sources to assets/icon/, PNG icons to extension/ and assets/logo.png.
Requires rsvg-convert (librsvg):
  Debian/Ubuntu: sudo apt install librsvg2-bin
  macOS:         brew install librsvg

Usage: python scripts/make_icons.py
"""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SVG_DIR = ROOT / "assets" / "icon"
PNG_DIR = ROOT / "extension"

ON = ("#34C565", "#137333")   # enabled: green gradient
OFF = ("#B4B8BD", "#80868B")  # disabled: neutral grey gradient


def svg(colors, small):
    """small=True: fewer, thicker details aligned to the 16 px grid (1 px = 8 units)."""
    a, b = colors
    if small:
        bg = '<rect width="128" height="128" rx="26" fill="url(#g)"/>'
        paper = '<rect x="38" y="8" width="52" height="46" rx="4" fill="#fff"/>'
        lines = ""
        body = '<rect x="14" y="48" width="100" height="32" rx="9" fill="#fff" stroke="url(#g)" stroke-width="6"/>'
        strips = "".join(f'<rect x="{x}" y="84" width="12" height="{h}" rx="3" fill="#fff"/>'
                         for x, h in ((28, 30), (48, 24), (68, 32), (88, 26)))
    else:
        bg = '<rect x="4" y="4" width="120" height="120" rx="28" fill="url(#g)"/>'
        paper = '<rect x="38" y="16" width="52" height="48" rx="5" fill="#fff"/>'
        lines = "".join(f'<line x1="48" y1="{y}" x2="{x2}" y2="{y}" stroke="url(#g)" stroke-width="4" stroke-linecap="round"/>'
                        for y, x2 in ((28, 80), (37, 80), (46, 68)))
        body = ('<rect x="18" y="54" width="92" height="28" rx="9" fill="#fff" stroke="url(#g)" stroke-width="5"/>'
                '<line x1="30" y1="68" x2="98" y2="68" stroke="url(#g)" stroke-width="5" stroke-linecap="round"/>')
        strips = "".join(f'<rect x="{x}" y="86" width="8" height="{h}" rx="4" fill="#fff"/>'
                         for x, h in ((32, 20), (46, 27), (60, 17), (74, 25), (88, 19)))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">
  <defs><linearGradient id="g" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="128" y2="128">
    <stop offset="0" stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient></defs>
  {bg}
  {paper}
  {lines}
  {body}
  {strips}
</svg>
'''


PNGS = {
    "icon16.png": (ON, True, 16),
    "icon48.png": (ON, False, 48),
    "icon128.png": (ON, False, 128),
    "icon-on-16.png": (ON, True, 16),
    "icon-on-32.png": (ON, True, 32),
    "icon-off-16.png": (OFF, True, 16),
    "icon-off-32.png": (OFF, True, 32),
}


def render(src, size, out):
    subprocess.run(["rsvg-convert", "-w", str(size), "-h", str(size), "-o", str(out)],
                   input=src.encode(), check=True)


def main():
    SVG_DIR.mkdir(parents=True, exist_ok=True)
    (SVG_DIR / "icon.svg").write_text(svg(ON, False))
    (SVG_DIR / "icon-small.svg").write_text(svg(ON, True))
    (SVG_DIR / "icon-off-small.svg").write_text(svg(OFF, True))
    for name, (colors, small, size) in PNGS.items():
        render(svg(colors, small), size, PNG_DIR / name)
    render(svg(ON, False), 128, ROOT / "assets" / "logo.png")
    print(f"Icons written to {PNG_DIR}")


if __name__ == "__main__":
    main()
