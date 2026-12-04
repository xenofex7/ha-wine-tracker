#!/usr/bin/env python3
"""Download the pinned frontend libraries into wine-tracker/app/static/vendor/.

Change a version in LIBRARIES and run: python3 scripts/fetch-vendor.py
"""
import urllib.request
from pathlib import Path

CDN = "https://cdn.jsdelivr.net/npm"
VENDOR_DIR = Path(__file__).resolve().parent.parent / "wine-tracker" / "app" / "static" / "vendor"
LIBRARIES = {
    "marked": ("15.0.12", "marked.min.js", "LICENSE.md"),
    "dompurify": ("3.5.1", "dist/purify.min.js", "LICENSE"),
    "cobe": ("0.6.3", "dist/index.esm.js", "LICENSE"),
    "phenomenon": ("1.6.0", "dist/phenomenon.mjs", "LICENSE"),
}
COBE_IMPORT = 'from"phenomenon"'


def fetch(path):
    with urllib.request.urlopen(f"{CDN}/{path}", timeout=30) as response:
        return response.read().decode("utf-8")


def main():
    VENDOR_DIR.mkdir(exist_ok=True)
    for name, (version, source_path, license_path) in LIBRARIES.items():
        source = fetch(f"{name}@{version}/{source_path}")
        if name == "cobe":
            if COBE_IMPORT not in source:
                raise SystemExit("cobe no longer imports phenomenon as expected")
            source = source.replace(COBE_IMPORT, 'from"./phenomenon.js"')
        (VENDOR_DIR / f"{name}.js").write_text(source, encoding="utf-8")
        (VENDOR_DIR / f"{name}.LICENSE").write_text(
            fetch(f"{name}@{version}/{license_path}"), encoding="utf-8"
        )
        print(f"{name} {version}: {len(source)} bytes")


if __name__ == "__main__":
    main()
