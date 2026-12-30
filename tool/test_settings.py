"""python3 tool/test_settings.py

Runs every test on a temp folder with its own tiers.json, json apps, and page. The real page is never touched.
"""
import json
import re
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
    {"id": "t3", "label": "Adreno 6xx", "driver": "turnip", "lab": ["C (Adreno 650)"]},
]
PANVK_URL = "https://github.com/faux123/panvk-faux123-driver-ace/releases"
TURNIP_URL = "https://github.com/faux123/turnip-faux123-driver/releases"
PAGE = ("<!doctype html>\n<body>\n" + settings.JUMP[0] + "\nold\n" + settings.JUMP[1] + "\n"
        + settings.APPS[0] + "\nold\n" + settings.APPS[1] + "\n"
        + settings.GPU[0] + "\nold\n" + settings.GPU[1] + "\n<p>keep me</p>\n</body>\n</html>\n")
APP = {
    "id": "demo", "name": "Demo <App>", "intro": "Windows games.", "order": 1, "mark": "D",
    "tiers": ["t1", "t2"],
    "tests": [{"id": "x1", "tier": "t1", "device": "Dev A", "gpu": "Mali-G52", "app": "1.0",
               "driver": "PanVK 2.1", "date": "2026-12-29", "what": "a test program"}],
    "settings": [
        {"name": "DXVK Version", "main": True,
         "values": [{"value": "3.2.1", "tiers": ["t1", "t2"], "tests": ["x1"]}],
         "why": "Older versions refuse some games.", "breaks": "The game closes at the start."},
        {"name": "GPU driver", "main": True, "group": "driver",
         "values": [{"do": "Import the ZIP file", "tiers": ["t1", "t2"], "tests": []}]},
    ],
    "notes": [{"kind": "proof", "html": "Checked on <b>Dev A</b>."}],
}


def articles(text: str) -> list[tuple[str, str]]:
    """(app id, article html) for every article in the built page."""
    out = []
    for m in re.finditer(r'<article class="emu k-([\w-]+)"[^>]*>', text):
        end = text.index("</article>", m.end())
        out.append((m.group(1), text[m.end():end]))
    return out


