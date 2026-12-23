"""The package sends nothing: no usage reporting, no telemetry, no usage setting.

Until 2026-12-22 the plugin sent a Visibility Changes total and a random install id to
the plugin-stats counter by default. That code and its setting were removed after the
registry audit in Dispatcharr/Plugins issue 722. These guards keep it from coming back
through a new file, a new import or a setting that is served again.

The scan reads every .py and .json file in the package folder as text, so it needs no
Django and no import. The settings check reads the form the plugin serves through the
bare_plugin fixture and fails if the setting id is among them.
"""
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "Event-Channel-Managarr"

# Strings that must not appear anywhere in the package. Matched as plain substrings.
FORBIDDEN = ("plugin-stats", "usage_client", "UsageReporter", "share_usage_counts")


def _package_files():
    files = sorted(p for p in PACKAGE.iterdir() if p.is_file() and p.suffix in (".py", ".json"))
    return files


def test_the_scan_covers_more_than_three_files():
    # Guards the scan itself: an empty or wrong folder would pass every check below.
    assert len(_package_files()) > 3, "the package folder scan found too few files"


@pytest.mark.parametrize("needle", FORBIDDEN)
def test_no_package_file_names_the_usage_reporter(needle):
    hits = []
    for path in _package_files():
        text = path.read_text(encoding="utf-8", errors="replace")
        if needle in text:
            hits.append(path.name)
    assert hits == [], f"{needle!r} still appears in: {hits}"


def test_the_served_settings_have_no_usage_setting(bare_plugin):
    fields = bare_plugin.get_fields()
    ids = [field.get("id") for field in fields]
    assert "share_usage_counts" not in ids
    assert "_section_usage" not in ids
    assert "share_usage_counts" not in json.dumps(fields)


def test_the_manifest_has_no_usage_setting():
    manifest = json.loads((PACKAGE / "plugin.json").read_text(encoding="utf-8"))
    text = json.dumps(manifest)
    assert "share_usage_counts" not in text
    assert "_section_usage" not in text
