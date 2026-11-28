"""effective_group_name and group_filter_lookups: the override group wins.

Dispatcharr's ChannelOverride can carry its own channel_group. An edit to an
auto-synced channel is stored there, and the channel list shows that group in place
of Channel.channel_group. Measured 2026-11-27: 56 auto-synced channels stored in
"PPV Live Events" showed in "US: PPV" through an override, and the scan, which
matched the stored group only, never saw them, so they stayed visible with no guide.
"""

import ecm_parsing
from ecm_parsing import effective_group_name, group_filter_lookups


def test_override_group_wins_over_raw():
    assert effective_group_name("PPV Live Events", "US: PPV") == "US: PPV"


def test_no_override_falls_back_to_raw():
    assert effective_group_name("US: PPV", None) == "US: PPV"


def test_both_missing_gives_none():
    assert effective_group_name(None, None) is None


def test_override_without_raw_group():
    assert effective_group_name(None, "US: PPV") == "US: PPV"


def test_is_exported_from_ecm_parsing():
    assert ecm_parsing.effective_group_name is effective_group_name
    assert ecm_parsing.group_filter_lookups is group_filter_lookups


def test_lookups_for_one_name_on_the_channel_itself():
    assert group_filter_lookups("", ["US: PPV"]) == [(
        {"override__channel_group__name__iexact": "US: PPV"},
        {"override__channel_group__isnull": True,
         "channel_group__name__iexact": "US: PPV"},
    )]


def test_lookups_through_a_relation_prefix():
    (override_terms, raw_terms), = group_filter_lookups("channel__", ["US: NFL"])
    assert override_terms == {"channel__override__channel_group__name__iexact": "US: NFL"}
    assert raw_terms == {"channel__override__channel_group__isnull": True,
                         "channel__channel_group__name__iexact": "US: NFL"}


def test_one_pair_per_name_in_order():
    pairs = group_filter_lookups("", ["A", "B", "C"])
    assert [p[0]["override__channel_group__name__iexact"] for p in pairs] == ["A", "B", "C"]


def test_raw_group_counts_only_when_no_override_group():
    # A channel moved OUT of a configured group by an override must leave the scan,
    # so the raw-group branch always carries the isnull guard.
    for _override_terms, raw_terms in group_filter_lookups("", ["X", "Y"]):
        assert raw_terms["override__channel_group__isnull"] is True


def test_no_names_gives_no_lookups():
    assert group_filter_lookups("", []) == []
