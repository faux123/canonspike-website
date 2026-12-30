"""python3 tool/test_i18n_sync.py"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class I18nSync(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.root = Path(self.dir.name)

        # Copy the tool, i18n, and drivers folders
        repo = Path(__file__).resolve().parent.parent
        shutil.copytree(repo / "tool", self.root / "tool")
        shutil.copytree(repo / "i18n", self.root / "i18n")
        shutil.copytree(repo / "drivers", self.root / "drivers")

        self.i18n_py = self.root / "tool" / "i18n.py"
        self.settings_html = self.root / "drivers" / "settings" / "index.html"
        self.en_txt = self.root / "i18n" / "en.txt"
        self.de_txt = self.root / "i18n" / "de.txt"

        # Read initial state
        self.initial_en = self.en_txt.read_text(encoding="utf-8").split("\n")
        self.initial_en = self.initial_en[:-1] if self.initial_en and self.initial_en[-1] == "" else self.initial_en
        self.initial_de = self.de_txt.read_text(encoding="utf-8").split("\n")
        self.initial_de = self.initial_de[:-1] if self.initial_de and self.initial_de[-1] == "" else self.initial_de

        # Build a map of English to German before changes
        self.en_to_de_before = dict(zip(self.initial_en, self.initial_de))

    def tearDown(self):
        self.dir.cleanup()

    def run_i18n(self, *args):
        """Run i18n.py with the given arguments."""
        result = subprocess.run(
            [sys.executable, "-B", str(self.i18n_py)] + list(args),
            cwd=self.root,
            capture_output=True,
            text=True,
        )
        return result

    def insert_paragraph_in_middle(self):
        """Insert a new paragraph in the middle of settings/index.html."""
        html = self.settings_html.read_text(encoding="utf-8")
        # Find a good insertion point - after the first <section>
        lines = html.split("\n")
        insert_at = 50  # Arbitrary middle point
        new_para = '<p>This is a new paragraph inserted for testing sync.</p>'
        lines.insert(insert_at, new_para)
        self.settings_html.write_text("\n".join(lines), encoding="utf-8")

    def remove_paragraph(self):
        """Remove a paragraph from settings/index.html."""
        html = self.settings_html.read_text(encoding="utf-8")
        # Remove the paragraph we inserted
        html = html.replace('<p>This is a new paragraph inserted for testing sync.</p>\n', '')
        self.settings_html.write_text(html, encoding="utf-8")

    def test_trim_half_tags_both_edges(self):
        """Half tags at the start and end are cut off."""
        sys.path.insert(0, str(self.root / "tool"))
        import i18n

        # Half tag at start: <span>Open (closing tag not in piece)
        text1 = 'xx<span>Open'
        result1 = i18n.trim(text1, 2, 13)
        piece1 = text1[result1[0]:result1[1]]
        self.assertEqual(piece1, 'Open')

        # Half tag at end: Close</span> (opening tag not in piece)
        text2 = 'Close</span>xx'
        result2 = i18n.trim(text2, 0, 12)
        piece2 = text2[result2[0]:result2[1]]
        self.assertEqual(piece2, 'Close')

    def test_trim_bare_wrapper_vs_class(self):
        """A bare <span> wrapper is cut, but <span class="x"> stays."""
        sys.path.insert(0, str(self.root / "tool"))
        import i18n

        # Bare span wrapping everything - should be cut
        text1 = 'xx<span>text</span>'
        result1 = i18n.trim(text1, 2, 19)
        piece1 = text1[result1[0]:result1[1]]
        self.assertEqual(piece1, 'text')

        # Span with class - should stay
        text2 = 'xx<span class="x">text</span>yy'
        result2 = i18n.trim(text2, 2, 29)
        piece2 = text2[result2[0]:result2[1]]
        self.assertEqual(piece2, '<span class="x">text</span>')

    def test_trim_preserves_inline_tags(self):
        """'<b>x</b> y' and '<a href="/">x</a>' stay as they are."""
        sys.path.insert(0, str(self.root / "tool"))
        import i18n

        # <b>x</b> y - should stay
        text1 = 'xx<b>x</b> y'
        result1 = i18n.trim(text1, 2, 12)
        piece1 = text1[result1[0]:result1[1]]
        self.assertEqual(piece1, '<b>x</b> y')

        # <a href="/">x</a> - should stay
        text2 = 'xx<a href="/">x</a>'
        result2 = i18n.trim(text2, 2, 19)
        piece2 = text2[result2[0]:result2[1]]
        self.assertEqual(piece2, '<a href="/">x</a>')

    def test_sync_keeps_old_translations_in_right_place(self):
        """Insert a paragraph, run sync, verify old translations are kept."""
        self.insert_paragraph_in_middle()

        result = self.run_i18n("sync")
        self.assertEqual(result.returncode, 0, f"sync failed: {result.stderr}")

        # Read the new state
        new_en = self.en_txt.read_text(encoding="utf-8").split("\n")
        new_en = new_en[:-1] if new_en and new_en[-1] == "" else new_en
        new_de = self.de_txt.read_text(encoding="utf-8").split("\n")
        new_de = new_de[:-1] if new_de and new_de[-1] == "" else new_de

        # Build a map of English to German after changes
        en_to_de_after = dict(zip(new_en, new_de))

        # All old translations should still be there
        for en_line, de_line in self.en_to_de_before.items():
            self.assertIn(en_line, en_to_de_after, f"English line missing after sync: {en_line}")
            self.assertEqual(en_to_de_after[en_line], de_line,
                           f"Translation changed for: {en_line}")

        # Exactly one new line should be marked
        marked = [line for line in new_de if line.startswith("!! ")]
        self.assertEqual(len(marked), 1, f"Expected 1 marked line, got {len(marked)}")
        self.assertIn("This is a new paragraph inserted for testing sync.", marked[0])

    def test_build_fails_with_untranslated_marker(self):
        """After sync, build should fail because of the !! marker."""
        self.insert_paragraph_in_middle()
        result = self.run_i18n("sync")
        self.assertEqual(result.returncode, 0)

        result = self.run_i18n("build")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("is not translated yet", result.stderr)

    def test_build_draft_works(self):
        """After sync, build --draft should work and use English text."""
        self.insert_paragraph_in_middle()
        result = self.run_i18n("sync")
        self.assertEqual(result.returncode, 0)

        result = self.run_i18n("build", "--draft")
        self.assertEqual(result.returncode, 0, f"build --draft failed: {result.stderr}")
        self.assertIn("lines still in English", result.stdout)

    def test_check_rejects_draft(self):
        """check command should not accept --draft."""
        result = self.run_i18n("check", "--draft")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("check does not accept --draft", result.stderr)

    def test_sync_twice_is_stable(self):
        """Running sync twice should not change anything the second time."""
        self.insert_paragraph_in_middle()

        result = self.run_i18n("sync")
        self.assertEqual(result.returncode, 0)

        # Read state after first sync
        en_after_first = self.en_txt.read_text(encoding="utf-8")
        de_after_first = self.de_txt.read_text(encoding="utf-8")

        # Run sync again
        result = self.run_i18n("sync")
        self.assertEqual(result.returncode, 0)

        # Read state after second sync
        en_after_second = self.en_txt.read_text(encoding="utf-8")
        de_after_second = self.de_txt.read_text(encoding="utf-8")

        # Should be identical
        self.assertEqual(en_after_first, en_after_second, "en.txt changed on second sync")
        self.assertEqual(de_after_first, de_after_second, "de.txt changed on second sync")

    def test_removed_paragraph_is_dropped(self):
        """A removed paragraph should be dropped from translations."""
        self.insert_paragraph_in_middle()
        result = self.run_i18n("sync")
        self.assertEqual(result.returncode, 0)

        # Now remove it
        self.remove_paragraph()
        result = self.run_i18n("sync")
        self.assertEqual(result.returncode, 0)
        self.assertIn("dropped 1 lines", result.stdout)

        # The paragraph should be gone
        new_en = self.en_txt.read_text(encoding="utf-8")
        self.assertNotIn("This is a new paragraph inserted for testing sync.", new_en)

    def test_language_file_with_wrong_line_count_fails(self):
        """A language file with one line too few should fail and nothing should be written."""
        self.insert_paragraph_in_middle()

        # Remove a line from de.txt
        de_lines = self.de_txt.read_text(encoding="utf-8").split("\n")
        de_lines = de_lines[:-1] if de_lines and de_lines[-1] == "" else de_lines
        de_lines.pop()  # Remove last line
        self.de_txt.write_text("\n".join(de_lines) + "\n", encoding="utf-8")

        # Save state before
        en_before = self.en_txt.read_text(encoding="utf-8")

        result = self.run_i18n("sync")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("FAILED", result.stderr)

        # en.txt should not have changed
        en_after = self.en_txt.read_text(encoding="utf-8")
        self.assertEqual(en_before, en_after, "en.txt was written despite failure")


if __name__ == "__main__":
    unittest.main()
