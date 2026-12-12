"""A superseded time pattern is replaced on the UK, Darts and per-group sources.

Until 2026-12-12 the shipped time pattern accepted "20:00pm". Dispatcharr turns that
into hour 32 and raises, which blanks the channel and ends the XMLTV export early. The
shared source upgrades its own defaults; these sources had no such path. Only an exact
match of a shipped default is replaced, and no other property is touched.
"""

import ast
import logging
import sys
from pathlib import Path

import ecm_profiles
import pytest

# Written out in full, so these fail if a recorded superseded value is altered.
ANY_HOUR = r"(?<![\d:])(?<hour>\d{1,2})(?::(?<minute>\d{2}))?\s*(?<ampm>[AaPp][Mm])(?![A-Za-z])"
UNBOUNDED = r"(?<hour>\d{1,2})(?::(?<minute>\d{2}))?\s*(?<ampm>[AaPp][Mm])"
CURRENT = ecm_profiles.US_ET.time_pattern
PLUGIN_PY = Path(__file__).resolve().parents[2] / "Event-Channel-Managarr" / "plugin.py"


# --- the pure decision -----------------------------------------------------------

@pytest.mark.parametrize("stored", [
    ANY_HOUR, UNBOUNDED,
    ecm_profiles.to_python_named(ANY_HOUR), ecm_profiles.to_python_named(UNBOUNDED)])
def test_a_superseded_shipped_pattern_is_replaced(stored):
    assert ecm_profiles.upgraded_time_pattern(stored) == CURRENT


@pytest.mark.parametrize("stored", [
    CURRENT, ecm_profiles.DAZN_GMT.time_pattern, ecm_profiles.UFC_STAMP.time_pattern,
    r"(?<hour>\d{1,2})h", ANY_HOUR + " ", "", None, ["a"]])
def test_any_other_pattern_is_left_alone(stored):
    assert ecm_profiles.upgraded_time_pattern(stored) is None


def test_the_shared_source_recognises_the_same_superseded_patterns():
    """plugin.py keeps its own list for the shared source; the two must agree."""
    literals = {n.value for n in ast.walk(ast.parse(PLUGIN_PY.read_text(encoding="utf-8")))
                if isinstance(n, ast.Constant) and isinstance(n.value, str)}
    assert set(ecm_profiles.SUPERSEDED_TIME_PATTERNS) <= literals


# --- the step that applies it ----------------------------------------------------

class _Source:
    def __init__(self, name, props, source_type="dummy", fails=False):
        self.name = name
        self.custom_properties = props
        self.source_type = source_type
        self.fails = fails
        self.saved_fields = None

    def save(self, update_fields=None):
        if self.fails:
            raise RuntimeError("database refused")
        self.saved_fields = update_fields


class _Manager:
    def __init__(self, rows):
        self.rows = rows

    def filter(self, name__in, source_type):
        return [r for r in self.rows if r.name in name__in and r.source_type == source_type]


@pytest.fixture
def upgrade(bare_plugin, monkeypatch):
    def _upgrade(*rows, group_map="NFL = ECM - NFL"):
        model = type("EPGSource", (), {"objects": _Manager(rows)})
        monkeypatch.setattr(sys.modules["apps.epg.models"], "EPGSource", model, raising=False)
        return bare_plugin._upgrade_superseded_time_patterns(
            {"group_epg_source_map": group_map}, logging.getLogger("t"))
    return _upgrade


@pytest.mark.parametrize("name", ["ECM UK Dummy", "ECM UK Darts Dummy", "ECM - NFL"])
def test_only_the_time_pattern_changes(upgrade, name):
    props = {"time_pattern": ANY_HOUR, "title_pattern": "mine", "timezone": "America/Denver",
             "category": "Sports"}
    row = _Source(name, dict(props))
    assert upgrade(row) == 1
    assert row.saved_fields == ["custom_properties"]
    assert row.custom_properties == dict(props, time_pattern=CURRENT)


def test_a_pattern_the_operator_wrote_is_not_saved(upgrade):
    row = _Source("ECM - NFL", {"time_pattern": r"(?<hour>\d+)h"})
    assert upgrade(row) == 0
    assert row.saved_fields is None
    assert row.custom_properties == {"time_pattern": r"(?<hour>\d+)h"}


def test_a_source_the_plugin_does_not_use_is_left_alone(upgrade):
    row = _Source("Somebody else's dummy", {"time_pattern": ANY_HOUR})
    assert upgrade(row) == 0
    assert row.saved_fields is None


def test_a_source_without_properties_is_left_alone(upgrade):
    assert upgrade(_Source("ECM UK Dummy", None)) == 0


def test_one_failed_save_does_not_stop_the_others(upgrade):
    bad = _Source("ECM UK Dummy", {"time_pattern": ANY_HOUR}, fails=True)
    good = _Source("ECM - NFL", {"time_pattern": ANY_HOUR})
    assert upgrade(bad, good) == 1
    assert good.custom_properties["time_pattern"] == CURRENT


# --- when it runs ----------------------------------------------------------------

@pytest.mark.parametrize("toggle_on,dry_run,expected", [
    (True, False, 1), (True, True, 0), (False, False, 0)])
def test_it_runs_only_in_an_applied_run_with_the_feature_on(
        bare_plugin, monkeypatch, toggle_on, dry_run, expected):
    calls = []

    class _Empty:
        def filter(self, **kwargs):
            return self

        def first(self):
            return None

    model = type("EPGSource", (), {"objects": _Empty()})
    monkeypatch.setattr(sys.modules["apps.epg.models"], "EPGSource", model, raising=False)
    monkeypatch.setattr(bare_plugin, "_precreate_mapped_sources", lambda *a: 0, raising=False)
    monkeypatch.setattr(bare_plugin, "_reroute_claimed_channels", lambda *a: [], raising=False)
    monkeypatch.setattr(bare_plugin, "_get_or_create_managed_epg_source",
                        lambda *a: None, raising=False)
    monkeypatch.setattr(bare_plugin, "_upgrade_superseded_time_patterns",
                        lambda *a: calls.append(a), raising=False)
    bare_plugin._run_managed_epg_pass(
        {"manage_dummy_epg": toggle_on}, logging.getLogger("t"), dry_run, [])
    assert len(calls) == expected
