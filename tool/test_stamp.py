"""python3 tool/test_stamp.py"""
import tempfile
import unittest
from pathlib import Path

from stamp import stamp


class Stamp(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.root = Path(self.dir.name)
        (self.root / "blog").mkdir()
        (self.root / "a.css").write_text("one")
        (self.root / "b.js").write_text("two")
        self.page = self.root / "blog" / "x.html"

    def tearDown(self):
        self.dir.cleanup()

    def test_local_files_get_a_hash_of_their_content(self):
        html = '<link href="/a.css"><script src="../b.js"></script>'
        self.page.write_text(html)
        self.assertEqual(stamp(self.root), 2)
        first = self.page.read_text()
        self.assertRegex(first, r'^<link href="/a\.css\?v=[0-9a-f]{10}"><script src="\.\./b\.js\?v=[0-9a-f]{10}"></script>$')
        (self.root / "a.css").write_text("changed")
        self.page.write_text(html)
        stamp(self.root)
        second = self.page.read_text()
        self.assertNotEqual(first.split("><")[0], second.split("><")[0])
        self.assertEqual(first.split("><")[1], second.split("><")[1])

    def test_other_addresses_stay(self):
        html = '<script src="https://x.test/c.js"></script><link href="//x.test/c.css"><a href="/a.html">a.css</a>'
        self.page.write_text(html)
        self.assertEqual(stamp(self.root), 0)
        self.assertEqual(self.page.read_text(), html)

    def test_a_missing_file_stops_the_deploy(self):
        self.page.write_text('<link href="/gone.css">')
        with self.assertRaises(SystemExit):
            stamp(self.root)


if __name__ == "__main__":
    unittest.main()
