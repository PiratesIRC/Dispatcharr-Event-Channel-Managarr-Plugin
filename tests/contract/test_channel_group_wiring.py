"""Every group read in plugin.py must use the override-aware group.

Dispatcharr's channel list shows ChannelOverride.channel_group in place of the stored
group. The scan filter, the EPG-removal filter, the per-group settings (Stream Name
Groups, Default Event Day, Per-Group EPG Sources), Validate Configuration and the CSV
must all read that same group, through Plugin._channel_group_name_for or
Plugin._group_name_q. The structural half reads plugin.py as text and with ast; the
behavioural half calls the helper on stand-in channels, which needs no database.
"""

import ast
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
PLUGIN_PY = ROOT / "Event-Channel-Managarr" / "plugin.py"

SOURCE = PLUGIN_PY.read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)


def _method(name):
    for node in ast.walk(TREE):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return node
    pytest.fail(f"plugin.py has no method {name}")


def _body_without(name):
    """plugin.py source with the named method removed."""
    node = _method(name)
    lines = SOURCE.splitlines()
    return "\n".join(lines[:node.lineno - 1] + lines[node.end_lineno:])


def test_no_code_reads_the_stored_group_name_directly():
    rest = _body_without("_channel_group_name_for")
    found = re.findall(r"channel\.channel_group\.name|getattr\([^)]*\"channel_group\"", rest)
    assert not found, f"read the group through _channel_group_name_for: {found}"


def test_group_filters_use_the_override_aware_helper():
    assert '_group_name_q("channel_group__name"' not in SOURCE
    assert '_group_name_q("channel__channel_group__name"' not in SOURCE
    assert SOURCE.count("self._group_name_q(") == 2


def test_the_scan_queryset_selects_the_override_group():
    scan = _method("_scan_and_update_channels")
    selected = []
    for node in ast.walk(scan):
        if (isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "select_related"):
            selected.extend(
                arg.value for arg in node.args if isinstance(arg, ast.Constant))
    assert "override__channel_group" in selected


def _channel(group=None, override=None, has_override_attr=True):
    channel = SimpleNamespace(
        channel_group=SimpleNamespace(name=group) if group is not None else None)
    if has_override_attr:
        channel.override = override
    return channel


def _override(group):
    return SimpleNamespace(
        channel_group=SimpleNamespace(name=group) if group is not None else None)


@pytest.mark.parametrize("channel, expected", [
    (_channel("US: PPV", has_override_attr=False), "US: PPV"),
    (_channel("US: PPV", override=None), "US: PPV"),
    (_channel("US: PPV", override=_override(None)), "US: PPV"),
    (_channel("PPV Live Events", override=_override("US: PPV")), "US: PPV"),
    (_channel(None, override=_override("US: PPV")), "US: PPV"),
    (_channel(None, override=None), None),
])
def test_helper_returns_the_effective_group(bare_plugin, channel, expected):
    assert bare_plugin._channel_group_name_for(channel) == expected


def test_helper_falls_back_to_raw_when_override_access_faults(bare_plugin):
    class _Broken:
        channel_group = SimpleNamespace(name="US: PPV")

        @property
        def override(self):
            raise RuntimeError("database went away")

    assert bare_plugin._channel_group_name_for(_Broken()) == "US: PPV"


def test_helper_tolerates_a_channel_without_a_group_attribute(bare_plugin):
    assert bare_plugin._channel_group_name_for(SimpleNamespace()) is None


def test_remove_epg_from_hidden_selects_the_override_group():
    """It reads the group per membership through _get_effective_name (DR-012)."""
    action = _method("remove_epg_from_hidden_action")
    selected = []
    for node in ast.walk(action):
        if (isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "select_related"):
            selected.extend(
                arg.value for arg in node.args if isinstance(arg, ast.Constant))
    assert "channel__override__channel_group" in selected
