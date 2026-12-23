"""The run ledger writer: one JSON line per applied run, and a failed write never raises.

These cases used to live in test_usage_reporting.py, where they also checked a usage report.
The report is gone; the ledger behaviour they pinned is kept here.
"""
import datetime
import json
import logging
import types

import pytest

LOGGER = logging.getLogger("test.ledger")


@pytest.fixture
def plugin(bare_plugin):
    bare_plugin.saved_settings = {}
    bare_plugin.version = "test"
    return bare_plugin


@pytest.fixture
def frozen_clock(plugin_module, monkeypatch):
    stamp = datetime.datetime(2026, 10, 10, 12, 0, tzinfo=datetime.timezone.utc)
    monkeypatch.setattr(plugin_module, "timezone", types.SimpleNamespace(now=lambda: stamp))


def test_a_ledger_line_records_the_counts_after_the_write(plugin, plugin_module, frozen_clock, tmp_path, monkeypatch):
    ledger = tmp_path / "ledger.jsonl"
    monkeypatch.setattr(plugin_module.PluginConfig, "LEDGER_FILE", str(ledger))
    plugin._append_ledger_entry(shown=2, hidden=3, is_scheduled_run=False, logger=LOGGER)
    lines = ledger.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    entry = json.loads(lines[0])
    assert (entry["shown"], entry["hidden"], entry["scheduled"]) == (2, 3, False)


def test_a_failed_ledger_write_does_not_raise(plugin, plugin_module, frozen_clock, tmp_path, monkeypatch):
    monkeypatch.setattr(plugin_module.PluginConfig, "LEDGER_FILE", str(tmp_path / "missing" / "ledger.jsonl"))
    plugin._append_ledger_entry(shown=2, hidden=3, is_scheduled_run=False, logger=LOGGER)
