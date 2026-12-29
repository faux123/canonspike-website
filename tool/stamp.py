#!/usr/bin/env python3
"""Add ?v=<hash of the file> to every local stylesheet and script address in the HTML files of a folder.

    python3 tool/stamp.py <folder>

tool/deploy.sh runs it on the exported copy, never on the sources. Browsers keep CSS and JS for four
hours but always fetch the page again, so without this a new page can meet an old stylesheet.
"""
import hashlib
import re
import sys
from pathlib import Path

LINK = re.compile(r'(\b(?:href|src)=")(?!//)([^":?#]+\.(?:css|js))(")')


def stamp(root: Path) -> int:
    count = 0
    for page in root.rglob("*.html"):

        def add(m: re.Match) -> str:
            nonlocal count
            url = m.group(2)
            file = root / url.lstrip("/") if url.startswith("/") else page.parent / url
            if not file.is_file():
                sys.exit(f"FAILED: {page.relative_to(root)} asks for {url}, which is not there")
            count += 1
            return f"{m.group(1)}{url}?v={hashlib.sha256(file.read_bytes()).hexdigest()[:10]}{m.group(3)}"

        page.write_text(LINK.sub(add, page.read_text(encoding="utf-8")), encoding="utf-8")
    return count


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    print(f"stamped {stamp(Path(sys.argv[1]))} stylesheet and script addresses")
