#!/usr/bin/env python3
"""Build the three generated regions of drivers/settings/index.html from tool/settings/*.json.

    python3 tool/settings.py build   # rewrite the region between <!-- settings:jump --> and <!-- /settings:jump -->,
                                     # the one between <!-- settings:apps --> and <!-- /settings:apps -->,
                                     # and the one between <!-- settings:gpu --> and <!-- /settings:gpu -->
    python3 tool/settings.py check   # fail if the page differs from what build would write

Every tool/settings/*.json except tiers.json and files whose name starts with "_" is one app, sorted by its
"order" field (required, unique). The markup is fixed: one article per app, one <li> per setting, one <div
class="v"> per value and status. Statuses are computed, never typed: a value is checked on a tier when a test
of that value names that tier, reported when a player report names it, and untested otherwise. Standard
library only.
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent
DATA = SITE / "tool" / "settings"
PAGE = SITE / "drivers" / "settings" / "index.html"
JUMP = ("<!-- settings:jump -->", "<!-- /settings:jump -->")
APPS = ("<!-- settings:apps -->", "<!-- /settings:apps -->")
GPU = ("<!-- settings:gpu -->", "<!-- /settings:gpu -->")
BADGES = {"tested": ("b-ok", "Checked by me"), "reported": ("b-part", "Players report it"),
          "untested": ("b-try", "Not tested yet")}
ID_RE = re.compile(r"[a-z0-9-]+\Z")
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}\Z")
TEST_FIELDS = ("device", "gpu", "app", "driver", "date", "what")


def no_dashes(text: str, where: str) -> None:
    if "—" in text or "–" in text:
        sys.exit(f"FAILED: {where} has an em dash or an en dash")


def nowrap_dates(text: str) -> str:
    return re.sub(r"\d{4}-\d\d-\d\d", r'<span class="nw">\g<0></span>', text)


def check_id(value: str, where: str) -> None:
    if not ID_RE.match(value):
        sys.exit(f"FAILED: {where} is not an id of lower-case letters, numbers, and dashes: {value!r}")


def load_tiers(data: Path) -> dict[str, str]:
    tiers = json.loads((data / "tiers.json").read_text(encoding="utf-8"))
    return {t["id"]: t["label"] for t in tiers}


def load_apps(data: Path, labels: dict[str, str]) -> list[dict]:
    apps: list[dict] = []
    for path in sorted(data.glob("*.json")):
        if path.name == "tiers.json" or path.name.startswith("_"):
            continue
        raw = path.read_text(encoding="utf-8")
        if '"evidence"' in raw or '/extra' in raw or '/home/' in raw or '/tmp/' in raw:
            sys.exit(f"FAILED: {path.name}: private evidence paths stay out of this public repository")
        app = json.loads(raw)
        order = app.get("order")
        if not isinstance(order, int) or isinstance(order, bool):
            sys.exit(f"FAILED: {path.name} has no integer field \"order\"")
        if any(a["order"] == order for a in apps):
            sys.exit(f"FAILED: {path.name} repeats order {order}")
        apps.append(app)
    apps.sort(key=lambda a: a["order"])
    for app in apps:
        validate(app, labels)
    return apps


def validate(app: dict, labels: dict[str, str]) -> None:
    name = f"{app.get('id', '?')}.json"
    check_id(app.get("id", ""), name)
    no_dashes(app.get("intro", ""), name)
    tiers = app.get("tiers") or []
    for t in tiers:
        if t not in labels:
            sys.exit(f"FAILED: {name} names the unknown tier {t}")
    tests = {t.get("id"): t for t in app.get("tests", [])}
    if len(tests) != len(app.get("tests", [])):
        sys.exit(f"FAILED: {name} repeats a test id")
    for test in app.get("tests", []):
        where = f"{name}, test {test.get('id')}"
        check_id(test.get("id", ""), where)
        if test.get("tier") not in labels:
            sys.exit(f"FAILED: {where} names the unknown tier {test.get('tier')}")
        if test.get("tier") not in tiers:
            sys.exit(f"FAILED: {where} names the tier {test.get('tier')} which is not in the app's tiers")
        if test.get("legacy"):
            for field in ("id", "tier", "device", "what"):
                if not test.get(field):
                    sys.exit(f"FAILED: {where} has no {field}")
        else:
            for field in TEST_FIELDS:
                if not test.get(field):
                    sys.exit(f"FAILED: {where} has no {field}")
            if not DATE_RE.match(test["date"]):
                sys.exit(f"FAILED: {where} has the date {test['date']}, not YYYY-MM-DD")
        no_dashes(test["what"], where)
    if sum(1 for s in app.get("settings", []) if s.get("main")) > 3:
        sys.exit(f"FAILED: {name} has more than 3 settings with main true")
    for setting in app.get("settings", []):
        where = f"{name}, setting {setting.get('name')}"
        no_dashes(setting.get("name", ""), where)
        no_dashes(setting.get("why", ""), where)
        no_dashes(setting.get("breaks", ""), where)
        seen: set[str] = set()
        values = setting.get("values")
        if not values:
            sys.exit(f"FAILED: {where} has no values")
        for value in values:
            if ("value" in value) == ("do" in value):
                sys.exit(f"FAILED: {where} has a value with neither or both of \"value\" and \"do\"")
            if "value" in value:
                no_dashes(str(value["value"]), where)
            else:
                no_dashes(value["do"], where)
            if "when" in value:
                no_dashes(value["when"], where)
                if value["when"].endswith("."):
                    sys.exit(f"FAILED: {where} has a when field with a period at the end")
            vt = value.get("tiers") or []
            if not vt or not set(vt) <= set(tiers):
                sys.exit(f"FAILED: {where} has values whose tiers are not a non-empty subset of the app tiers")
            for t in vt:
                if t in seen and "when" not in value:
                    sys.exit(f"FAILED: {where} uses the tier {t} in two values")
                seen.add(t)
            for tid in value.get("tests", []):
                if tid not in tests:
                    sys.exit(f"FAILED: {where} names the test id {tid}, which is not there")
                if tests[tid]["tier"] not in vt:
                    sys.exit(f"FAILED: {where} names the test {tid} whose tier {tests[tid]['tier']} is not in the value's tiers")
        if setting.get("main") and all("when" in v for v in values):
            sys.exit(f"FAILED: {where} is a main setting whose values all have when")
        for report in setting.get("reports", []):
            if report.get("tier") not in labels:
                sys.exit(f"FAILED: {where} has a report with the unknown tier {report.get('tier')}")
            if not report.get("says") and not report.get("legacy"):
                sys.exit(f"FAILED: {where} has a report with no says")
            url = report.get("url")
            if url and not url.startswith("https://"):
                sys.exit(f"FAILED: {where} has a report url that is not https")
        for m in setting.get("measured", []):
            if len(m.get("before", [])) < 3 or len(m.get("after", [])) < 3:
                sys.exit(f"FAILED: {where} has a measured row with fewer than 3 numbers before or after")
    # shortcut: notes get only kind and dash checks, upgrade if more note fields appear
    for note in app.get("notes", []):
        if note.get("kind") not in ("proof", "tip", "none"):
            sys.exit(f"FAILED: {name} has a note with the kind {note.get('kind')}")
        no_dashes(note.get("html", ""), name)
        if not set(note.get("tiers", [])) <= set(tiers):
            sys.exit(f"FAILED: {name} has a note with a tier that is not in the app's tiers")


def status_of(setting: dict, value: dict, tier: str, tests: dict) -> str:
    """Computed, never typed: a test or a report counts only for its own tier."""
    if any(tests[t]["tier"] == tier for t in value.get("tests", [])):
        return "tested"
    for report in setting.get("reports", []):
        if report["tier"] == tier and bool(report.get("when")) == ("when" in value):
            return "reported"
    return "untested"


def setting_li(setting: dict, tests: dict, app_tiers: list[str], labels: dict[str, str]) -> str:
    used = {t for v in setting["values"] for t in v["tiers"]}
    rows = [f'<li data-gpu="{" ".join(t for t in app_tiers if t in used)}">'
            f'<span class="set" translate="no">{html.escape(setting["name"])}</span>']
    for value in setting["values"]:
        text = html.escape(str(value["value"])) if "value" in value else value["do"]
        literal = ' translate="no"' if "value" in value else ""
        when = f'<div class="when">{value["when"]}:</div>' if "when" in value else ""
        mine = [t for t in app_tiers if t in value["tiers"]]
        rows.append(f'<div class="v" data-gpu="{" ".join(mine)}">{when}<div class="val"{literal}>{text}</div>')
        states = {s: [t for t in mine if status_of(setting, value, t, tests) == s] for s in BADGES}
        for status, (cls, badge) in BADGES.items():
            tiers = states[status]
            if not tiers:
                continue
            if status == "tested":
                for t in tiers:
                    seen = dict.fromkeys(f'{tests[tid]["device"]} ({tests[tid]["gpu"]})' for tid in value["tests"] if tests[tid]["tier"] == t)
                    on = f'<div class="by" translate="no">{html.escape("; ".join(seen))}</div>'
                    rows.append(f'<div class="st" data-gpu="{t}"><div class="badge {cls}">{badge}</div>{on}</div>')
            elif tiers == app_tiers:
                on = ""
                rows.append(f'<div class="st" data-gpu="{" ".join(tiers)}"><div class="badge {cls}">{badge}</div>{on}</div>')
            elif status == "untested" and mine == app_tiers:
                on = '<div class="on">Other chips</div>'
                rows.append(f'<div class="st" data-gpu="{" ".join(tiers)}"><div class="badge {cls}">{badge}</div>{on}</div>')
            else:
                on = f'<div class="on" translate="no">{"; ".join(labels[t] for t in tiers)}</div>'
                rows.append(f'<div class="st" data-gpu="{" ".join(tiers)}"><div class="badge {cls}">{badge}</div>{on}</div>')
        rows.append("</div>")
    if setting.get("why"):
        rows.append(f"<p>{setting['why']}</p>")
    if setting.get("breaks"):
        rows.append(f'<p class="brk"><b>If you change it:</b> {setting["breaks"]}</p>')
    for report in setting.get("reports", []):
        if report.get("says"):
            link = f' <a href="{html.escape(report["url"])}" rel="noopener">Player report</a>' if report.get("url") else ""
            rows.append(f'<p class="rep" data-gpu="{report["tier"]}">{report["says"]}{link}</p>')
    rows.append("</li>")
    return "".join(rows)


def union(settings: list[dict], app_tiers: list[str]) -> str:
    """The tiers any of these settings is for, in app order: what the chooser filters a whole list by."""
    used = {t for s in settings for v in s["values"] for t in v["tiers"]}
    return " ".join(t for t in app_tiers if t in used)


def sets(settings: list[dict], app: dict, tests: dict, labels: dict[str, str]) -> str:
    items = "".join(setting_li(s, tests, app["tiers"], labels) for s in settings)
    return f'<ul class="sets" data-gpu="{union(settings, app["tiers"])}">{items}</ul>'


def app_article(app: dict, labels: dict[str, str], all_tiers: list[str]) -> str:
    tiers = app["tiers"]
    tests = {t["id"]: t for t in app.get("tests", [])}
    settings = app.get("settings", [])
    main = [s for s in settings if s.get("main")]
    rows = [f'<article class="card emu" id="{app["id"]}" data-gpu="{" ".join(tiers)}">',
            f'<h3><span translate="no">{html.escape(app["name"])}</span></h3>',
            f'<p class="for">{app["intro"]}</p>']
    rest = [s for s in settings if not s.get("main")]
    if main:
        rows.append(sets(main, app, tests, labels))
    if rest and main:
        rows.append(f'<details class="more" data-gpu="{union(rest, tiers)}"><summary>More settings</summary>{sets(rest, app, tests, labels)}</details>')
    elif rest:
        rows.append(sets(rest, app, tests, labels))
    for note in app.get("notes", []):
        only = f' data-gpu="{" ".join(note["tiers"])}"' if note.get("tiers") else ""
        rows.append(f'<p class="{note["kind"]}"{only}>{note["html"]}</p>')
    visible_tests = [t for t in app.get("tests", []) if not t.get("legacy")]
    if visible_tests:
        rows.append(f'<ul class="tests" translate="no" data-gpu="{" ".join(t["tier"] for t in visible_tests)}">')
        for t in visible_tests:
            rows.append(f'<li data-gpu="{t["tier"]}">{html.escape(t["device"])} ({html.escape(t["gpu"])}) · '
                        f'{html.escape(app["name"])} {html.escape(t["app"])} · {nowrap_dates(html.escape(t["driver"]))} · {nowrap_dates(t["date"])}</li>')
        rows.append("</ul>")
    if not set(all_tiers) <= set(tiers):
        rows.append('<p class="nochip">No settings for this chip yet.</p>')
    rows.append("</article>")
    return "\n".join(rows)


def gpu_region(apps: list[dict], labels: dict[str, str]) -> str:
    used = {t for a in apps for t in a["tiers"]}
    picks = ['<label><input type="radio" name="gpu" value="" autocomplete="off" checked><span>All chips</span></label>']
    for t in labels:
        if t in used:
            picks.append(f'<label><input type="radio" name="gpu" value="{t}" autocomplete="off">'
                         f'<span translate="no">{html.escape(labels[t])}</span></label>')
    return "\n".join([
        '<fieldset class="chipbox card">',
        '<legend>Which graphics chip do you have?</legend>',
        '<div class="picks">',
        *picks,
        '</div>',
        '<p>Not sure? The <a href="/drivers/">drivers page</a> lists many devices with their chip.</p>',
        '</fieldset>',
    ])


def regions(apps: list[dict], labels: dict[str, str]) -> tuple[str, str, str]:
    jump = "\n".join(f'<a href="#{a["id"]}" data-gpu="{" ".join(a["tiers"])}">{html.escape(a["name"])}</a>' for a in apps)
    all_tiers = list(labels.keys())
    apps_region = '<div class="apps">\n' + "\n\n".join(app_article(a, labels, all_tiers) for a in apps) + '\n</div>'
    gpu = gpu_region(apps, labels)
    return (JUMP[0] + "\n" + jump + "\n" + JUMP[1],
            APPS[0] + "\n" + apps_region + "\n" + APPS[1],
            GPU[0] + "\n" + gpu + "\n" + GPU[1])


def swap(text: str, markers: tuple[str, str], block: str, page: Path) -> str:
    if text.count(markers[0]) != 1 or text.count(markers[1]) != 1:
        sys.exit(f"FAILED: {page.name} has no single pair of {markers[0]!r} and {markers[1]!r}")
    a = text.index(markers[0])
    b = text.index(markers[1]) + len(markers[1])
    return text[:a] + block + text[b:]


def plan(data: Path, page: Path) -> tuple[Path, str]:
    labels = load_tiers(data)
    text = page.read_text(encoding="utf-8")
    jump, apps, gpu = regions(load_apps(data, labels), labels)
    text = swap(text, JUMP, jump, page)
    text = swap(text, APPS, apps, page)
    return page, swap(text, GPU, gpu, page)


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "build":
        page, text = plan(DATA, PAGE)
        page.write_text(text, encoding="utf-8")
        print(f"{page.relative_to(SITE)}: jump, apps, and gpu regions rebuilt")
    elif mode == "check":
        page, text = plan(DATA, PAGE)
        if not page.exists() or page.read_text(encoding="utf-8") != text:
            sys.exit(f"FAILED: {page.relative_to(SITE)} is out of date, run `python3 tool/settings.py build`")
        print("settings: the page matches the json files")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
