"""Package the extension into dist/cache-shredder-<version>.zip.

The version is read from extension/manifest.json. Works on Windows, macOS and Linux.
Usage: python scripts/build.py
"""
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXT = ROOT / "extension"
DIST = ROOT / "dist"


def main():
    version = json.loads((EXT / "manifest.json").read_text(encoding="utf-8"))["version"]
    DIST.mkdir(exist_ok=True)
    out = DIST / f"cache-shredder-{version}.zip"
    files = sorted(p for p in EXT.iterdir() if p.is_file() and not p.name.startswith("."))
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(f, f.name)  # files at the archive root, as Chrome Web Store expects
    print(f"Built {out.relative_to(ROOT)} ({len(files)} files)")


if __name__ == "__main__":
    main()
