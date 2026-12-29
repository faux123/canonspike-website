#!/usr/bin/env python3
"""Tests of tool/lint.py: every rule must catch its fault. python3 tool/test_lint.py"""
import re
import tempfile
import unittest
from pathlib import Path

import lint

EN = '<html><body><a href="/drivers/">Home</a><h1 id="top">Choose a driver</h1><b translate="no">Fast</b></body></html>'
DE = '<html><body><a href="/drivers/de/">Start</a><h1 id="top">Wähle einen Treiber</h1><b translate="no">Fast</b></body></html>'
GOOD = {"drivers/index.html": EN, "drivers/de/index.html": DE, "i18n/de.txt": "Wähle einen Treiber\n"}
PRIVATE = re.compile(r"(?<!\w)secretname(?!\w)", re.IGNORECASE)


class Lint(unittest.TestCase):
    def pages(self, **change: str) -> list[str]:
        files = dict(GOOD)
        if "en" in change:
            files["drivers/index.html"] = EN.replace(*change["en"])
        if "de" in change:
            files["drivers/de/index.html"] = DE.replace(*change["de"])
        return lint.page_problems(files, ["de"])

    def test_clean_pages(self):
        self.assertEqual(self.pages(), [])
        self.assertEqual(lint.text_problems(GOOD, PRIVATE), [])

    def test_private_word_anywhere_but_not_inside_another_word(self):
        self.assertEqual(len(lint.text_problems({"README.md": "x\nThe SecretName app"}, PRIVATE)), 1)
        self.assertEqual(len(lint.text_problems({"tool/a.py": "# secretname"}, PRIVATE)), 1)
        self.assertEqual(lint.text_problems({"README.md": "secretnames, ásecretname"}, PRIVATE), [])

    def test_missing_or_empty_word_list_fails(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(SystemExit):
                lint.private_words(Path(d) / "none.txt")
            (Path(d) / "empty.txt").write_text("\n")
            with self.assertRaises(SystemExit):
                lint.private_words(Path(d) / "empty.txt")

    def test_word_list_is_read_and_matches_whole_words(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "w.txt").write_text("ginas\nsecret name\n")
            r = lint.private_words(Path(d) / "w.txt")
        self.assertIsNone(r.search("Estas páginas muestran"))
        self.assertTrue(r.search("ginas said") and r.search("a Secret Name"))

    def test_local_paths_and_lab_builds(self):
        for bad in ("see /extra3/tmp/x", "/home/someone", "/tmp/a.txt", "PanVK b18pre2", "EXP_PanVK.zip", "driver lab472"):
            self.assertEqual(len(lint.text_problems({"tool/settings/a.json": bad}, PRIVATE)), 1, bad)
            self.assertEqual(len(lint.text_problems({"drivers/index.html": bad}, PRIVATE)), 1, bad)
        self.assertEqual(lint.text_problems({"tool/settings.py": "/extra3/", "drivers/index.html": "PanVK 2.1.0 beta 17"}, PRIVATE), [])

    def test_dashes(self):
        for bad in ("a \u2014 b", "3\u20135", "a &mdash; b"):
            self.assertEqual(len(lint.text_problems({"i18n/de.txt": bad}, PRIVATE)), 1, bad)

    def test_english_left_in_a_translated_page(self):
        self.assertEqual(self.pages(de=("Wähle einen Treiber", "Choose a driver")),
                         ["drivers/de/index.html: still English: Choose a driver"])

    def test_english_label_left_in_a_translated_page(self):
        both = ("<body>", '<body><nav aria-label="Main"></nav>')
        self.assertEqual(self.pages(en=both, de=both), ["drivers/de/index.html: still English: Main"])

    def test_links(self):
        for new, word in (("/drivers/none/", "missing page"), ("/drivers/de/#none", "missing anchor"), ("/drivers/", "leaves the language")):
            found = self.pages(de=("/drivers/de/", new))
            self.assertEqual(len(found), 1, new)
            self.assertIn(word, found[0])
        self.assertEqual(self.pages(de=('href="/drivers/de/"', 'href="/drivers/" hreflang="en"')), [])


if __name__ == "__main__":
    unittest.main()
