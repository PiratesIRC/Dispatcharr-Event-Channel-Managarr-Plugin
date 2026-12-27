"""A date without a year must be read in the year that puts it near today.

Numeric dates were always read in the current year, so a game named "1/2" was past
from the day it was listed in late December until 1 January, and on 2 January a game
named "12/31" was next December.
"""
from datetime import datetime

import ecm_parsing
import pytest

DEC_28 = datetime(2026, 12, 28, 9, 0)
JAN_1 = datetime(2027, 1, 1, 0, 30)


def _read(name, now, fmt="Auto"):
    return ecm_parsing.extract_date_from_channel_name(name, date_format=fmt, now=now)


@pytest.mark.parametrize("name,fmt,expected", [
    ("NFL | 01 - 1/2 8pm Bills at Jets", "Auto", datetime(2027, 1, 2, 20, 0)),
    ("NFL | 01 - 1/3 Bills at Jets", "Auto", datetime(2027, 1, 3)),
    ("Boxing 1.2 7:30 PM", "Auto", datetime(2027, 1, 2, 19, 30)),
    ("Darts 02/01 Final", "EU", datetime(2027, 1, 2)),
    ("NFL Jan 2 8:00 PM", "Auto", datetime(2027, 1, 2, 20, 0)),
    ("Darts 2 Jan 20:00", "Auto", datetime(2027, 1, 2, 20, 0)),
])
def test_a_january_date_listed_in_december_is_next_january(name, fmt, expected):
    assert _read(name, DEC_28, fmt) == expected


@pytest.mark.parametrize("name,fmt,expected", [
    ("NFL | 01 - 12/31 8pm Bills at Jets", "Auto", datetime(2026, 12, 31, 20, 0)),
    ("Boxing 12.31 7:30 PM", "Auto", datetime(2026, 12, 31, 19, 30)),
    ("Darts 31/12 Final", "EU", datetime(2026, 12, 31)),
    ("NFL Dec 31 8:00 PM", "Auto", datetime(2026, 12, 31, 20, 0)),
    ("Darts 31 Dec 20:00", "Auto", datetime(2026, 12, 31, 20, 0)),
])
def test_a_december_date_still_listed_in_january_is_last_december(name, fmt, expected):
    assert _read(name, JAN_1, fmt) == expected


@pytest.mark.parametrize("name,now,expected", [
    # A leftover from months ago stays in the past: it is not next year's event.
    ("NFL 1/15 Bills at Jets", datetime(2026, 8, 20), datetime(2026, 1, 15)),
    # An event listed months ahead stays in the future.
    ("NFL 12/25 Bills at Jets", datetime(2026, 5, 20), datetime(2026, 12, 25)),
    ("NFL 12/26 Bills at Jets", DEC_28, datetime(2026, 12, 26)),
    ("NFL 1/2 Bills at Jets", JAN_1, datetime(2027, 1, 2)),
    # A year written in the name is never changed.
    ("NFL 1/2/2026 Bills at Jets", DEC_28, datetime(2026, 1, 2)),
    # Month names moved forward after 180 days before this change, and still do.
    ("NFL Jan 15 Bills at Jets", datetime(2026, 8, 20), datetime(2027, 1, 15)),
])
def test_other_dates_keep_their_reading(name, now, expected):
    assert _read(name, now) == expected


def test_a_leap_day_that_the_other_year_does_not_have_is_left_alone():
    assert _read("UFC 2/29 Main Card", datetime(2028, 12, 28)) == datetime(2028, 2, 29)