def proofs(article: str) -> list[tuple[str, str]]:
    """(status, data-gpu ids) for every proof details of one article."""
    return [(m.group(1), m.group(2).split())
            for m in re.finditer(r'<details class="proof (\w+)" data-gpu="([^"]*)"', article)]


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

    def article(self, app_id: str = "demo") -> str:
        for aid, html in articles(self.build()):
            if aid == app_id:
                return html
        self.fail(f"no article for {app_id}")

    def test_rail_link_has_mark_name_and_kind(self):
        jump = self.region()
        self.assertIn('<a class="k-demo" href="#demo" data-gpu="t1 t2">'
                      '<i aria-hidden="true" translate="no">D</i>'
                      '<span><b translate="no">Demo &lt;App&gt;</b><small>Windows games</small></span></a>', jump)

    def test_download_links_have_the_right_tiers(self):
        art = self.article()
        self.assertIn(f'<a class="dl" data-gpu="t1 t2" href="{PANVK_URL}" rel="noopener">', art)
        self.assertIn("<span>Download PanVK</span></a>", art)
        self.assertNotIn("Download Turnip", art)  # the app has no turnip tier
        app = json.loads(json.dumps(APP))
        app["tiers"] = ["t1", "t3"]
        app["settings"][0]["values"][0]["tiers"] = ["t1", "t3"]  # value tiers must stay inside the app tiers
        app["settings"][1]["values"][0]["tiers"] = ["t1", "t3"]
        self.write_app(app)
        art = self.article()
        self.assertIn(f'<a class="dl" data-gpu="t1" href="{PANVK_URL}" rel="noopener">', art)
        self.assertIn(f'<a class="dl" data-gpu="t3" href="{TURNIP_URL}" rel="noopener">', art)
        self.assertIn("<span>Download Turnip</span></a>", art)

    def test_steps_split_the_menu_path_at_commas(self):
        app = json.loads(json.dumps(APP))
        app["settings"][1]["path"] = "Settings, Graphics"
        self.write_app(app)
        art = self.article()
        self.assertIn('<ol class="how" data-gpu="t1 t2">'
                      '<li><span>Download the ZIP, don\'t unpack it</span></li>'
                      '<li><span>Open <b translate="no">Demo &lt;App&gt; › Settings › Graphics › GPU driver</b></span></li>'
                      '<li><span>Import the ZIP file</span></li>'
                      '</ol>', art)

    def test_app_without_a_driver_setting_gets_the_three_general_steps(self):
        app = json.loads(json.dumps(APP))
        app["settings"] = [s for s in app["settings"] if s.get("group") != "driver"]
        self.write_app(app)
        art = self.article()
        self.assertIn('<ol class="how" data-gpu="t1 t2">'
                      '<li><span>Download the ZIP, don\'t unpack it</span></li>'
                      '<li><span>Choose it in the app\'s driver setting</span></li>'
                      '<li><span>Start your game again</span></li>'
                      '</ol>', art)

    def test_segmented_control_for_few_short_options(self):
        app = json.loads(json.dumps(APP))
        app["settings"][0] = {"name": "GPU Mode", "main": False, "path": "Settings, Graphics",
                              "options": ["Fast", "Accurate"],
                              "values": [{"value": "Fast", "tiers": ["t1", "t2"], "tests": ["x1"],
                                          "when": "If effects are missing"},
                                         {"value": "Accurate", "tiers": ["t1", "t2"], "tests": [],
                                          "when": "If a game is too slow"}]}
        self.write_app(app)
        art = self.article()
        self.assertIn('<div class="seg" translate="no"><b>Fast</b><span aria-hidden="true">Accurate</span></div>', art)
        self.assertIn('<div class="seg" translate="no"><span aria-hidden="true">Fast</span><b>Accurate</b></div>', art)

    def test_field_pick_for_many_options(self):
        app = json.loads(json.dumps(APP))
        app["settings"][0] = {"name": "FEXCore Preset", "main": True,
                              "options": ["Compatibility", "Performance", "Intermediate", "Extreme"],
                              "values": [{"value": "Intermediate", "tiers": ["t1", "t2"], "tests": []}]}
        self.write_app(app)
        art = self.article()
        self.assertIn('<div class="field pick" translate="no"><b>Intermediate</b></div>', art)

    def test_switch_for_on_and_off(self):
        app = json.loads(json.dumps(APP))
        app["settings"][0] = {"name": "Disk shader cache", "main": False,
                              "values": [{"do": "On", "tiers": ["t1", "t2"], "tests": [],
                                          "when": "If effects are missing"},
                                         {"do": "Off", "tiers": ["t1", "t2"], "tests": [],
                                          "when": "If a game is too slow"}]}
        self.write_app(app)
        art = self.article()
        self.assertIn('<div class="row tog" data-gpu="t1 t2"><div class="what">'
                      '<h6 translate="no">Disk shader cache</h6></div>'
                      '<div class="sw on"><span>On</span></div></div>', art)
        self.assertIn('<div class="row tog" data-gpu="t1 t2"><div class="what">'
                      '<h6 translate="no">Disk shader cache</h6></div>'
                      '<div class="sw off"><span>Off</span></div></div>', art)

    def test_value_with_when_lands_only_in_ans_with_one_fix_button(self):
        app = json.loads(json.dumps(APP))
        app["settings"][0]["values"] = [
            {"value": "3.2.1", "tiers": ["t1", "t2"], "tests": ["x1"]},
            {"value": "2.0", "tiers": ["t1", "t2"], "when": "If effects are missing"},
        ]
        self.write_app(app)
        art = self.article()
        self.assertIn('<section class="wrong" data-gpu="t1 t2"><h4>Something not right?</h4>'
                      '<div class="fix"><button type="button" aria-expanded="false" aria-controls="demo-effects" '
                      'data-gpu="t1 t2">', art)
        self.assertIn('<span>Effects are missing</span></button></div>', art)
        self.assertIn('<div class="ans" id="demo-effects" data-gpu="t1 t2"><h5>Effects are missing</h5>'
                      '<div class="row" data-gpu="t1 t2"><div class="what">'
                      '<h6 translate="no">DXVK Version</h6>'
                      '<p>Older versions refuse some games.</p>'
                      '<p>The game closes at the start.</p></div>'
                      '<div class="field" translate="no"><b>2.0</b></div></div></div>'
                      '</section>', art)
        # 2.0 appears in the .ans row and in the proof details (once for t1, once for t2)
        self.assertGreaterEqual(art.count("2.0"), 1)
        self.assertEqual(art.count('aria-controls="demo-effects"'), 1)  # one button per symptom
        # The first value has no when, so it appears in a main section
        self.assertIn('<section class="set"', art)

    def test_two_whens_of_the_same_symptom_give_one_button(self):
        app = json.loads(json.dumps(APP))
        app["settings"][0]["values"] = [
            {"value": "3.2.1", "tiers": ["t1"], "tests": ["x1"]},
            {"value": "2.0", "tiers": ["t1"], "when": "If effects are missing"},
            {"value": "1.10.3", "tiers": ["t2"], "when": "If effects are missing"},
        ]
        self.write_app(app)
        art = self.article()
        self.assertEqual(art.count('aria-controls="demo-effects"'), 1)
        self.assertEqual(art.count('<div class="ans" id="demo-effects"'), 1)
        self.assertIn('<div class="ans" id="demo-effects" data-gpu="t1 t2"><h5>Effects are missing</h5>', art)
        self.assertEqual(art.count('<h6 translate="no">DXVK Version</h6>'), 2)  # both rows in the one .ans

    def test_unknown_when_fails(self):
        app = json.loads(json.dumps(APP))
        app["settings"][0]["values"].append({"value": "2.0", "tiers": ["t1"], "when": "If the moon is full"})
        self.write_app(app)
        with self.assertRaises(SystemExit) as cm:
            self.build()
        self.assertIn("not in SYMPTOMS", str(cm.exception))

    def test_option_missing_fails(self):
        app = json.loads(json.dumps(APP))
        app["settings"][0]["options"] = ["Fast", "Accurate"]
        self.write_app(app)
        with self.assertRaises(SystemExit) as cm:
            self.build()
        self.assertIn("not in options", str(cm.exception))

    def test_mark_missing_fails(self):
        app = json.loads(json.dumps(APP))
        del app["mark"]
        self.write_app(app)
        with self.assertRaises(SystemExit) as cm:
            self.build()
        self.assertIn("mark", str(cm.exception))

    def test_measured_without_from_fails(self):
        app = json.loads(json.dumps(APP))
        app["settings"][0]["measured"] = [{"to": "2.0", "before": [30, 31, 32], "after": [40, 41, 42]}]
        self.write_app(app)
        with self.assertRaises(SystemExit) as cm:
            self.build()
        self.assertIn("no from or to", str(cm.exception))

    def test_bars_fps_median_numbers_and_best_on_the_faster_row(self):
        app = json.loads(json.dumps(APP))
        app["settings"][0]["measured"] = [{"test": "x1", "from": "3.2.1", "to": "2.0", "value": "3.2.1",
                                           "before": [8.88, 8.93, 8.84], "after": [6.76, 6.83, 6.74]}]
        self.write_app(app)
        art = self.article()
        self.assertIn('<div class="meas"><div class="bar best"><span translate="no">3.2.1</span>'
                      '<svg aria-hidden="true"><rect width="100%" height="100%" rx="4"/></svg>'
                      '<b translate="no">8.9 FPS</b></div>'
                      '<div class="bar"><span translate="no">2.0</span>'
                      '<svg aria-hidden="true"><rect width="76%" height="100%" rx="4"/></svg>'
                      '<b translate="no">6.8 FPS</b></div>'
                      '<p class="from-dev"><span>Measured in one game</span> · '
                      '<span translate="no">Dev A (Mali-G52)</span></p></div>', art)
        self.assertNotIn("Work for the graphics chip", art)  # fps has no header

    def test_bars_other_metric_gives_100_percent_and_best_on_the_lower_one(self):
        app = json.loads(json.dumps(APP))
        app["settings"][0]["measured"] = [{"test": "x1", "metric": "ms", "from": "High", "to": "Low",
                                           "value": "3.2.1",
                                           "before": [10.0, 10.1, 9.9], "after": [4.8, 4.9, 4.7]}]
        self.write_app(app)
        art = self.article()
        self.assertIn('<div class="meas"><p>Work for the graphics chip, less is better</p>'
                      '<div class="bar"><span translate="no">High</span>'
                      '<svg aria-hidden="true"><rect width="100%" height="100%" rx="4"/></svg>'
                      '<b translate="no">100%</b></div>'
                      '<div class="bar best"><span translate="no">Low</span>'
                      '<svg aria-hidden="true"><rect width="48%" height="100%" rx="4"/></svg>'
                      '<b translate="no">48%</b></div>', art)

    def test_proofs_tested_tier_ok(self):
        art = self.article()
        self.assertIn('<details class="proof ok" data-gpu="t1"><summary>'
                      '<span>Tested on <span translate="no">Dev A (Mali-G52)</span></span> '
                      '<span class="lk">Details</span></summary>'
                      '<ul><li class="no"><b translate="no">GPU driver</b><em>Not tested yet</em></li>'
                      '<li class="ok"><b translate="no">DXVK Version</b>'
                      '<span translate="no">3.2.1</span><em>Checked by me</em></li></ul>'
                      '<p>Checked on <b>Dev A</b>.</p>'
                      '<p class="with" translate="no">Dev A (Mali-G52) · Demo &lt;App&gt; 1.0 · '
                      'PanVK 2.1 · <span class="nw">2026-12-29</span></p></details>', art)

    def test_proofs_reported_tier_part(self):
        app = json.loads(json.dumps(APP))
        app["settings"][0]["reports"] = [{"tier": "t2", "says": "Works fine for me"}]
        self.write_app(app)
        art = self.article()
        self.assertIn('<details class="proof part" data-gpu="t2"><summary>'
                      '<span>Players use it, not tested by me yet</span> '
                      '<span class="lk">Details</span></summary>', art)
        self.assertIn('<li class="part"><b translate="no">DXVK Version</b>'
                      '<span translate="no">3.2.1</span><em>Players report it</em></li>', art)
        self.assertIn('<p>Works fine for me</p>', art)

    def test_proofs_untested_tier_no(self):
        app = json.loads(json.dumps(APP))
        app["tiers"] = ["t1", "t2", "t3"]
        self.write_app(app)
        art = self.article()
        self.assertIn('<details class="proof no" data-gpu="t3"><summary>'
                      '<span>Not tested on this chip yet</span> '
                      '<span class="lk">Details</span></summary>', art)
        self.assertIn('<li class="no"><b translate="no">DXVK Version</b>'
                      '<span translate="no">3.2.1</span><em>Not tested yet</em></li>', art)

    def test_proofs_equal_tiers_merged_into_one_details(self):
        app = {
            "id": "demo", "name": "Demo <App>", "intro": "Windows games.", "order": 1, "mark": "D",
            "tiers": ["t1", "t2", "t3"],
            "tests": [],
            "settings": [
                {"name": "DXVK Version", "main": True,
                 "values": [{"value": "3.2.1", "tiers": ["t1", "t2"], "tests": []}]},
                {"name": "GPU driver", "main": True,
                 "values": [{"value": "Turnip", "tiers": ["t3"], "tests": []}]},
            ],
            "notes": [],
        }
        self.write_app(app)
        art = self.article()
        self.assertEqual(art.count('<details class="proof'), 2)  # t1+t2 merged, t3 alone
        self.assertIn('<details class="proof no" data-gpu="t1 t2"><summary>', art)
        self.assertEqual(len(proofs(art)), 2)

    def test_order_of_data_gpu_tiers_follows_the_app(self):
        app = json.loads(json.dumps(APP))
        app["tiers"] = ["t2", "t1", "t3"]
        app["tests"] = [{"id": "x1", "tier": "t2", "device": "Dev B", "gpu": "Mali-G77", "app": "1.0",
                         "driver": "PanVK 2.1", "date": "2026-12-29", "what": "a test program"}]
        app["settings"][0]["values"] = [{"value": "3.2.1", "tiers": ["t2", "t1", "t3"], "tests": ["x1"]}]
        # Make t1 and t3 have identical html so they merge
        app["settings"][1]["values"][0]["tiers"] = ["t2", "t1", "t3"]
        self.write_app(app)
        art = self.article()
        self.assertEqual(proofs(art), [("ok", ["t2"]), ("no", ["t1", "t3"])])  # app order, not test order
        self.assertIn('<div class="row" data-gpu="t2 t1 t3">', art)  # rows keep the app order too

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
        """A legacy report without says counts as part but writes no says paragraph."""
        app = json.loads(json.dumps(APP))
        app["settings"][0]["reports"] = [{"tier": "t2", "legacy": True}]
        self.write_app(app)
        art = self.article()
        self.assertIn('<details class="proof part" data-gpu="t2">', art)
        self.assertNotIn("<p>Works fine for me</p>", art)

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
        self.assertIn("<p>keep me</p>", second)  # only the three regions change

    def test_jump_region_and_more_settings(self):
        jump = self.region()
        self.assertIn('<a class="k-demo" href="#demo" data-gpu="t1 t2">', jump)
        art = self.article()
        # Both settings are main, so no details section
        self.assertNotIn('<details class="more">', art)

    def test_report_turns_tier_into_part(self):
        app = json.loads(json.dumps(APP))
        app["settings"][0]["reports"] = [{"tier": "t2", "says": "Works fine for me"}]
        self.write_app(app)
        art = self.article()
        self.assertIn('<details class="proof part" data-gpu="t2">', art)
        self.assertIn("<p>Works fine for me</p>", art)

    def test_legacy_tests_hidden_but_count(self):
        app = json.loads(json.dumps(APP))
        app["tests"].append({"id": "old1", "tier": "t1", "device": "Old Dev", "what": "legacy test", "legacy": True})
        self.write_app(app)
        art = self.article()
        self.assertNotIn("Old Dev", art)
        self.assertIn("Dev A", art)

    def test_no_details_when_nothing_remains(self):
        app = json.loads(json.dumps(APP))
        app["settings"] = [s for s in app["settings"] if s.get("main")]
        self.write_app(app)
        art = self.article()
        self.assertNotIn('<details class="more">', art)

    def test_no_empty_list(self):
        app = json.loads(json.dumps(APP))
        app["settings"] = []
        self.write_app(app)
        art = self.article()
        self.assertNotIn('<ul class="sets"></ul>', art)

    def test_gpu_chooser_lists_only_used_tiers(self):
        app = json.loads(json.dumps(APP))
        app["tiers"] = ["t1"]  # app uses only t1, page has t1, t2 and t3
        app["settings"][0]["values"][0]["tiers"] = ["t1"]
        app["settings"][1]["values"][0]["tiers"] = ["t1"]
        self.write_app(app)
        text = self.build()
        self.assertIn('<button type="button" data-pick="t1" translate="no"><b>Mali-G52</b><small>PanVK</small></button>', text)
        self.assertNotIn('data-pick="t2"', text)
        self.assertNotIn('data-pick="t3"', text)

    def test_nochip_appears_only_when_app_lacks_a_used_tier(self):
        # App uses all three tiers: no nochip line
        app = json.loads(json.dumps(APP))
        app["tiers"] = ["t1", "t2", "t3"]
        app["settings"][0]["values"][0]["tiers"] = ["t1", "t2", "t3"]
        app["settings"][1]["values"][0]["tiers"] = ["t1", "t2", "t3"]
        self.write_app(app)
        art = self.article()
        self.assertNotIn('<p class="nochip">', art)
        # App uses only one tier while the page uses three: nochip appears
        app = json.loads(json.dumps(APP))
        app["tiers"] = ["t1"]
        app["settings"][0]["values"][0]["tiers"] = ["t1"]
        app["settings"][1]["values"][0]["tiers"] = ["t1"]
        self.write_app(app)
        art = self.article()
        self.assertIn('<p class="nochip">No settings for this chip yet.</p>', art)

    def test_nochip_field_shows_custom_text(self):
        """An app with a nochip field shows that text instead of the default message."""
        app = json.loads(json.dumps(APP))
        app["tiers"] = ["t1"]
        app["settings"][0]["values"][0]["tiers"] = ["t1"]
        app["settings"][1]["values"][0]["tiers"] = ["t1"]
        app["nochip"] = "This app needs an Adreno chip."
        self.write_app(app)
        art = self.article()
        self.assertIn('<p class="nochip">This app needs an Adreno chip.</p>', art)
        self.assertNotIn("No settings for this chip yet.", art)

    def test_nochip_empty_string_fails(self):
        """An app with nochip set to an empty string is refused."""
        app = json.loads(json.dumps(APP))
        app["nochip"] = ""
        self.write_app(app)
        with self.assertRaises(SystemExit) as cm:
            self.build()
        self.assertIn("nochip field", str(cm.exception))

    def test_note_with_tiers_renders_data_gpu(self):
        app = json.loads(json.dumps(APP))
        app["notes"] = [{"kind": "tip", "html": "Checked on <b>Dev A</b>.", "tiers": ["t1"]}]
        self.write_app(app)
        art = self.article()
        self.assertIn('<p class="tip" data-gpu="t1">Checked on <b>Dev A</b>.</p>', art)
        # proof notes go inside proof details, not as tip - check that tip note is not in proof details
        # The proof details should not have the tip note content
        t1_proof = art[art.index('<details class="proof ok" data-gpu="t1">'):art.index('</details>', art.index('<details class="proof ok" data-gpu="t1">'))]
        self.assertNotIn('Checked on <b>Dev A</b>', t1_proof)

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

    def test_two_driver_settings_with_same_tiers_give_one_ol_four_with_four_li(self):
        """Two driver settings with the same tiers group into one <ol class="how four"> with 4 <li>."""
        app = json.loads(json.dumps(APP))
        # Add a second driver setting with the same tiers
        app["settings"].append({
            "name": "GPU driver 2", "main": True, "group": "driver",
            "values": [{"do": "Import the second ZIP file", "tiers": ["t1", "t2"], "tests": []}]
        })
        self.write_app(app)
        art = self.article()
        # Should have one ol with class "how four"
        self.assertIn('<ol class="how four" data-gpu="t1 t2">', art)
        # Should have exactly 4 li elements
        ol_match = re.search(r'<ol class="how four"[^>]*>(.*?)</ol>', art, re.DOTALL)
        self.assertIsNotNone(ol_match)
        ol_content = ol_match.group(1)
        li_count = len(re.findall(r'<li>', ol_content))
        self.assertEqual(li_count, 4)
        # "Download the ZIP" should appear only once
        self.assertEqual(ol_content.count("Download the ZIP"), 1)

    def test_three_main_settings_plus_driver_accepted_four_main_not_driver_refused(self):
        """An app with 3 main settings plus a main driver setting is accepted; 4 main settings that are not driver is refused."""
        # Test 1: 3 main settings + 1 main driver = accepted
        app = json.loads(json.dumps(APP))
        app["settings"] = [
            {"name": "Setting 1", "main": True, "values": [{"value": "v1", "tiers": ["t1"], "tests": []}]},
            {"name": "Setting 2", "main": True, "values": [{"value": "v2", "tiers": ["t1"], "tests": []}]},
            {"name": "Setting 3", "main": True, "values": [{"value": "v3", "tiers": ["t1"], "tests": []}]},
            {"name": "GPU driver", "main": True, "group": "driver", "values": [{"do": "Import ZIP", "tiers": ["t1"], "tests": []}]},
        ]
        self.write_app(app)
        # Should not raise an error
        art = self.article()
        # Check that the article was built successfully by looking for a known element
        self.assertIn('<div class="id">', art)

        # Test 2: 4 main settings (not driver) = refused
        app["settings"] = [
            {"name": f"Setting {i}", "main": True, "values": [{"value": f"v{i}", "tiers": ["t1"], "tests": []}]}
            for i in range(1, 5)
        ]
        self.write_app(app)
        with self.assertRaises(SystemExit) as cm:
            self.build()
        self.assertIn("more than 3 settings with main true", str(cm.exception))

    def test_running_as_a_program_without_arguments_prints_usage(self):
        result = subprocess.run(
            [sys.executable, "-B", str(Path(settings.__file__))],
            capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("python3 tool/settings.py build", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
