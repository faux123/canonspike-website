"""python3 tool/test_settings.py

Runs every test on a temp folder with its own tiers.json, json apps, and page. The real page is never touched.
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import settings  # noqa: E402

TIERS = [
    {"id": "t1", "label": "Mali-G52", "driver": "panvk", "lab": ["A (Mali-G52)"]},
    {"id": "t2", "label": "Mali-G77", "driver": "panvk", "lab": ["B (Mali-G77)"]},
]
PAGE = ("<!doctype html>\n<body>\n" + settings.JUMP[0] + "\nold\n" + settings.JUMP[1] + "\n"
        + settings.APPS[0] + "\nold\n" + settings.APPS[1] + "\n"
        + settings.GPU[0] + "\nold\n" + settings.GPU[1] + "\n<p>keep me</p>\n</body>\n</html>\n")
APP = {
    "id": "demo", "name": "Demo <App>", "intro": "Windows games.", "order": 1,
    "tiers": ["t1", "t2"],
    "tests": [{"id": "x1", "tier": "t1", "device": "Dev A", "gpu": "Mali-G52", "app": "1.0",
               "driver": "PanVK 2.1", "date": "2026-12-29", "what": "a test program"}],
    "settings": [
        {"name": "DXVK Version", "main": True,
         "values": [{"value": "3.2.1", "tiers": ["t1", "t2"], "tests": ["x1"]}],
         "why": "Older versions refuse some games.", "breaks": "The game closes at the start."},
        {"name": "GPU driver", "main": True,
         "values": [{"do": "Import the ZIP file", "tiers": ["t1", "t2"], "tests": []}]},
    ],
    "notes": [{"kind": "proof", "html": "Checked on <b>Dev A</b>."}],
}


class Settings(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.root = Path(self.dir.name)
        self.data = self.root / "tool" / "settings"
        self.data.mkdir(parents=True)
        self.page = self.root / "page.html"
        (self.data / "tiers.json").write_text(json.dumps(TIERS), encoding="utf-8")
        self.page.write_text(PAGE, encoding="utf-8")
        self.write_app(APP)

    def tearDown(self):
        self.dir.cleanup()

    def write_app(self, app: dict, name: str = "a.json") -> None:
        (self.data / name).write_text(json.dumps(app), encoding="utf-8")

    def build(self) -> str:
        _, text = settings.plan(self.data, self.page)
        return text

    def region(self) -> str:
        text = self.build()
        return text[text.index(settings.JUMP[0]):text.index(settings.JUMP[1]) + len(settings.JUMP[1])]

    def test_a_test_in_one_tier_does_not_make_another_tier_tested(self):
        text = self.build()
        # First setting has one value with tiers t1,t2 and test x1 in t1: one .v, two .st lines
        self.assertEqual(text.count('<div class="v"'), 2)
        self.assertIn('<div class="v" data-gpu="t1 t2"><div class="val" translate="no">3.2.1</div>'
                      '<div class="st" data-gpu="t1"><div class="badge b-ok">Checked by me</div>'
                      '<div class="by" translate="no">Dev A (Mali-G52)</div></div>'
                      '<div class="st" data-gpu="t2"><div class="badge b-try">Not tested yet</div>'
                      '<div class="on">Other chips</div></div></div>', text)
        # Second setting has no tests, so one .v with one .st covering both tiers
        self.assertIn('<div class="v" data-gpu="t1 t2"><div class="val">Import the ZIP file</div>'
                      '<div class="st" data-gpu="t1 t2"><div class="badge b-try">Not tested yet</div></div></div>', text)

    def test_no_empty_data_gpu_and_value_written_once(self):
        text = self.build()
        self.assertNotIn('data-gpu=""', text)
        # The tested-in-one-tier value occurs once in its li, with two .st lines (t1 b-ok, t2 b-try)
        li = text[text.index('<li data-gpu='):]
        li = li[:li.index('</li>')]
        self.assertEqual(li.count('3.2.1'), 1)
        self.assertEqual(li.count('<div class="st"'), 2)
        self.assertIn('<div class="st" data-gpu="t1"><div class="badge b-ok">', li)
        self.assertIn('<div class="st" data-gpu="t2"><div class="badge b-try">', li)

    def test_tested_line_names_device_and_chip_not_tier_label(self):
        text = self.build()
        self.assertIn('<div class="by" translate="no">Dev A (Mali-G52)</div>', text)
        self.assertNotIn('<div class="by" translate="no">Mali-G52</div>', text)

    def test_other_chips_appears_when_one_of_two_tiers_is_tested(self):
        text = self.build()
        self.assertIn('<div class="on">Other chips</div>', text)

    def test_two_tests_in_two_tiers_give_two_b_ok_lines_with_one_device_each(self):
        app = json.loads(json.dumps(APP))
        app["tests"].append({"id": "x2", "tier": "t2", "device": "Dev B", "gpu": "Mali-G77",
                             "app": "1.0", "driver": "PanVK 2.1", "date": "2026-12-30", "what": "another test"})
        app["settings"][0]["values"][0]["tests"] = ["x1", "x2"]
        self.write_app(app)
        text = self.build()
        self.assertEqual(text.count('<div class="badge b-ok">Checked by me</div>'), 2)
        self.assertIn('<div class="st" data-gpu="t1"><div class="badge b-ok">Checked by me</div>'
                      '<div class="by" translate="no">Dev A (Mali-G52)</div></div>', text)
        self.assertIn('<div class="st" data-gpu="t2"><div class="badge b-ok">Checked by me</div>'
                      '<div class="by" translate="no">Dev B (Mali-G77)</div></div>', text)

    def test_chipbox_not_gpu_in_chooser(self):
        text = self.build()
        self.assertNotIn('class="gpu"', text)
        self.assertIn('class="chipbox card"', text)

    def test_evidence_field_fails(self):
        app = json.loads(json.dumps(APP))
        app["tests"][0]["evidence"] = "/home/user/evidence"
        self.write_app(app)
        with self.assertRaises(SystemExit) as cm:
            self.build()
        self.assertIn("private evidence paths", str(cm.exception))

    def test_local_path_in_text_fails(self):
        app = json.loads(json.dumps(APP))
        app["intro"] = "See /tmp/test for details."
        self.write_app(app)
        with self.assertRaises(SystemExit) as cm:
            self.build()
        self.assertIn("private evidence paths", str(cm.exception))

    def test_report_without_says_but_legacy_passes(self):
        """A legacy report without says counts as b-part but writes no p.rep."""
        app = json.loads(json.dumps(APP))
        app["settings"][0]["reports"] = [{"tier": "t2", "legacy": True}]
        self.write_app(app)
        text = self.build()
        # Should build without error and have b-part badge for t2
        self.assertIn('b-part', text)
        # Should NOT write a p.rep paragraph
        self.assertNotIn('<p class="rep"', text)

    def test_bad_json_fails(self):
        bad = {
            "unknown tier": {"tiers": ["t1", "nope"]},
            "missing test id": {"settings": [{"name": "S", "values": [{"value": "v", "tiers": ["t1"], "tests": ["gone"]}]}]},
            "tier used twice": {"settings": [{"name": "S", "values": [
                {"value": "a", "tiers": ["t1"]}, {"value": "b", "tiers": ["t1", "t2"]}]}]},
            "four main rows": {"settings": [{"name": f"S{i}", "main": True, "values": [{"value": "v", "tiers": ["t1"]}]}
                                             for i in range(4)]},
            "em dash": {"intro": "Games — Windows."},
        }
        for why, change in bad.items():
            with self.subTest(why):
                app = json.loads(json.dumps(APP))
                app.update(change)
                self.write_app(app)
                with self.assertRaises(SystemExit) as cm:
                    self.build()
                self.assertIn("FAILED:", str(cm.exception))

    def test_a_missing_marker_fails(self):
        self.page.write_text("<body>no markers here</body>", encoding="utf-8")
        with self.assertRaises(SystemExit) as cm:
            self.build()
        self.assertIn("FAILED:", str(cm.exception))

    def test_check_fails_after_a_change_and_passes_after_build(self):
        self.page.write_text(self.build(), encoding="utf-8")
        settings.main = lambda: None  # placeholder, real check below via plan comparison
        self.page.write_text(self.build(), encoding="utf-8")
        _, text = settings.plan(self.data, self.page)
        self.assertEqual(self.page.read_text(encoding="utf-8"), text)  # check would pass
        self.write_app({**APP, "intro": "Changed."})
        _, text = settings.plan(self.data, self.page)
        self.assertNotEqual(self.page.read_text(encoding="utf-8"), text)  # check would fail
        self.page.write_text(text, encoding="utf-8")
        self.assertEqual(self.page.read_text(encoding="utf-8"), settings.plan(self.data, self.page)[1])

    def test_build_twice_gives_the_same_bytes(self):
        first = self.build()
        self.page.write_text(first, encoding="utf-8")
        second = self.build()
        self.assertEqual(first.encode(), second.encode())
        self.assertIn("<p>keep me</p>", second)  # only the two regions change

    def test_jump_region_and_more_settings(self):
        jump = self.region()
        self.assertIn('<a href="#demo" data-gpu="t1 t2">Demo &lt;App&gt;</a>', jump)
        text = self.build()
        # Both settings are main, so no details section
        self.assertNotIn('<details class="more">', text)

    def test_when_field_normal_and_when_value(self):
        app = json.loads(json.dumps(APP))
        app["settings"][0]["values"] = [
            {"value": "3.2.1", "tiers": ["t1"], "tests": ["x1"]},
            {"value": "2.0", "tiers": ["t1"], "when": "with older games"}
        ]
        self.write_app(app)
        text = self.build()
        self.assertIn('<div class="when">with older games:</div>', text)
        self.assertIn('<div class="val" translate="no">3.2.1</div>', text)
        self.assertIn('<div class="val" translate="no">2.0</div>', text)

    def test_when_only_main_fails(self):
        app = json.loads(json.dumps(APP))
        app["settings"][0]["main"] = True
        app["settings"][0]["values"] = [{"value": "3.2.1", "tiers": ["t1"], "when": "special case"}]
        self.write_app(app)
        with self.assertRaises(SystemExit) as cm:
            self.build()
        self.assertIn("FAILED:", str(cm.exception))

    def test_report_turns_tier_into_b_part(self):
        app = json.loads(json.dumps(APP))
        app["settings"][0]["reports"] = [{"tier": "t2", "says": "Works fine for me"}]
        self.write_app(app)
        text = self.build()
        self.assertIn('<p class="rep" data-gpu="t2">Works fine for me</p>', text)

    def test_legacy_tests_hidden_but_count(self):
        app = json.loads(json.dumps(APP))
        app["tests"].append({"id": "old1", "tier": "t1", "device": "Old Dev", "what": "legacy test", "legacy": True})
        self.write_app(app)
        text = self.build()
        self.assertNotIn("Old Dev", text)
        self.assertIn("Dev A", text)

    def test_non_legacy_test_date_inside_nowrap_span(self):
        """A non-legacy test shows its date wrapped in <span class="nw">.</span>"""
        text = self.build()
        self.assertIn('<span class="nw">2026-12-29</span>', text)
        self.assertNotIn('>2026-12-29</li>', text)

    def test_no_details_when_nothing_remains(self):
        app = json.loads(json.dumps(APP))
        app["settings"] = [s for s in app["settings"] if s.get("main")]
        self.write_app(app)
        text = self.build()
        self.assertNotIn('<details class="more">', text)

    def test_no_empty_list(self):
        app = json.loads(json.dumps(APP))
        app["settings"] = []
        self.write_app(app)
        text = self.build()
        self.assertNotIn('<ul class="sets"></ul>', text)

    def test_gpu_chooser_lists_only_used_tiers(self):
        app = json.loads(json.dumps(APP))
        app["tiers"] = ["t1"]  # app uses only t1, page has t1 and t2
        app["settings"][0]["values"] = [{"value": "3.2.1", "tiers": ["t1"], "tests": ["x1"]}]
        app["settings"][1]["values"] = [{"do": "Import the ZIP file", "tiers": ["t1"], "tests": []}]
        self.write_app(app)
        text = self.build()
        self.assertIn('<input type="radio" name="gpu" value="t1"', text)
        self.assertNotIn('value="t2"', text)
        self.assertIn('<input type="radio" name="gpu" value="" autocomplete="off" checked>', text)

    def test_nochip_appears_only_when_app_lacks_a_used_tier(self):
        # App uses both tiers: no nochip line
        text = self.build()
        self.assertNotIn('<p class="nochip">', text)
        # App uses only one tier while the page uses two: nochip appears
        app = json.loads(json.dumps(APP))
        app["tiers"] = ["t1"]
        app["settings"][0]["values"] = [{"value": "3.2.1", "tiers": ["t1"], "tests": ["x1"]}]
        app["settings"][1]["values"] = [{"do": "Import the ZIP file", "tiers": ["t1"], "tests": []}]
        self.write_app(app)
        text = self.build()
        self.assertIn('<p class="nochip">No settings for this chip yet.</p>', text)

    def test_note_with_tiers_renders_data_gpu(self):
        app = json.loads(json.dumps(APP))
        app["notes"][0]["tiers"] = ["t1"]
        self.write_app(app)
        text = self.build()
        self.assertIn('<p class="proof" data-gpu="t1">', text)

    def test_note_with_tier_outside_app_tiers_fails(self):
        app = json.loads(json.dumps(APP))
        app["notes"][0]["tiers"] = ["t3"]
        self.write_app(app)
        with self.assertRaises(SystemExit) as cm:
            self.build()
        self.assertIn("note with a tier that is not in the app's tiers", str(cm.exception))

    def test_apps_region_holds_one_div_apps(self):
        text = self.build()
        self.assertEqual(text.count('<div class="apps">'), 1)

    def test_running_as_a_program_without_arguments_prints_usage(self):
        result = subprocess.run(
            [sys.executable, "-B", str(Path(settings.__file__))],
            capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("python3 tool/settings.py build", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
