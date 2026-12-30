#!/usr/bin/env python3
"""Refuse text that must not be public, before a deploy or a commit.

    python3 tool/lint.py

1. No word of the private list in any tracked file. The list is one word or phrase per line in
   ~/.config/canonspike/private-words.txt. This repository is public, so the list is never stored here,
   and without it the check fails.
2. No local path and no lab build tag in the uploaded files, i18n/, and tool/settings/.
3. No em dash and no en dash in the drivers pages and i18n/.
4. No English text left in a translated page, except the names in SAME.
5. Every link between our own pages leads to a page and an anchor that exist, and stays in its language.

Standard library only.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent
WORDS = Path.home() / ".config" / "canonspike" / "private-words.txt"
LOCAL = re.compile(r"/extra\d*/|/home/\w|/tmp/\w|/mnt/\w|\bb\d+pre\d*\b|\bEXP_\w|\blab\d+\w*\b")
BINARY = {".png", ".jpg", ".jpeg", ".webp", ".avif", ".gif", ".ico", ".woff", ".woff2", ".svg"}
# Names, and words that are the same in some of the languages.
SAME = set("""faux123
drivers
Drivers
Apps
chips
canonspike.com
Turnip · Adreno
PanVK · Mali
-droiddeck-bundle.zip
FauxApps Discord
FauxVkDB
FauxVkTest
FauxCooling
FauxClockNG
RomRoster
Shellvana
Net SD card
FauxWall
Face Trend
Xendroid Plus""".strip().split("\n"))
VOID = {"br", "img", "meta", "link", "input", "hr", "source"}


class Page(HTMLParser):
    """The ids, the links, and the text of a page. Text inside translate="no" is only in `text`, not in `own`."""

    def __init__(self, html: str) -> None:
        super().__init__()
        self.ids: set[str] = set()
        self.links: list[tuple[str, bool]] = []  # address, and whether it switches the language
        self.text: list[str] = []
        self.own: list[str] = []
        self.stack: list[tuple[str, bool, bool]] = []  # tag, hidden, not to be translated
        self.feed(html)

    def add(self, text: str, fixed: bool) -> None:
        text = " ".join(text.split())
        if text:
            self.text.append(text)
            if not fixed and re.search(r"[A-Za-z]{2}", text):
                self.own.append(text)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k: v or "" for k, v in attrs}
        hidden, fixed = self.stack[-1][1:] if self.stack else (False, False)
        fixed = fixed or a.get("translate") == "no"
        if "id" in a:
            self.ids.add(a["id"])
        if "href" in a:
            self.links.append((a["href"], "hreflang" in a or "lang" in a or tag == "link"))
        for name in ("alt", "title", "aria-label"):
            self.add(a.get(name, ""), fixed)
        if tag == "meta" and re.search(r"title|description|image:alt", a.get("name", "") + a.get("property", "")):
            self.add(a.get("content", ""), fixed)
        if tag not in VOID:
            self.stack.append((tag, hidden or tag in ("script", "style"), fixed))

    def handle_endtag(self, tag: str) -> None:
        while self.stack and self.stack.pop()[0] != tag:
            pass

    def handle_data(self, data: str) -> None:
        hidden, fixed = self.stack[-1][1:] if self.stack else (False, False)
        if not hidden:
            self.add(data, fixed)


def private_words(path: Path) -> re.Pattern[str]:
    words = [w.strip() for w in path.read_text(encoding="utf-8").splitlines() if w.strip()] if path.is_file() else []
    if not words:
        sys.exit(f"FAILED: no private word list in {path}")
    return re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, words)) + r")(?!\w)", re.IGNORECASE)


def text_problems(files: dict[str, str], private: re.Pattern[str]) -> list[str]:
    out = []
    for name, text in files.items():
        public = not name.startswith("tool/") and name != "README.md" or name.startswith("tool/settings/")
        for n, line in enumerate(text.split("\n"), 1):
            if private.search(line):
                out.append(f"{name}:{n}: a word of the private list")
            if public and (m := LOCAL.search(line)):
                out.append(f"{name}:{n}: local path or lab build: {m.group()}")
            if name.startswith(("i18n/", "drivers/")) and re.search("[\u2013\u2014]|&[mn]dash;", line):
                out.append(f"{name}:{n}: em dash or en dash")
    return out


def page_problems(files: dict[str, str], prefixes: list[str]) -> list[str]:
    out = []
    pages = {n: Page(t) for n, t in files.items() if n.startswith("drivers/") and n.endswith(".html")}
    for name, page in pages.items():
        parts = name.split("/")
        lang = parts[1] if parts[1] in prefixes else ""
        if lang:
            english = pages.get("/".join(parts[:1] + parts[2:]))
            if english is None:
                out.append(f"{name}: there is no English page for it")
                continue
            for text in dict.fromkeys(page.own):
                if text in english.own and text not in SAME:
                    out.append(f"{name}: still English: {text[:80]}")
        for href, switches in page.links:
            url = href.removeprefix("https://canonspike.com")
            if not url.startswith(("/", "#")):
                continue
            path, _, anchor = url.partition("#")
            path = path.partition("?")[0]
            target = name if not path else path.strip("/") + "/index.html" if path.endswith("/") else path[1:]
            target = target.lstrip("/")
            if target not in files and not (SITE / target).is_file():
                out.append(f"{name}: link to a missing page: {href}")
            elif anchor and target in pages and anchor not in pages[target].ids:
                out.append(f"{name}: link to a missing anchor: {href}")
            elif not switches and target in pages and (target.split("/")[1] if target.split("/")[1] in prefixes else "") != lang:
                out.append(f"{name}: link leaves the language: {href}")
    return out


def tracked() -> dict[str, str]:
    names = subprocess.run(["git", "-C", str(SITE), "ls-files", "-co", "--exclude-standard", "-z"],
                           capture_output=True, text=True, check=True).stdout.split("\0")
    return {n: (SITE / n).read_text(encoding="utf-8") for n in names
            if n and Path(n).suffix not in BINARY and (SITE / n).is_file()}


def main() -> None:
    files = tracked()
    prefixes = [la["prefix"] for la in json.loads(files["i18n/config.json"])["languages"]]
    problems = text_problems(files, private_words(WORDS)) + page_problems(files, prefixes)
    if problems:
        sys.exit("\n".join([f"FAILED: {len(problems)} problems", *problems[:40]]))
    print(f"lint: {len(files)} files, {len(prefixes) + 1} languages, no problem")


if __name__ == "__main__":
    main()
