"""What run() returns when a handler raises or an event is switched off, and the scheduler's scan.

These cases used to be pinned only through test_usage_reporting.py, which went with the reporter.
"""
import logging
from pathlib import Path

import pytest

LOGGER = logging.getLogger("test.run")
PLUGIN_PY = Path(__file__).resolve().parents[2] / "Event-Channel-Managarr" / "plugin.py"


@pytest.fixture
def plugin(bare_plugin):
    bare_plugin.saved_settings = {}
    bare_plugin.version = "test"
    return bare_plugin


def test_a_handler_that_raises_becomes_an_error_result(plugin):
    def boom(settings, logger):
        raise RuntimeError("boom")

    plugin.validate_configuration_action = boom
    result = plugin.run("validate_configuration", {}, {"settings": {"x": 1}, "logger": LOGGER})
    assert result == {"status": "error", "message": "boom"}


def test_a_disabled_m3u_event_does_not_scan(plugin):
    scans = []
    plugin._scan_and_update_channels = lambda *args, **kwargs: scans.append(args)
    settings = {"event": "m3u_refresh", "auto_rescan_on_m3u_refresh": False}
    assert plugin.run("on_m3u_refresh", {}, {"settings": settings, "logger": LOGGER}) is None
    assert scans == []


@pytest.mark.parametrize("pick_lists", [True, False])
def test_the_scheduled_scan_applies_changes_with_the_converted_settings(
        plugin, plugin_module, monkeypatch, pick_lists):
    """The 0.34 form stores pick lists under new ids, so the scheduler must convert them first."""
    monkeypatch.setattr(plugin_module.ecm_fields, "legacy_settings", lambda s: {"converted": s})
    plugin._uses_pick_lists = pick_lists
    calls = []
    returned = {"status": "success"}

    def scan(settings, logger, **kwargs):
        calls.append((settings, kwargs))
        return returned

    plugin._scan_and_update_channels = scan
    assert plugin._run_scheduled_scan({"x": 1}, LOGGER) is returned
    expected = {"converted": {"x": 1}} if pick_lists else {"x": 1}
    assert calls == [(expected, {"dry_run": False, "is_scheduled_run": True})]


def test_the_scheduler_uses_the_converting_scan():
    source = PLUGIN_PY.read_text(encoding="utf-8")
    assert "self._run_scheduled_scan(current_settings, LOGGER)" in source
    assert "self._scan_and_update_channels(current_settings, LOGGER" not in source
