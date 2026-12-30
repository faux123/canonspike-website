"""Build the three generated regions of drivers/settings/index.html from tool/settings/*.json.

    python3 tool/settings.py build   # rewrite the region between <!-- settings:jump --> and <!-- /settings:jump -->,
                                     # the one between <!-- settings:apps --> and <!-- /settings:apps -->,
                                     # and the one between <!-- settings:gpu --> and <!-- /settings:gpu -->
    python3 tool/settings.py check   # fail if the page differs from what build would write

Every tool/settings/*.json except tiers.json and files whose name starts with "_" is one app, sorted by its
"order" field (required, unique). The markup follows the contract: one article per app with .id section, how lists,
main settings, more settings, proofs, and symptoms. Statuses are computed, never typed. Standard library only.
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
ID_RE = re.compile(r"[a-z0-9-]+\Z")
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}\Z")
TEST_FIELDS = ("device", "gpu", "app", "driver", "date", "what")

DRIVERS = {"panvk": ("PanVK", "https://github.com/faux123/panvk-faux123-driver-ace/releases"),
           "turnip": ("Turnip", "https://github.com/faux123/turnip-faux123-driver/releases")}

SYMPTOMS = {
    "If effects are missing": ("effects", "Effects are missing"),
    "If a game is too slow": ("slow", "The game is too slow"),
    "If a game has graphics problems": ("picture", "The picture has errors"),
    "If a game stutters when something new appears": ("stutter", "The game stutters"),
    "If a game stutters a lot": ("stutter", "The game stutters"),
    "If a game stays black": ("black", "The screen stays black"),
    "If the phone runs out of memory": ("closes", "The app closes by itself"),
    "If the app closes by itself": ("closes", "The app closes by itself"),
    "If a game runs at full speed and you want a sharper picture": ("sharper", "I want a sharper picture"),
}
SYMPTOM_ORDER = ["effects", "slow", "picture", "stutter", "black", "closes", "sharper"]

def svg(body: str) -> str:
    return f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{body}</svg>'

CHIP_SVG = svg('<rect x="6" y="6" width="12" height="12" rx="2.5"/><path d="M9.5 2.5V6M14.5 2.5V6M9.5 18v3.5M14.5 18v3.5M2.5 9.5H6M2.5 14.5H6M18 9.5h3.5M18 14.5h3.5"/>')
DOWN_SVG = svg('<path d="M12 3v12M7 10l5 5 5-5M4 20h16"/>')
SYMPTOM_SVG = {
    "effects": svg('<path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M18 6l-2.5 2.5M8.5 15.5 6 18"/>'),
    "slow": svg('<path d="M4 18a9 9 0 1 1 16 0M12 15l4.5-5"/>'),
    "picture": svg('<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M8 21h8M8 13l3-5 2 3 3-4"/>'),
    "stutter": svg('<path d="M3 12h3M9 12h2M14 12h1M18 12h3M6 7v10M11 5v14M15 8v8"/>'),
    "black": svg('<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M8 21h8M2 2l20 20"/>'),
    "closes": svg('<rect x="4" y="4" width="16" height="16" rx="2"/><path d="M8 8l8 8M16 8l-8 8"/>'),
    "sharper": svg('<path d="M12 3l2.2 6.8L21 12l-6.8 2.2L12 21l-2.2-6.8L3 12l6.8-2.2z"/>'),
}


def no_dashes(text: str, where: str) -> None:
    if "—" in text or "–" in text:
        sys.exit(f"FAILED: {where} has an em dash or an en dash")


def nowrap_dates(text: str) -> str:
    return re.sub(r"\d{4}-\d\d-\d\d", r'<span class="nw">\g<0></span>', text)


def check_id(value: str, where: str) -> None:
    if not ID_RE.match(value):
        sys.exit(f"FAILED: {where} is not an id of lower-case letters, numbers, and dashes: {value!r}")


def load_tiers(data: Path) -> dict[str, dict]:
    tiers = json.loads((data / "tiers.json").read_text(encoding="utf-8"))
    return {t["id"]: t for t in tiers}


def load_apps(data: Path, labels: dict[str, dict]) -> list[dict]:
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


def validate(app: dict, labels: dict[str, dict]) -> None:
    name = f"{app.get('id', '?')}.json"
    check_id(app.get("id", ""), name)
    no_dashes(app.get("intro", ""), name)
    mark = app.get("mark")
    if not isinstance(mark, str) or not (1 <= len(mark) <= 2):
        sys.exit(f"FAILED: {name} has no mark field of 1 to 2 characters")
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
    if sum(1 for s in app.get("settings", []) if s.get("main") and s.get("group") != "driver") > 3:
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
        options = setting.get("options")
        if options is not None:
            if not isinstance(options, list) or not all(isinstance(o, str) for o in options):
                sys.exit(f"FAILED: {where} has options that is not a list of strings")
        for value in values:
            if ("value" in value) == ("do" in value):
                sys.exit(f"FAILED: {where} has a value with neither or both of \"value\" and \"do\"")
            if "value" in value:
                no_dashes(str(value["value"]), where)
                if options is not None and str(value["value"]) not in options:
                    sys.exit(f"FAILED: {where} has a value {value['value']!r} that is not in options")
            else:
                no_dashes(value["do"], where)
            if "when" in value:
                no_dashes(value["when"], where)
                if value["when"].endswith("."):
                    sys.exit(f"FAILED: {where} has a when field with a period at the end")
                if value["when"] not in SYMPTOMS:
                    sys.exit(f"FAILED: {where} has a when field {value['when']!r} that is not in SYMPTOMS")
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
            if not m.get("from") or not m.get("to"):
                sys.exit(f"FAILED: {where} has a measured row with no from or to")
            if len(m.get("before", [])) < 3 or len(m.get("after", [])) < 3:
                sys.exit(f"FAILED: {where} has a measured row with fewer than 3 numbers before or after")
            if "value" in m:
                if not any(str(v.get("value", v.get("do", ""))) == str(m["value"]) for v in values):
                    sys.exit(f"FAILED: {where} has a measured row with value {m['value']!r} that is not one of the setting's values")
    if "nochip" in app:
        nochip = app["nochip"]
        if not isinstance(nochip, str) or not nochip or not nochip.endswith("."):
            sys.exit(f"FAILED: {name} has a nochip field that is not a non-empty string ending with a period")
    # shortcut: notes get only kind and dash checks, upgrade if more note fields appear
    for note in app.get("notes", []):
        if note.get("kind") not in ("proof", "tip", "none"):
            sys.exit(f"FAILED: {name} has a note with the kind {note.get('kind')}")
        no_dashes(note.get("html", ""), name)
        if not set(note.get("tiers", [])) <= set(tiers):
            sys.exit(f"FAILED: {name} has a note with a tier that is not in the app's tiers")


def control(setting: dict, value: dict) -> str:
    """Build the control element for a setting value."""
    text = str(value.get("value", value.get("do", "")))
    if text in ("On", "Off"):
        return f'<div class="sw {"on" if text == "On" else "off"}"><span>{text}</span></div>'
    options = setting.get("options")
    if options and len(options) <= 3 and sum(len(o) for o in options) <= 26 and text in options:
        parts = []
        for opt in options:
            if opt == text:
                parts.append(f'<b>{html.escape(opt)}</b>')
            else:
                parts.append(f'<span aria-hidden="true">{html.escape(opt)}</span>')
        return f'<div class="seg" translate="no">{"".join(parts)}</div>'
    pick = " pick" if options else ""
    literal = ' translate="no"' if "value" in value else ""
    return f'<div class="field{pick}"{literal}><b>{html.escape(text)}</b></div>'


def bars(setting: dict, value: dict, tests: dict) -> str:
    """Build the bars element for measured rows."""
    rows = []
    for m in setting.get("measured", []):
        if "value" in m and str(m["value"]) != str(value.get("value", value.get("do", ""))):
            continue
        if "value" not in m:
            # belongs to first value with "when", or first value
            first_when = next((v for v in setting["values"] if "when" in v), setting["values"][0])
            if first_when is not value:
                continue
        before = m.get("before", [])
        after = m.get("after", [])
        if not before or not after:
            continue
        metric = m.get("metric", "fps")
        from_text = html.escape(m.get("from", ""))
        to_text = html.escape(m.get("to", ""))
        before_med = sorted(before)[len(before) // 2]
        after_med = sorted(after)[len(after) // 2]
        if metric == "fps":
            from_num = f"{before_med:.1f} FPS" if before_med < 20 else f"{before_med:.0f} FPS"
            to_num = f"{after_med:.1f} FPS" if after_med < 20 else f"{after_med:.0f} FPS"
            larger = max(before_med, after_med)
            from_pct = round(100 * before_med / larger) if larger > 0 else 0
            to_pct = round(100 * after_med / larger) if larger > 0 else 0
            from_best = " best" if before_med > after_med else ""
            to_best = " best" if after_med > before_med else ""
        else:
            from_num = "100%"
            to_num = f"{round(100 * after_med / before_med)}%" if before_med > 0 else "0%"
            larger = max(before_med, after_med)
            from_pct = round(100 * before_med / larger) if larger > 0 else 0
            to_pct = round(100 * after_med / larger) if larger > 0 else 0
            from_best = " best" if before_med < after_med else ""
            to_best = " best" if after_med < before_med else ""
        test = tests.get(m.get("test", ""))
        device = html.escape(test.get("device", "")) if test else ""
        gpu = test.get("gpu") if test else None
        gpu_part = f" ({html.escape(gpu)})" if gpu else ""
        src = f'<p class="from-dev"><span>Measured in one game</span> · <span translate="no">{device}{gpu_part}</span></p>' if test else ""
        header = '<p>Work for the graphics chip, less is better</p>' if metric != "fps" else ""
        bar = (f'<div class="bar{from_best}"><span translate="no">{from_text}</span>'
               f'<svg aria-hidden="true"><rect width="{from_pct}%" height="100%" rx="4"/></svg>'
               f'<b translate="no">{from_num}</b></div>'
               f'<div class="bar{to_best}"><span translate="no">{to_text}</span>'
               f'<svg aria-hidden="true"><rect width="{to_pct}%" height="100%" rx="4"/></svg>'
               f'<b translate="no">{to_num}</b></div>')
        rows.append(f'<div class="meas">{header}{bar}{src}</div>')
    return "".join(rows)


def row(setting: dict, value: dict, tests: dict, heading: str) -> str:
    """Build one row for a setting value."""
    tiers = " ".join(value.get("tiers", []))
    path = setting.get("path", "")
    path_display = " › ".join(path.split(", ")) if path else ""
    path_html = f'<p class="path" translate="no">{html.escape(path_display)}</p>' if path_display else ""
    why = value.get("why", setting.get("why", ""))
    why_html = f'<p>{why}</p>' if why else ""
    breaks = setting.get("breaks", "")
    breaks_html = ""
    if breaks:
        if "when" in value:
            breaks_html = f'<p>{breaks}</p>'
        elif not any("when" in v for v in setting["values"]):
            breaks_html = f'<p><b>If you change it:</b> {breaks}</p>'
    text = str(value.get("value", value.get("do", "")))
    tog = " tog" if text in ("On", "Off") else ""
    control_html = control(setting, value)
    bars_html = bars(setting, value, tests)
    return (f'<div class="row{tog}" data-gpu="{tiers}">'
            f'<div class="what">{path_html}<h{heading} translate="no">{html.escape(setting["name"])}</h{heading}>{why_html}{breaks_html}</div>'
            f'{control_html}{bars_html}</div>')


def how_lists(app: dict) -> str:
    """Build the how-to lists for driver settings, grouped by tiers text."""
    lists = []
    driver_settings = [s for s in app.get("settings", []) if s.get("group") == "driver"]
    if driver_settings:
        # Group by tiers text, preserving order of first appearance
        groups: dict[str, list[tuple[str, str]]] = {}  # tiers_text -> [(path_str, do_text), ...]
        for setting in driver_settings:
            for value in setting["values"]:
                path = setting.get("path", "")
                path_parts = [app["name"]] + ([p for seg in path.split(", ") for p in [seg.strip()] if p] if path else []) + [setting["name"]]
                path_str = " › ".join(path_parts)
                do_text = value.get("do", "")
                if do_text.endswith("."):
                    do_text = do_text[:-1]
                value_tiers = " ".join(value.get("tiers", []))
                if value_tiers not in groups:
                    groups[value_tiers] = []
                groups[value_tiers].append((path_str, do_text))

        for value_tiers, items in groups.items():
            # First item gives the standard 3 li
            path_str, do_text = items[0]
            lis = [
                '<li><span>Download the ZIP, don\'t unpack it</span></li>',
                f'<li><span>Open <b translate="no">{html.escape(path_str)}</b></span></li>',
                f'<li><span>{do_text}</span></li>',
            ]
            # Additional items add one li each
            for path_str, do_text in items[1:]:
                lis.append(f'<li><span>Open <b translate="no">{html.escape(path_str)}</b></span><span>{do_text}</span></li>')

            cls = "how four" if len(lis) > 3 else "how"
            lists.append(
                f'<ol class="{cls}" data-gpu="{value_tiers}">'
                f'{"".join(lis)}'
                f'</ol>'
            )
    else:
        tiers = " ".join(app.get("tiers", []))
        lists.append(
            f'<ol class="how" data-gpu="{tiers}">'
            f'<li><span>Download the ZIP, don\'t unpack it</span></li>'
            f'<li><span>Choose it in the app\'s driver setting</span></li>'
            f'<li><span>Start your game again</span></li>'
            f'</ol>'
        )
    return "".join(lists)


def proofs(app: dict, labels: dict[str, dict]) -> str:
    """Build proof sections for each tier."""
    sections = []
    tests = {t["id"]: t for t in app.get("tests", [])}
    driver_settings = [s for s in app.get("settings", []) if s.get("group") == "driver"]
    other_settings = [s for s in app.get("settings", []) if s.get("group") != "driver"]
    # Group tiers by their html content
    tier_html_map: dict[str, list[str]] = {}
    for tier_id in app.get("tiers", []):
        # Determine status
        has_test = any(
            tests.get(tid, {}).get("tier") == tier_id
            for setting in app.get("settings", [])
            for value in setting.get("values", [])
            for tid in value.get("tests", [])
        )
        has_report = any(
            report.get("tier") == tier_id
            for setting in app.get("settings", [])
            for report in setting.get("reports", [])
        )
        if has_test:
            status = "ok"
            devices = []
            for setting in app.get("settings", []):
                for value in setting.get("values", []):
                    for tid in value.get("tests", []):
                        test = tests.get(tid)
                        if test and test.get("tier") == tier_id:
                            device = html.escape(test.get("device", ""))
                            gpu = test.get("gpu")
                            if gpu:
                                device += f" ({html.escape(gpu)})"
                            devices.append(device)
            devices = list(dict.fromkeys(devices))
            head = f'Tested on <span translate="no">{", ".join(devices)}</span>'
        elif has_report:
            status = "part"
            head = 'Players use it, not tested by me yet'
        else:
            status = "no"
            head = 'Not tested on this chip yet'
        # Build lines
        lines = []
        for setting in driver_settings + other_settings:
            for value in setting.get("values", []):
                if tier_id not in value.get("tiers", []):
                    continue
                value_status = "ok" if any(tests.get(tid, {}).get("tier") == tier_id for tid in value.get("tests", [])) else "part" if any(r.get("tier") == tier_id and bool(r.get("when")) == ("when" in value) for r in setting.get("reports", [])) else "no"
                value_text = html.escape(str(value.get("value", ""))) if "value" in value else ""
                value_span = f'<span translate="no">{value_text}</span>' if value_text else ""
                badge = {"ok": "Checked by me", "part": "Players report it", "no": "Not tested yet"}[value_status]
                lines.append(
                    f'<li class="{value_status}">'
                    f'<b translate="no">{html.escape(setting["name"])}</b>{value_span}'
                    f'<em>{badge}</em></li>'
                )
        # Build extra content
        extra = []
        driver_setting = driver_settings[0] if driver_settings else None
        if driver_setting and driver_setting.get("why"):
            extra.append(f'<p>{driver_setting["why"]}</p>')
        for setting in app.get("settings", []):
            for report in setting.get("reports", []):
                if report.get("tier") == tier_id and report.get("says"):
                    link = f' <a href="{html.escape(report["url"])}" rel="noopener">Player report</a>' if report.get("url") else ""
                    extra.append(f'<p>{report["says"]}{link}</p>')
        for note in app.get("notes", []):
            if note.get("kind") == "proof" and (not note.get("tiers") or tier_id in note.get("tiers", [])):
                extra.append(f'<p>{note["html"]}</p>')
        for test in app.get("tests", []):
            if test.get("tier") == tier_id and not test.get("legacy"):
                device = html.escape(test.get("device", ""))
                gpu = html.escape(test.get("gpu", ""))
                driver = nowrap_dates(html.escape(test.get("driver", "")))
                date = nowrap_dates(test.get("date", ""))
                extra.append(f'<p class="with" translate="no">{device} ({gpu}) · {html.escape(app["name"])} {html.escape(test.get("app", ""))} · {driver} · {date}</p>')
        html_content = (
            f'<summary><span>{head}</span> <span class="lk">Details</span></summary>'
            f'<ul>{"".join(lines)}</ul>'
            f'{"".join(extra)}'
        )
        if html_content not in tier_html_map:
            tier_html_map[html_content] = []
        tier_html_map[html_content].append(tier_id)
    # Build sections
    for html_content, tier_ids in tier_html_map.items():
        # Determine status from first tier
        first_tier = tier_ids[0]
        has_test = any(
            tests.get(tid, {}).get("tier") == first_tier
            for setting in app.get("settings", [])
            for value in setting.get("values", [])
            for tid in value.get("tests", [])
        )
        has_report = any(
            report.get("tier") == first_tier
            for setting in app.get("settings", [])
            for report in setting.get("reports", [])
        )
        status = "ok" if has_test else "part" if has_report else "no"
        data_gpu = " ".join(tier_ids)
        sections.append(
            f'<details class="proof {status}" data-gpu="{data_gpu}">'
            f'{html_content}'
            f'</details>'
        )
    return "".join(sections)


def symptoms(app: dict, tests: dict) -> str:
    """Build the symptoms section."""
    buttons = []
    answers = []
    app_tiers = app.get("tiers", [])
    for key in SYMPTOM_ORDER:
        symptom_rows = []
        for setting in app.get("settings", []):
            for value in setting.get("values", []):
                if "when" not in value:
                    continue
                symptom_key, title = SYMPTOMS[value["when"]]
                if symptom_key == key:
                    symptom_rows.append(row(setting, value, tests, 6))
        if not symptom_rows:
            continue
        _, title = SYMPTOMS[next(v["when"] for s in app.get("settings", []) for v in s.get("values", []) if "when" in v and SYMPTOMS[v["when"]][0] == key)]
        # Collect tiers in app order
        tier_set = set()
        for setting in app.get("settings", []):
            for value in setting.get("values", []):
                if "when" in value and SYMPTOMS[value["when"]][0] == key:
                    tier_set.update(value.get("tiers", []))
        tier_str = " ".join(t for t in app_tiers if t in tier_set)
        buttons.append(
            f'<button type="button" aria-expanded="false" aria-controls="{app["id"]}-{key}" data-gpu="{tier_str}">'
            f'{SYMPTOM_SVG[key]}<span>{title}</span></button>'
        )
        answers.append(
            f'<div class="ans" id="{app["id"]}-{key}" data-gpu="{tier_str}">'
            f'<h5>{title}</h5>'
            f'{"".join(symptom_rows)}'
            f'</div>'
        )
    if not buttons:
        return ""
    wrong_tiers = {t for b in buttons for t in b.split('data-gpu="')[1].split('"')[0].split()}
    wrong_gpu = " ".join(t for t in app_tiers if t in wrong_tiers)
    return (
        f'<section class="wrong" data-gpu="{wrong_gpu}"><h4>Something not right?</h4>'
        f'<div class="fix">{"".join(buttons)}</div>'
        f'{"".join(answers)}'
        f'</section>'
    )


def kind_and_rest(intro: str) -> tuple[str, str]:
    """Split an app intro into its first sentence and the rest."""
    if "." in intro:
        kind, rest = intro.split(".", 1)
        return kind, rest.strip()
    return intro, ""


def pick_buttons(apps: list[dict], labels: dict[str, dict]) -> list[str]:
    """Build the chip buttons for the used tiers."""
    used = {t for a in apps for t in a["tiers"]}
    picks = []
    for t in labels:
        if t in used:
            driver_key = labels[t].get("driver", "")
            driver_name = DRIVERS.get(driver_key, ("", ""))[0]
            picks.append(f'<button type="button" data-pick="{t}" translate="no">'
                         f'<b>{html.escape(labels[t]["label"])}</b><small>{driver_name}</small></button>')
    return picks


def app_article(app: dict, labels: dict[str, dict], all_tiers: list[str]) -> str:
    tiers = app["tiers"]
    tests = {t["id"]: t for t in app.get("tests", [])}
    settings = app.get("settings", [])
    kind, rest_of_intro = kind_and_rest(app["intro"])
    rows = [f'<article class="emu k-{app["id"]}" id="{app["id"]}" data-gpu="{" ".join(tiers)}">']
    # .id section
    rows.append(f'<div class="id"><i aria-hidden="true" translate="no">{app["mark"]}</i>'
                f'<div class="who"><h3 translate="no">{html.escape(app["name"])}</h3><p>{kind}</p></div>')
    # Download links
    for driver_key, (driver_name, driver_url) in DRIVERS.items():
        driver_tiers = [t for t in tiers if labels.get(t, {}).get("driver") == driver_key]
        if driver_tiers:
            rows.append(f'<a class="dl" data-gpu="{" ".join(driver_tiers)}" href="{driver_url}" rel="noopener">'
                        f'{DOWN_SVG}<span>Download {driver_name}</span></a>')
    rows.append('</div>')
    # nochip message
    if not set(all_tiers) <= set(tiers):
        nochip = app.get("nochip")
        if nochip:
            rows.append(f'<p class="nochip">{nochip}</p>')
        else:
            rows.append('<p class="nochip">No settings for this chip yet.</p>')
    rows.append('<div class="body">')
    # how lists
    rows.append(how_lists(app))
    # rest of intro
    if rest_of_intro:
        rows.append(f'<p class="need">{rest_of_intro}</p>')
    # notes of kind none (tip notes moved after settings)
    for note in app.get("notes", []):
        if note.get("kind") == "none":
            only = f' data-gpu="{" ".join(note["tiers"])}"' if note.get("tiers") else ""
            rows.append(f'<p class="tip"{only}>{note["html"]}</p>')
    # main settings section (not driver group, only values without when)
    main_settings = [s for s in settings if s.get("main") and s.get("group") != "driver"]
    main_rows = []
    for setting in main_settings:
        for value in setting["values"]:
            if "when" not in value:
                main_rows.append(row(setting, value, tests, 5))
    if main_rows:
        set_tiers = {t for r in main_rows for t in r.split('data-gpu="')[1].split('"')[0].split()}
        set_gpu = " ".join(t for t in tiers if t in set_tiers)
        rows.append(f'<section class="set" data-gpu="{set_gpu}"><h4>Then set these</h4>{"".join(main_rows)}</section>')
    # more settings (other settings, values without when, excluding driver group)
    other_settings = [s for s in settings if not s.get("main") and s.get("group") != "driver"]
    other_rows = []
    for setting in other_settings:
        for value in setting["values"]:
            if "when" not in value:
                other_rows.append(row(setting, value, tests, 5))
    if other_rows:
        if main_rows:
            more_tiers = {t for r in other_rows for t in r.split('data-gpu="')[1].split('"')[0].split()}
            more_gpu = " ".join(t for t in tiers if t in more_tiers)
            rows.append(f'<details class="more" data-gpu="{more_gpu}"><summary>More settings</summary>{"".join(other_rows)}</details>')
        else:
            set_tiers = {t for r in other_rows for t in r.split('data-gpu="')[1].split('"')[0].split()}
            set_gpu = " ".join(t for t in tiers if t in set_tiers)
            rows.append(f'<section class="set" data-gpu="{set_gpu}"><h4>Then set these</h4>{"".join(other_rows)}</section>')
    # tip notes after settings
    for note in app.get("notes", []):
        if note.get("kind") == "tip":
            only = f' data-gpu="{" ".join(note["tiers"])}"' if note.get("tiers") else ""
            rows.append(f'<p class="tip"{only}>{note["html"]}</p>')
    # proofs
    rows.append(proofs(app, labels))
    # symptoms section
    symptom_html = symptoms(app, tests)
    if symptom_html:
        rows.append(symptom_html)
    rows.append('</div>')
    rows.append('</article>')
    return "\n".join(rows)


def jump_region(apps: list[dict]) -> str:
    """Build the jump rail region."""
    links = []
    for app in apps:
        kind, _ = kind_and_rest(app["intro"])
        links.append(
            f'<a class="k-{app["id"]}" href="#{app["id"]}" data-gpu="{" ".join(app["tiers"])}">'
            f'<i aria-hidden="true" translate="no">{app["mark"]}</i>'
            f'<span><b translate="no">{html.escape(app["name"])}</b><small>{kind}</small></span></a>'
        )
    return "\n".join(links)


def gpu_region(apps: list[dict], labels: dict[str, dict]) -> str:
    """Build the gpu region."""
    used = {t for a in apps for t in a["tiers"]}
    menu = "\n".join(pick_buttons(apps, labels))
    return "\n".join([
        '<details class="mychip">',
        f'<summary>{CHIP_SVG}<span class="mine"><small>Your graphics chip</small>'
        f'<b class="c0">Not chosen yet</b>',
        *[f'<b translate="no" data-gpu="{t}">{html.escape(labels[t]["label"])}</b>' for t in labels if t in used],
        '</span><span class="pill c0">Choose</span><span class="pill c1">Change</span></summary>',
        '<div class="menu">',
        menu,
        '</div>',
        '</details>',
    ])


def regions(apps: list[dict], labels: dict[str, dict]) -> tuple[str, str, str]:
    jump = jump_region(apps)
    all_tiers = list(labels.keys())
    picks = pick_buttons(apps, labels)
    ask_region = (
        '<div class="ask card"><h3>Which graphics chip do you have?</h3>'
        f'<div class="picks">{"".join(picks)}</div>'
        '<p>Not sure? The <a href="/drivers/">drivers page</a> lists many devices with their chip.</p></div>'
    )
    apps_region = ask_region + '\n<div class="apps">\n' + "\n\n".join(app_article(a, labels, all_tiers) for a in apps) + '\n</div>'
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
