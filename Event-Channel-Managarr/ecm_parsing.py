"""Pure, Django-free parsing helpers for Event Channel Managarr.

This module contains the channel-name date/time extraction logic — the most
bug-prone part of the plugin (see issues #19, #22 and the EU/US date-format
work). It deliberately imports NOTHING from Django or Dispatcharr so it can be
unit-tested on plain CI without a running container.

`plugin.py` imports this module and its `Plugin` methods delegate here, so all
existing call sites keep working unchanged while the logic lives in one testable
place.

Determinism: `extract_date_from_channel_name` accepts an injectable `now` so
tests can pin "today" instead of depending on the wall clock.
"""
from __future__ import annotations

import logging
import re
from datetime import date, datetime, time, timedelta

LOG = logging.getLogger("event_channel_managarr.parsing")

# Single source of truth for the `start:`/`stop:YYYY-MM-DD HH:MM:SS[ AM/PM]`
# event timestamps. Compiled once and shared by the date extractor (Pattern 0)
# and the [PastDate] stop-time check so the two can never drift apart.
EVENT_TS_SUFFIX = r"(\d{4})-(\d{2})-(\d{2})\s+(\d{1,2}):(\d{2}):(\d{2})\s*(?P<ap>[AaPp][Mm])?"
EVENT_TS_RE = {
    "start:": re.compile("start:" + EVENT_TS_SUFFIX),
    "stop:": re.compile("stop:" + EVENT_TS_SUFFIX),
}


def apply_meridiem(hour, meridiem):
    """Convert a 12-hour clock hour to 24-hour given an optional AM/PM token."""
    if not meridiem:
        return hour
    meridiem = meridiem.upper()
    if meridiem == "AM":
        return 0 if hour == 12 else hour
    return hour if hour == 12 else hour + 12


def _attach_clock_time(dt, hh, mm, ap):
    """Return `dt` with an explicit 12-hour clock time applied when one was parsed
    (hour + AM/PM present); otherwise return `dt` unchanged at midnight. Used by the
    numeric M.D / M/D patterns so a trailing '(6.19 7:30 PM ET)' time is preserved
    instead of dropped, letting [PastDate] judge by the real event time (bug-046)."""
    if hh and ap:
        return dt.replace(hour=apply_meridiem(int(hh), ap), minute=int(mm) if mm else 0)
    return dt


def resolve_numeric_date_pair(first, second, current_year, date_format):
    """Resolve a (first, second) numeric pair into a datetime using the configured format.

    date_format: "US" -> MM/DD, "EU" -> DD/MM, "Auto" -> MM/DD with DD/MM
    fallback if month > 12. Returns datetime or None if the pair can't form a
    valid date.
    """
    fmt = (date_format or "Auto").strip()
    if fmt == "EU":
        day, month = first, second
        try:
            return datetime(current_year, month, day)
        except ValueError:
            return None
    if fmt == "US":
        month, day = first, second
        try:
            return datetime(current_year, month, day)
        except ValueError:
            return None
    # Auto: MM/DD first; if month > 12 (or invalid), retry DD/MM.
    try:
        return datetime(current_year, first, second)
    except ValueError:
        try:
            return datetime(current_year, second, first)
        except ValueError:
            return None


# A date without a year moves to the neighbouring year only when it is further than
# this many days from today, which puts the moved date within about three months.
YEARLESS_DATE_MAX_DAYS = 270


def nearest_year(extracted, today, max_days_past=YEARLESS_DATE_MAX_DAYS):
    """Return a date read without a year, moved to the year that puts it near `today`.

    A name such as "1/2 8pm Bills at Jets" is listed in late December, and "12/31" can
    still be listed on 1 January. Reading both in the current year put the first one
    months in the past, so [PastDate] hid it, and the second one months in the future.

    Only a date far from today moves. A leftover "1/15" in August stays in the past, and
    "12/25" listed in May stays in the future. A leap day that the other year does not
    have is returned unchanged.
    """
    days_past = (today - extracted).days
    if days_past > max_days_past:
        year = extracted.year + 1
    elif -days_past > YEARLESS_DATE_MAX_DAYS:
        year = extracted.year - 1
    else:
        return extracted
    try:
        return extracted.replace(year=year)
    except ValueError:
        return extracted


def name_has_stop_timestamp(channel_name):
    """True if the channel name carries an explicit `stop:YYYY-MM-DD HH:MM:SS`
    event-end timestamp. [PastDate] uses this to compare the real end time
    rather than just the calendar date (issue #22)."""
    if not channel_name:
        return False
    return bool(EVENT_TS_RE["stop:"].search(channel_name))


def pair_is_the_all_hours_idiom(match):
    """True when a bare M/D match is the idiom 24/7 rather than a date.

    In Auto and EU format the pair 24/7 resolves to 24 July, so a channel named
    "24/7 Racing Stream" is read as carrying a date months in the past and [PastDate]
    hides it. The idiom is common enough in channel names that this installation has a
    channel group named for it.

    The idiom stands alone, so a pair carrying a clock time is left as a date: a
    European installation legitimately writes 24 July as 24/7, and such a name reads
    "24/7 8pm". `match` is a bare-pair match whose third group is the optional hour.

    Rejecting a pair is the safe direction. A name with no readable date falls to the
    undated rules, which leave the channel visible until their own thresholds decide,
    whereas reading a date that is not there removes the channel from the lineup.

    Nothing here tries to separate an ordinal out of a total, such as the doubleheader
    name "Game 1/2", from a date. The captured baseline in tests carries "Game 10/27"
    and "Race 10/27 8:00 PM", where the same shape after the same word IS the date, and
    1 and 2 are each a valid month and a valid day, so neither the preceding word nor
    the values separate them.
    """
    return match.group(1) == "24" and match.group(2) == "7" and not match.group(3)


def extract_date_from_channel_name(channel_name, date_format="Auto", prefer="start",
                                   now=None, logger=None):
    """Extract a date (with time if present) from a channel name.

    When a name carries both `start:` and `stop:` timestamps, `prefer` selects
    which one Pattern 0 returns: ``"start"`` (default) for "when does it start /
    how far out is it" rules ([FutureDate], [UndatedAge], NoEPG); ``"stop"`` for
    [PastDate] ("has the event ended?", issue #22). Falls back to the other
    prefix when the preferred one is absent, so single-timestamp names are
    unaffected.

    `now` is injectable for deterministic testing (defaults to ``datetime.now()``).
    Returns a ``datetime`` or ``None``.
    """
    log = logger or LOG
    if not channel_name:
        return None
    from dateutil import parser as dateutil_parser

    now = now or datetime.now()
    current_year = now.year
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    date_format = date_format or "Auto"

    # Pattern 0: start:/stop:YYYY-MM-DD HH:MM:SS[ AM/PM].
    # Order by caller preference so [PastDate] can evaluate against stop: (issue #22).
    prefixes = ["stop:", "start:"] if prefer == "stop" else ["start:", "stop:"]
    for prefix in prefixes:
        pattern0 = EVENT_TS_RE[prefix].search(channel_name)
        if pattern0:
            year, month, day, hour, minute, second = map(int, pattern0.groups()[:6])
            hour = apply_meridiem(hour, pattern0.group("ap"))
            try:
                extracted_date = datetime(year, month, day, hour, minute, second)
                log.debug(f"Extracted datetime {extracted_date} from pattern {prefix}YYYY-MM-DD HH:MM:SS[ AM/PM] in '{channel_name}'")
                return extracted_date
            except ValueError:
                pass

    # Pattern 0a: (YYYY-MM-DD HH:MM:SS[ AM/PM]) in parentheses
    pattern0a = re.search(r'\((\d{4})-(\d{2})-(\d{2})\s+(\d{1,2}):(\d{2}):(\d{2})\s*(?P<ap>[AaPp][Mm])?\)', channel_name)
    if pattern0a:
        year, month, day, hour, minute, second = map(int, pattern0a.groups()[:6])
        hour = apply_meridiem(hour, pattern0a.group("ap"))
        try:
            extracted_date = datetime(year, month, day, hour, minute, second)
            log.debug(f"Extracted datetime {extracted_date} from pattern (YYYY-MM-DD HH:MM:SS[ AM/PM]) in '{channel_name}'")
            return extracted_date
        except ValueError:
            pass

    # Pattern 1: M/D/YYYY or M/D/YY — interpreted per date_format setting.
    pattern1 = re.search(r'\b(\d{1,2})/(\d{1,2})/(\d{2,4})\b', channel_name)
    if pattern1:
        first, second, year = map(int, pattern1.groups())
        if year < 100:
            year += 2000
        extracted_date = resolve_numeric_date_pair(first, second, year, date_format)
        if extracted_date is not None:
            log.debug(f"Extracted date {extracted_date.date()} from pattern M/D/YYYY ({date_format}) in '{channel_name}'")
            return extracted_date

    # Pattern 2c: DDth MONTH with optional clock time, e.g., "12 Sep 12:00 PM".
    pattern2c = re.search(
        r'\b(\d{1,2})(?:st|nd|rd|th)?\s+(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)\b'
        r'(?:\s+(\d{1,2}):(\d{2})(?::\d{2})?\s*(?P<ap>[AaPp][Mm])?)?',
        channel_name, re.IGNORECASE)
    if pattern2c:
        day, month_str = pattern2c.group(1), pattern2c.group(2)
        hh, mm, ap = pattern2c.group(3), pattern2c.group(4), pattern2c.group("ap")
        try:
            temp_date = dateutil_parser.parse(f"{month_str} {day} {current_year}")
            hour = apply_meridiem(int(hh), ap) if hh else 0
            minute = int(mm) if mm else 0
            extracted_date = datetime(temp_date.year, temp_date.month, temp_date.day, hour, minute)
            extracted_date = nearest_year(extracted_date, today, max_days_past=180)
            log.debug(f"Extracted datetime {extracted_date} from pattern DDth MONTH[ HH:MM[:SS] AM/PM] in '{channel_name}'")
            return extracted_date
        except (ValueError, dateutil_parser.ParserError):
            pass

    # Pattern 2b: MONTH DD e.g., "Nov 8", "Nov 8 16:00", or "Jun 20 4:00 PM".
    # The time is parsed component-wise (optional :SS, optional AM/PM) and the
    # meridiem applied via apply_meridiem — dateutil is used only for the date so
    # a trailing "PM" can't be silently dropped (bug-047).
    pattern2b = re.search(
        r'\b(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)\s+(\d{1,2})'
        r'(?:\s+(\d{1,2}):(\d{2})(?::\d{2})?\s*(?P<ap>[AaPp][Mm])?)?',
        channel_name, re.IGNORECASE)
    if pattern2b:
        month_str, day = pattern2b.group(1), pattern2b.group(2)
        hh, mm, ap = pattern2b.group(3), pattern2b.group(4), pattern2b.group("ap")
        try:
            temp_date = dateutil_parser.parse(f"{month_str} {day} {current_year}")
            hour = apply_meridiem(int(hh), ap) if hh else 0
            minute = int(mm) if mm else 0
            extracted_date = datetime(temp_date.year, temp_date.month, temp_date.day, hour, minute)
            extracted_date = nearest_year(extracted_date, today, max_days_past=180)
            log.debug(f"Extracted date {extracted_date} from pattern MONTH DD[ HH:MM[:SS] AM/PM] in '{channel_name}'")
            return extracted_date
        except (ValueError, dateutil_parser.ParserError):
            pass

    # Pattern 3: M.D without year e.g., "10.25" — interpreted per date_format setting.
    # An optional trailing 12-hour time ("6.19 7:30 PM") is captured and applied so the
    # event's clock time isn't dropped (bug-046).
    pattern3 = re.search(r'\b(\d{1,2})\.(\d{1,2})\b(?:\s+(\d{1,2})(?::(\d{2}))?\s*([AaPp][Mm]))?', channel_name)
    if pattern3:
        first, second = int(pattern3.group(1)), int(pattern3.group(2))
        extracted_date = resolve_numeric_date_pair(first, second, current_year, date_format)
        if extracted_date is not None:
            extracted_date = _attach_clock_time(extracted_date, pattern3.group(3), pattern3.group(4), pattern3.group(5))
            extracted_date = nearest_year(extracted_date, today)
            log.debug(f"Extracted date {extracted_date} from pattern M.D[ HH:MM AM/PM] ({date_format}) in '{channel_name}'")
            return extracted_date

    # Pattern 4: M/D without year e.g., "10/27" or "15/04" — interpreted per date_format setting.
    # Lookahead excludes "/" (year follows, handled by Pattern 1) and ":" (time
    # range like "1/3:30pm" — second number is hours, not a day). An optional trailing
    # 12-hour time is captured and applied (bug-046).
    # Scanned rather than searched, so a rejected pair does not suppress a real
    # date later in the same name.
    pattern4 = None
    for candidate in re.finditer(
            r'\b(\d{1,2})/(\d{1,2})\b(?![/:])(?:\s+(\d{1,2})(?::(\d{2}))?\s*([AaPp][Mm]))?',
            channel_name):
        if not pair_is_the_all_hours_idiom(candidate):
            pattern4 = candidate
            break
    if pattern4:
        first, second = int(pattern4.group(1)), int(pattern4.group(2))
        extracted_date = resolve_numeric_date_pair(first, second, current_year, date_format)
        if extracted_date is not None:
            extracted_date = _attach_clock_time(extracted_date, pattern4.group(3), pattern4.group(4), pattern4.group(5))
            extracted_date = nearest_year(extracted_date, today)
            log.debug(f"Extracted date {extracted_date} from pattern M/D[ HH:MM AM/PM] ({date_format}) in '{channel_name}'")
            return extracted_date

    log.debug(f"No date found in channel name: '{channel_name}'")
    return None


def coerce_timezone(value):
    """Return a valid IANA timezone name, or ``"UTC"`` as a safe fallback.

    Accepts whatever Dispatcharr has stored for its global time zone — ``None``
    (no settings row), blank, non-string, or an invalid name all return ``"UTC"``.
    The returned string is always stripped of surrounding whitespace. pytz is
    imported lazily so importing this module carries no hard pytz dependency.
    """
    if not isinstance(value, str) or not value.strip():
        return "UTC"
    candidate = value.strip()
    try:
        import pytz
        pytz.timezone(candidate)
    except Exception:
        # Catches both pytz.exceptions.UnknownTimeZoneError (bad name) and
        # ImportError (pytz not installed in the current environment).
        return "UTC"
    return candidate


def timezone_options_with(options, *values):
    """Return a copy of ``options`` that also offers each name in ``values``.

    The timezone dropdown is read from zone1970.tab, which lists canonical names
    only, so the setting's own default ("US/Eastern") was not selectable. Blank and
    non-string values are skipped, a value already offered is not repeated, and the
    result stays sorted by label. ``options`` itself is not modified.
    """
    result = list(options)
    offered = {option.get("value") for option in result}
    for value in values:
        if not isinstance(value, str) or not value.strip():
            continue
        name = value.strip()
        if name not in offered:
            result.append({"label": name, "value": name})
            offered.add(name)
    result.sort(key=lambda option: option["label"])
    return result


def lock_is_stale(mtime, now, max_age_seconds):
    """Return True if a lock acquired at ``mtime`` is older than ``max_age_seconds``.

    Used to decide whether a held scan flock has been leaked/abandoned (e.g. an
    fd inherited by a forked worker that never released it). A real scan finishes
    in seconds, so a lock far older than any plausible scan is treated as stale
    and may be broken. Boundary is exclusive: age == max_age is NOT stale.

    ``mtime`` and ``now`` are epoch seconds (floats). Non-numeric input returns
    False (fail safe: never break a lock we cannot reason about).
    """
    try:
        return (now - mtime) > max_age_seconds
    except TypeError:
        return False


def effective_channel_number(raw_number, override_number):
    """Return the channel number the operator sees, as a float, or None.

    Dispatcharr's ChannelOverride can carry its own channel_number, and the UI shows
    that number in place of Channel.channel_number. So the override wins whenever it
    is set, including 0, which is a real number and not a missing one. Duplicate
    handling and the CSV export must use this value, or they disagree with the UI.
    """
    number = override_number if override_number is not None else raw_number
    if number is None:
        return None
    return float(number)


def effective_group_name(raw_group_name, override_group_name):
    """Return the channel group name the operator sees, or None.

    Dispatcharr's ChannelOverride can carry its own channel_group, and the channel
    list shows that group in place of Channel.channel_group. An edit to an
    auto-synced channel is stored there, so the scan, the per-group settings and the
    CSV must read this value or they disagree with the UI. Measured 2026-11-27: 56
    auto-synced channels stored in one group showed in a configured group through an
    override and were never scanned.
    """
    return override_group_name if override_group_name is not None else raw_group_name


def group_filter_lookups(prefix, group_names):
    """Return the ORM lookups that match a channel's effective group by name.

    One pair per name, in order: the first dict matches the override group, the
    second matches the stored group when there is no override group. The caller ORs
    every lookup. The isnull guard keeps a channel that an override moved OUT of a
    configured group out of the scan. Matching is case-insensitive (bug-049).
    `prefix` is "" on a Channel query and "channel__" on a membership query.
    """
    pairs = []
    for name in group_names:
        pairs.append((
            {f"{prefix}override__channel_group__name__iexact": name},
            {f"{prefix}override__channel_group__isnull": True,
             f"{prefix}channel_group__name__iexact": name},
        ))
    return pairs


def parse_scheduled_times(scheduled_times_str):
    """Split a comma-separated HHMM schedule into accepted times and rejected text.

    Returns ``(times, rejects)``. ``times`` holds ``datetime.time`` objects in the
    order given; ``rejects`` holds the raw text of every entry that could not be
    used, so a caller can tell the user which of their run times will never fire.

    The rejected entries used to be discarded here with no record anywhere. A
    schedule of "0600,2400" therefore armed one run time instead of two, and both
    the settings form and the scheduler reported success. ``2400`` is the common
    case: it is four digits, so a check that only tests the shape accepts it, but
    there is no hour 24 and midnight is written ``0000``.
    """
    times = []
    rejects = []
    if not scheduled_times_str or not scheduled_times_str.strip():
        return times, rejects

    for time_str in scheduled_times_str.split(","):
        time_str = time_str.strip()
        if not time_str:
            continue
        if len(time_str) == 4 and time_str.isdigit():
            hour = int(time_str[:2])
            minute = int(time_str[2:])
            if 0 <= hour < 24 and 0 <= minute < 60:
                times.append(datetime.strptime(time_str, "%H%M").time())
                continue
        rejects.append(time_str)
    return times, rejects


# Default lengths for the two "this name is too short to be an event" rules.
# They are the values those rules used when the numbers were written into the
# rule bodies, so a bare [ShortDescription] or [ShortChannelName] tag behaves
# exactly as it always has.
SHORT_DESCRIPTION_DEFAULT = 15
SHORT_CHANNEL_NAME_DEFAULT = 25

# A colon only separates a name from its description when whitespace follows it.
# Without that lookahead a clock time ("LIVE 10:30") reads as a separator.
_COLON_SEPARATOR_RE = re.compile(r":(?=\s)(.+)$")
_PIPE_SEPARATOR_RE = re.compile(r"\|(.+)$")
_DASH_SEPARATOR_RE = re.compile(r"\s-\s*(.*)$")
_DASH_PRESENT_RE = re.compile(r"\s-\s")


def short_description_match(channel_name, threshold=SHORT_DESCRIPTION_DEFAULT):
    """Return (separator, length) when the text after the first separator is too short.

    Returns None when the name has no separator, or when the description after
    the FIRST separator in the name is at least ``threshold`` characters long.
    Only the first one counts: a colon, pipe or dash after it is part of the
    description. Measuring every separator hid "LIVE EVENT 05 - 1pm Cage
    Warriors 214: Unplugged" on the day of the event, because the colon inside
    the title left 9 characters (measured live, 2026-11-27).

    The threshold used to be written into the rule body as a bare 15, so a
    channel called "NCAAF 25: FS1 [1080p]" was hidden (11 characters after the
    colon) while "NCAAF 26: SEC NETWORK [1080p]" stayed visible (19), and there
    was no way to move the line except to stop using the rule. Callers pass the
    number from the rule tag, for example [ShortDescription:20].
    """
    first = None
    for label, pattern in (("colon", _COLON_SEPARATOR_RE),
                           ("pipe", _PIPE_SEPARATOR_RE),
                           ("dash", _DASH_SEPARATOR_RE)):
        match = pattern.search(channel_name or "")
        if match and (first is None or match.start() < first[1].start()):
            first = (label, match)
    if first is None:
        return None
    label, match = first
    length = len(match.group(1).strip())
    return (label, length) if length < threshold else None


def short_channel_name_match(channel_name, threshold=SHORT_CHANNEL_NAME_DEFAULT):
    """Return the normalized length when a separator-less name is too short.

    Returns None when the name carries any separator at all, or when it is at
    least ``threshold`` characters long. Whitespace is collapsed first so runs
    of spaces and tabs do not inflate the measurement.
    """
    normalized = re.sub(r"\s+", " ", (channel_name or "").strip())
    if (_COLON_SEPARATOR_RE.search(normalized)
            or _PIPE_SEPARATOR_RE.search(normalized)
            or _DASH_PRESENT_RE.search(normalized)):
        return None
    if len(normalized) < threshold:
        return len(normalized)
    return None


# --- undated event windows ------------------------------------------------------
#
# A channel name carrying a clock time but no date, such as
# "Boxing 3 : MOSES vs HRGOVIC  4:00pm". [UndatedAge:N] can only count whole
# calendar days for such a name, so it hides a late event at midnight and keeps a
# finished one until the next day. These two helpers build the real window instead:
# the date the channel was first seen, the time read from the name, the programme
# duration, and a grace period for an event that overruns (issue 28).

# The way a US event channel name writes a clock time: an hour, an optional
# :minute, and an am or pm marker. The marker is REQUIRED here so a bare slot
# number, such as the 07 in "PPV 07 - Main Card", is not read as 7 o'clock.
#
# Both guards are load-bearing. Without the trailing (?![A-Za-z]) the marker matches
# the opening letters of an ordinary word, so "PPV 12 AMERICAN LEGENDS" reads as
# midnight and "ALI vs 8 AMATEUR BOUTS" as 8 o'clock, and [UndatedEnded] would hide
# such a channel on a time that is not in its name at all. The leading (?<![\d:])
# stops a match beginning inside a longer number or inside a clock time.
#
# Only an hour of 0 to 12 and a minute of 0 to 59 match, so "20:00pm" is not a time.
#
# This must stay equal to `us_time_pattern` in plugin.py, which is the copy written
# onto the managed EPG source and therefore the one used for any channel bound to it.
# tests/contract/test_us_pattern_parity.py holds the two together.
_DEFAULT_TIME_OF_DAY = (
    r"(?<![\d:])(?P<hour>0?\d|1[0-2])(?::(?P<minute>[0-5]\d))?\s*(?P<ampm>[AaPp][Mm])(?![A-Za-z])")

# Rewrites a JavaScript named group (?<name> into the Python (?P<name> form while
# leaving a lookbehind (?<= or (?<! alone. Dispatcharr stores its patterns in the
# JavaScript form because its frontend validator rejects the Python one (issue 21).
_JS_NAMED_GROUP_RE = re.compile(r"\(\?<(?![=!])([^>]+)>")


def _compile_time_pattern(time_pattern):
    """Compile a stored time pattern, or return the built-in default. Never raises."""
    if time_pattern:
        for candidate in (time_pattern,
                          _JS_NAMED_GROUP_RE.sub(r"(?P<\1>", time_pattern)):
            try:
                return re.compile(candidate)
            except re.error:
                continue
    return re.compile(_DEFAULT_TIME_OF_DAY)


def time_pattern_problem(time_pattern):
    """Describe why a stored time pattern cannot be used, or return None when it can.

    A pattern that does not compile is silently replaced by the built-in default, which
    is the right thing to do at the point of use because a channel must not go unread
    over a typing mistake. It is the wrong thing to do QUIETLY: the person who typed the
    pattern gets the built-in behaviour instead of theirs with nothing to tell them so.
    The caller has a logger and this gives it something to say.

    Trying the JavaScript to Python conversion is routine rather than a problem, because
    Dispatcharr stores its patterns in the JavaScript form (issue 21), so only a pattern
    that fails BOTH forms is reported.
    """
    if not time_pattern:
        return None
    reason = None
    for candidate in (time_pattern,
                      _JS_NAMED_GROUP_RE.sub(r"(?P<\1>", time_pattern)):
        try:
            re.compile(candidate)
            return None
        except re.error as exc:
            reason = str(exc)
    return reason or "the pattern could not be compiled"


def extract_time_of_day(channel_name, time_pattern=None):
    """Return (hour, minute) on a 24 hour clock for the first clock time in the name.

    Returns None when the name carries no time the pattern can read. The pattern may
    use either the JavaScript (?<name>) or the Python (?P<name>) named-group form and
    is expected to provide an `hour` group plus optional `minute` and `ampm` groups.

    A supplied pattern that does not COMPILE falls back to the built-in default rather
    than raising, because the pattern comes from an EPG source property the user is free
    to edit and a typing mistake must not stop the name being read at all. Call
    `time_pattern_problem` to report that substitution rather than making it silently.

    A supplied pattern that compiles and MATCHES NOTHING is respected: the answer is
    that this name carries no time. It used to fall back to the built-in default here,
    which silently reverted a deliberate narrowing. Narrowing a time pattern so that a
    slot number is not read as an hour is exactly what this plugin had to do to its own
    title pattern (bug-146), so it is a thing users do on purpose.
    """
    if not channel_name:
        return None
    match = _compile_time_pattern(time_pattern).search(channel_name)
    if match is None:
        return None
    groups = match.groupdict()
    try:
        hour = int(groups.get("hour"))
    except (TypeError, ValueError):
        return None
    try:
        minute = int(groups.get("minute") or 0)
    except (TypeError, ValueError):
        # Give up rather than assume o'clock. A minute this function cannot read means
        # it does not know when the event starts, and quietly moving the start up to
        # 59 minutes earlier would move the end of the window with it.
        return None
    hour = apply_meridiem(hour, groups.get("ampm"))
    if not 0 <= hour <= 23 or not 0 <= minute <= 59:
        return None
    return hour, minute


# The day tokens a channel name may state, as a tuple of pairs because this module
# forbids module level mutable state. Full day names and the three football markers
# only. The short forms are deliberately absent: SUN appears in team names such as
# Arizona State Sun Devils and SAT in the broadcaster SAT.1, and a day read out of an
# ordinary word does not widen the event window, it MOVES it, which can hide a channel
# whose event has not started. A name whose day cannot be read safely gets no anchor
# and the caller falls back to the date the channel was first seen.
_NAMED_DAY_TOKENS = (
    ("MONDAY", 0),
    ("TUESDAY", 1),
    ("WEDNESDAY", 2),
    ("THURSDAY", 3),
    ("FRIDAY", 4),
    ("SATURDAY", 5),
    ("SUNDAY", 6),
    ("MNF", 0),
    ("TNF", 3),
    ("SNF", 6),
)


def extract_named_day_of_week(channel_name):
    """Return the weekday a channel name states, Monday as 0, or None.

    Reads the day out of the name rather than inferring one. Only full day names and
    the football markers MNF, TNF and SNF are recognised, for the reason recorded on
    _NAMED_DAY_TOKENS above.

    When a name states more than one day this returns the one that appears EARLIEST IN
    THE NAME. The equivalent method in plugin.py returns the first match in its own
    table instead, so a name reading "Sunday repeat of the Monday game" answers Monday
    there. That is harmless for a rule that only asks whether the day is close to today,
    and wrong for one that resolves the day to a date.
    """
    if not channel_name:
        return None
    try:
        upper = str(channel_name).upper()
    except (TypeError, ValueError):
        return None
    earliest = None
    for token, weekday in _NAMED_DAY_TOKENS:
        found = re.search(r"\b" + token + r"\b", upper)
        if found is not None and (earliest is None or found.start() < earliest[0]):
            earliest = (found.start(), weekday)
    return None if earliest is None else earliest[1]


def resolve_named_day_date(first_seen_date, weekday):
    """Return the date of the first `weekday` on or after `first_seen_date`, or None.

    This is the anchor [UndatedEnded] uses when the name states a day. A slate
    published on a Thursday for a Monday night game is not a Thursday event, and
    anchoring it on the day the channel appeared judges the event finished before it
    has started.

    Resolving FORWARD from the first-seen date, rather than onto the current week,
    is what keeps the answer monotonic. An anchor computed from today would move
    every week, so a channel the provider never removes would re-enter the future
    every week and never retire. Resolving forward can move the anchor by at most six
    days and then stops.

    Returns None for anything it cannot use, so the caller keeps the behaviour it had
    before this function existed rather than acting on a guess.
    """
    if not isinstance(first_seen_date, date):
        return None
    if isinstance(weekday, bool) or not isinstance(weekday, int):
        return None
    if not 0 <= weekday <= 6:
        return None
    return first_seen_date + timedelta(days=(weekday - first_seen_date.weekday()) % 7)


def resolve_default_day_date(first_seen_date, weekday, hour, minute, tz_name,
                             first_seen_at=None):
    """The event date [UndatedEnded] uses for a name that states no day but whose
    channel group has a Default Event Day, or None.

    It is the first `weekday` on or after the first-seen date, as for a day named in
    the name, with one difference: when that day's start time had already passed at
    the moment the channel was first seen, the name is for the FOLLOWING week. A
    provider posts next Sunday's NFL slate on Sunday afternoon, after that day's
    games; anchoring it on the same Sunday judged next week's games finished before
    they were announced (measured 2026-11-22: every game of that day's slate, first
    seen on the Tuesday, stayed hidden all Sunday because the rule ignored the
    group's default day).

    Monotonic like resolve_named_day_date: the anchor moves at most thirteen days
    past the first-seen date and then stops, so a channel the provider never renames
    still retires. Returns None for anything it cannot use, and the plain forward
    date when the first-seen moment or the timezone cannot be read.
    """
    anchored = resolve_named_day_date(first_seen_date, weekday)
    if anchored is None or first_seen_at is None:
        return anchored
    try:
        import pytz
        event_tz = pytz.timezone(str(tz_name).strip())
        start = event_tz.localize(datetime.combine(
            anchored, time(hour=int(hour), minute=int(minute))))
        seen = first_seen_at if first_seen_at.tzinfo else event_tz.localize(first_seen_at)
    except Exception:
        return anchored
    if start <= seen:
        return anchored + timedelta(days=7)
    return anchored


def infer_undated_event_window(first_seen_date, hour, minute, tz_name,
                               duration_minutes, grace_hours):
    """Build (start, hide_after) for an event whose name carries a time but no date.

    `start` is the first-seen date at the parsed time, read in `tz_name`. `hide_after`
    is that start plus the programme duration plus the grace period, so a caller hides
    the channel once the current time passes it.

    Returns None when any input cannot be read: an unknown timezone, an hour and minute
    that do not make a real time, or a duration or grace period that is not a number.
    The caller then has no window, makes no hide decision, and the channel stays visible.

    Every failure gives up rather than substituting a smaller number. An unreadable
    duration used to become zero minutes and an unreadable grace period zero hours,
    which did not abandon the calculation but SHORTENED it, so the channel was hidden
    earlier than any configured value asked for. A shorter window is not a safe
    degradation for a rule whose effect is to remove a channel from the lineup.
    """
    # Imported inside the function, matching coerce_timezone, so the module stays
    # importable on a machine without pytz. The import is inside the try because an
    # ImportError here must produce the same "no window" answer as a bad timezone
    # rather than escaping into the caller, which has no try around its rule loop.
    try:
        import pytz
        event_tz = pytz.timezone(str(tz_name).strip())
    except ImportError:
        return None
    except (pytz.exceptions.UnknownTimeZoneError, AttributeError, TypeError, ValueError):
        return None
    try:
        naive_start = datetime.combine(
            first_seen_date, time(hour=int(hour), minute=int(minute)))
    except (TypeError, ValueError):
        return None
    try:
        duration = max(int(duration_minutes), 0)
        grace = max(int(grace_hours), 0)
    except (TypeError, ValueError):
        return None
    start = event_tz.localize(naive_start)
    return start, start + timedelta(minutes=duration, hours=grace)


def undated_event_has_ended(now, hide_after, first_seen_at=None):
    """Decide whether an undated event channel should be hidden.

    True only when `now` is past `hide_after`. Split out of the rule in plugin.py so the
    decision itself is unit-testable: plugin.py imports Django at module scope and cannot
    be imported outside the container, so anything left in it can only be tested by
    reading its source, which cannot tell a working comparison from a broken one.

    `first_seen_at` is the moment the channel was first recorded. When the inferred window
    closes at or before that moment, the window is not describing an event this channel can
    have been carrying: a channel that appears at 23:00 named for a 1:00am event is named
    for the NEXT 1:00am, not the one seventeen hours before anybody saw it. Hiding on such
    a window would remove a channel whose event has not started. This returns False in that
    case, leaving the channel visible and the decision to [UndatedAge:N].

    A missing `first_seen_at`, which is what a record written by an earlier version carries,
    applies no such check. That preserves the older behaviour for those records rather than
    disabling the rule for them, and each one gains the stamp as soon as its name changes.
    """
    if now is None or hide_after is None:
        return False
    if first_seen_at is not None and hide_after <= first_seen_at:
        return False
    return now > hide_after


# --- [PreEvent:N]: hide a dated, timed event until N minutes before it starts ---

PRE_EVENT_DEFAULT_MINUTES = 15


def pre_event_window(naive_start, tz_name, minutes):
    """Build (start, visible_from) for the [PreEvent:N] rule (issue #33).

    `naive_start` is the date and time the channel name gives, as returned by the
    date extractor, read in `tz_name` (the Channel Name Event Timezone). `visible_from`
    is that start less `minutes`.

    Returns None, so the rule does not apply and the channel stays visible, when the
    name gave no date, when it gave no clock time (the extractor returns midnight for a
    date-only name, the same test [PastDate] uses), when the timezone is unknown, or
    when `minutes` is not a whole number of zero or more. A typo in the tag hides
    nothing rather than hiding every event.
    """
    if naive_start is None:
        return None
    if naive_start.hour == 0 and naive_start.minute == 0:
        return None
    try:
        minutes = int(minutes)
    except (TypeError, ValueError):
        return None
    if minutes < 0:
        return None
    try:
        import pytz
        event_tz = pytz.timezone(str(tz_name).strip())
    except ImportError:
        return None
    except (pytz.exceptions.UnknownTimeZoneError, AttributeError, TypeError, ValueError):
        return None
    start = event_tz.localize(naive_start.replace(tzinfo=None))
    return start, start - timedelta(minutes=minutes)


def pre_event_hides(now, visible_from):
    """True while `now` is before `visible_from`; False when there is no window."""
    if now is None or visible_from is None:
        return False
    return now < visible_from


# --- regex settings fields: alternatives that do not mean what they look like ----

_MAX_REGEX_ALTERNATIVE_PROBLEMS = 10


def _split_top_level_alternatives(pattern):
    """Yield the alternative lists of every level of the pattern that alternates.

    A level is the top of the pattern or the inside of one group. Only a level
    that actually contains an unescaped pipe is yielded, so an ordinary pattern
    with no alternation produces nothing to check.

    The pipe is not special inside a character class and is a literal when it is
    escaped, so both are skipped. Group construct prefixes such as (?:, (?i:,
    (?=, (?<! and (?P<name> are consumed with the opener rather than becoming
    the first characters of an alternative.
    """
    levels = []
    stack = [{"start": 0, "alts": [], "root": True}]
    index = 0
    length = len(pattern)
    while index < length:
        char = pattern[index]
        if char == "\\":
            index += 2
            continue
        if char == "[":
            index += 1
            if index < length and pattern[index] == "^":
                index += 1
            if index < length and pattern[index] == "]":
                index += 1
            while index < length and pattern[index] != "]":
                index += 2 if pattern[index] == "\\" else 1
            index += 1
            continue
        if char == "(":
            index += 1
            index = _skip_group_prefix(pattern, index)
            stack.append({"start": index, "alts": [], "root": False})
            continue
        if char == ")" and len(stack) > 1:
            level = stack.pop()
            level["alts"].append(pattern[level["start"]:index])
            # More than one alternative means the level alternated. The flag this
            # replaced had to be kept in step with the list beside it by hand.
            if len(level["alts"]) > 1:
                levels.append((level["root"], level["alts"]))
            index += 1
            continue
        if char == "|":
            level = stack[-1]
            level["alts"].append(pattern[level["start"]:index])
            level["start"] = index + 1
            index += 1
            continue
        index += 1

    root = stack[0]
    root["alts"].append(pattern[root["start"]:length])
    if len(root["alts"]) > 1:
        levels.append((root["root"], root["alts"]))
    return levels


def _skip_group_prefix(pattern, index):
    """Return the index just past a group construct prefix, if there is one."""
    if index >= len(pattern) or pattern[index] != "?":
        return index
    rest = pattern[index:]
    if rest.startswith("?P<") or rest.startswith("?P="):
        closer = pattern.find(">" if rest.startswith("?P<") else ")", index)
        return index + 3 if closer == -1 else closer + 1
    if rest.startswith("?<=") or rest.startswith("?<!"):
        return index + 3
    if rest.startswith("?<"):
        closer = pattern.find(">", index)
        return index + 2 if closer == -1 else closer + 1
    if len(rest) > 1 and rest[1] in ":=!>":
        return index + 2
    # An inline flag group, either (?i) or (?i:...). Consume up to the colon when
    # one comes before the closing parenthesis, otherwise leave the index alone.
    colon = pattern.find(":", index)
    closer = pattern.find(")", index)
    if colon != -1 and (closer == -1 or colon < closer):
        return colon + 1
    return index


def regex_alternative_problems(pattern):
    """Describe alternatives in a regex settings field that will surprise the operator.

    Returns a list of plain descriptions, empty when there is nothing to say.
    Compilation is checked separately by the caller, and a pattern that does not
    compile returns nothing here so the same field is not reported twice.

    Two shapes are reported, and neither is a syntax error, which is the whole
    point: the pattern compiles and does the wrong thing silently.

    An alternative that begins or ends with a space almost always means a name
    containing a pipe was pasted into the field. A user typed four channel GROUP
    names into Regex: Channel Names to Ignore, separated by pipes, but each group
    name already contained a pipe with spaces around it, so the alternatives the
    engine saw included a bare "USA " and every channel name containing that text
    was skipped.

    LENGTH IS DELIBERATELY NOT A SIGNAL. Flagging a short alternative would
    report "NFL|NHL|NBA", where three-character alternatives are exactly what the
    operator meant. Every alternative in the pasted pattern above carries a
    leading or trailing space, so the whitespace catches the real mistake without
    the false positives.

    An empty alternative is reported because it makes the whole pattern match
    every name, which for the ignore field means nothing is ever scanned.
    """
    # No guard here: _regex_alternative_findings is the single gate for an empty
    # or uncompilable pattern and returns nothing for either.
    found = []
    for kind, alternative in _regex_alternative_findings(pattern):
        if kind == "empty":
            found.append(
                "one alternative is empty, so this pattern matches every "
                "name. Remove the stray pipe character.")
        else:
            found.append(
                f"the alternative {alternative!r} begins or ends with a "
                "space. The pipe character separates alternatives, so this "
                "matches any name containing that text on its own. This "
                "usually means a name that already contained a pipe was "
                "pasted into this field.")
        if len(found) >= _MAX_REGEX_ALTERNATIVE_PROBLEMS:
            break
    return found


def _regex_alternative_findings(pattern):
    """Return (kind, alternative) for every alternative worth reporting.

    kind is "empty" or "space". Shared by the two public functions so the
    classification exists once. Not capped: the caller decides how much to show.
    """
    if not pattern:
        return []
    try:
        re.compile(pattern)
    except re.error:
        return []
    findings = []
    for is_root, alternatives in _split_top_level_alternatives(pattern):
        for alternative in alternatives:
            if alternative == "":
                # Only at the ROOT does an empty alternative make the whole
                # pattern match every name. Inside a group it is the ordinary
                # optional idiom: ^NFL( HD|)$ means the same as ^NFL( HD)?$.
                if is_root:
                    findings.append(("empty", alternative))
            elif not alternative.strip():
                # Whitespace only, which is the word-boundary idiom (?:^| )NFL.
                # Neither empty nor a pasted name, so it is not reported at all:
                # a warning that fires on a correct and common pattern teaches
                # the operator to ignore warnings.
                continue
            elif alternative != alternative.strip():
                findings.append(("space", alternative))
    return findings


def regex_alternative_summary(pattern):
    """One short line naming the problem, or None when there is nothing to say.

    Dispatcharr clips an action toast at roughly 280 characters, from the MIDDLE,
    with no visual marker that anything was cut, and it collapses newlines into
    one paragraph. The full descriptions from regex_alternative_problems belong in
    the log; this is the line the operator actually reads. It is deliberately
    capped well under the clip so the rest of the validation readout survives.
    """
    findings = _regex_alternative_findings(pattern)
    if not findings:
        return None
    count = len(findings)
    noun = "alternative" if count == 1 else "alternatives"
    verb = "looks" if count == 1 else "look"
    kind, alternative = findings[0]
    if kind == "empty":
        return (f"{count} {noun} in this pattern {verb} wrong, the first is "
                "empty so the pattern matches every name")
    shown = alternative if len(alternative) <= 20 else alternative[:20] + "..."
    return (f"{count} {noun} in this pattern {verb} wrong, the first is "
            f"{shown!r} which begins or ends with a space")


# --- the CSV's Rule Effectiveness tally, and the tag it groups by ---------------

# The reason written on a channel hidden because another channel carries the same
# event. It leads with a bracketed tag like every other hide reason, which is what
# makes it appear as "Duplicate" in the hide_rule column and in the Rule
# Effectiveness tally. Before that tag existed a duplicate hide produced no tag at
# all, and the tally counted ten of them under an empty label, printing
# "  : 10 channels" in a user's export (bug-177).
IDENTITY_REGEX_SETTINGS = (
    "regex_channels_to_ignore",
    "regex_mark_inactive",
    "regex_force_visible",
)


def regex_target_name(setting_id, channel_name, effective_name):
    """Return the text an ECM regex setting is matched against.

    Name Source decides which text the hide rules read when they look for an event
    title, date or time: the Dispatcharr channel name, or the name of the first
    stream bound to the channel.

    The three settings in IDENTITY_REGEX_SETTINGS are not reading an event out of a
    name. They pick out a particular channel: skip it, hide it, or keep it visible.
    An operator writes them while looking at the Dispatcharr channel list, and the
    stream bound to a channel can be replaced on any M3U refresh, so the text they
    are matched against stays the channel name whatever Name Source is set to.
    Letting them follow Name Source made them stop matching the channels they were
    written for as soon as Name Source was changed, with nothing reporting it
    (pull request 31, reported by ferteque 2026-09-19).

    Every other caller passes a setting id that is not in that tuple and gets the
    Name Source text, which is the whole point of the setting.
    """
    if setting_id in IDENTITY_REGEX_SETTINGS:
        return channel_name or ""
    return effective_name or ""


DUPLICATE_HIDE_REASON = "[Duplicate] Another channel has the same event and was kept"

# Printed instead of a blank label when a hidden channel carries no tag. A hide
# path added later without one is then visible in the readout rather than silent.
UNTAGGED_RULE_LABEL = "(hidden with no rule tag)"


def hide_rule_tag(reason):
    """Return the bracketed tag a hide reason leads with, or the empty string.

    A reason reads "[PastDate:0] Event date ... is 6 days in the past", and the
    tag is what the CSV's hide_rule column and the Rule Effectiveness tally group
    by. Only a tag at the very START counts: a bracket later in the text is
    ordinary prose, not a rule name.
    """
    if not reason or not reason.startswith("["):
        return ""
    end = reason.find("]")
    if end <= 1:
        return ""
    return reason[1:end]


# Every scan-result action that leaves a channel visible after the run. The two
# forced labels come from the Force Visible regex (plugin.py writes
# "Visible (Forced)" for a channel already visible and "Forced Visible" for one
# it shows). Leaving them out made the kept-guide notice and the Channel Name
# Format hint skip force-visible channels (applied run in the dev container,
# 2026-11-15).
VISIBLE_AFTER_RUN_ACTIONS = frozenset(("Visible", "Show", "Visible (Forced)", "Forced Visible"))


def is_visible_after_run(action):
    """True when a scan-result row's ``action`` leaves the channel visible."""
    return action in VISIBLE_AFTER_RUN_ACTIONS


def kept_guide_summary(rows, dummy_source_names):
    """Count the channels that stay visible on a guide this plugin does not manage.

    ``rows`` are the per-channel result rows of a scan. A row counts when the
    channel is visible after the run (``is_visible_after_run``), is linked
    to a guide, was not taken over by the managed source in this run, and its
    source is not one of ``dummy_source_names`` (every dummy source, whoever
    made it). Returns ``[(source_name, count)]``, largest count first and then
    by name.

    The plugin never replaces a guide that has programmes in it, which is the
    right behaviour and used to be silent: a provider guide that titles every
    block "No EVENT Today" kept 39 visible event channels and the run reported
    only "Managed EPG: 0 attached" (support case, 2026-11-14).
    """
    dummy = set(dummy_source_names or ())
    counts = {}
    for row in rows or ():
        if not is_visible_after_run(row.get("action")):
            continue
        if row.get("has_epg") != "Yes" or row.get("managed_epg_assigned"):
            continue
        source = row.get("epg_source") or ""
        if not source or source in dummy:
            continue
        counts[source] = counts.get(source, 0) + 1
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))


def kept_guide_line(summary, max_sources=3):
    """One line of text for ``kept_guide_summary`` output, or None when it is empty."""
    if not summary:
        return None
    total = sum(count for _, count in summary)
    named = ", ".join(f"{name}: {count}" for name, count in summary[:max_sources])
    if len(summary) > max_sources:
        named += f", +{len(summary) - max_sources} more"
    return (f"{total} visible channel(s) kept another guide ({named}); the "
            f"plugin's guide was not attached to them. Clear their EPG to use it.")


def kept_guide_short(summary, max_sources=2):
    """The toast-sized form of ``kept_guide_line``, or None when it is empty.

    Dry Run and Run Now show a one-line summary, not the full message, so a
    notice that is only in the full message never reaches the person who
    pressed the button.
    """
    if not summary:
        return None
    total = sum(count for _, count in summary)
    named = ", ".join(f"{name}: {count}" for name, count in summary[:max_sources])
    if len(summary) > max_sources:
        named += f", +{len(summary) - max_sources} more"
    return f"{total} kept another guide ({named})"


def placeholder_only_epg_ids(title_rows, pattern):
    """Return the guide ids whose every upcoming programme title matches ``pattern``.

    ``title_rows`` is an iterable of ``(epg_id, title)``, one per upcoming
    programme. ``pattern`` is a compiled regular expression or None. A guide
    with one title that does not match, or with a missing title, is a real
    guide and is left out. With no pattern nothing qualifies.
    """
    if pattern is None:
        return set()
    seen = set()
    real = set()
    for epg_id, title in title_rows or ():
        seen.add(epg_id)
        if not isinstance(title, str) or not pattern.search(title):
            real.add(epg_id)
    return seen - real


def rule_effectiveness(results):
    """Count hidden channels per rule tag. Returns [(label, count)], largest first.

    Ties are broken by label so the CSV header is byte-stable between two runs
    that hid the same channels, which matters because these files get diffed.

    NO HIDDEN CHANNEL IS EVER COUNTED UNDER A BLANK LABEL. That is the whole
    reason this is a function rather than a dict comprehension at the call site.
    The previous version read the hide_rule column with `dict.get(key, "N/A")`,
    whose default fires only when the key is ABSENT, and a duplicate hide had the
    key present and empty. So ten hidden channels were reported as
    "  : 10 channels", which reads as a broken CSV rather than as the answer it
    actually was.
    """
    counts = {}
    for result in results or ():
        if (result.get("action") or "") != "Hide":
            continue
        label = (result.get("hide_rule") or "").strip() or UNTAGGED_RULE_LABEL
        counts[label] = counts.get(label, 0) + 1
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))


# --- age-based cleanup of this plugin's CSV exports ------------------------------
#
# /data/exports IS SHARED. Measured on the live installation, six plugins write
# there: stream_mapparr, epg_janitor, event_channel_managarr, lineuparr,
# iptv_checker and channel_mapparr, 90 files between them. Selecting on the .csv
# suffix alone, or globbing *.csv, deletes other projects' data, and with a seven
# day rule that is most of the directory on the first run. Both the prefix AND the
# suffix must match.
#
# THIS PLUGIN OWNS TWO PREFIXES. plugin.py writes event_channel_managarr_* for the
# scan exports and epg_removal_* for the "Remove EPG from Hidden Channels" export.
# Checked against every sibling project on 2026-09-05: none writes either prefix,
# and EPG-Janitor's own removal export is epg_janitor_removal_, which does not
# start with epg_removal_. plugin.py's Clear CSV Exports action reads these same
# two constants so the two cannot come to disagree about what "ours" means.
CSV_EXPORT_PREFIXES = ("event_channel_managarr_", "epg_removal_")
CSV_EXPORT_SUFFIX = ".csv"

SECONDS_PER_DAY = 86400.0


def is_our_export(name):
    """True when this filename is one of this plugin's CSV exports. Pure.

    PUBLIC because the Clear CSV Exports action asks the same question. That
    action used to spell the rule out again inline, so the delete-everything
    button and the age-based cleanup could come to disagree about which files
    belong to this plugin, in a directory shared with five others.
    """
    return (isinstance(name, str)
            and name.startswith(CSV_EXPORT_PREFIXES)
            and name.endswith(CSV_EXPORT_SUFFIX))


def retention_days_value(value):
    """The configured retention as a whole number of days, or None. Pure.

    None means "do not delete anything", which covers unset, blank, zero,
    negative and anything unusable. A whole number stored as a float is accepted,
    because a number widget can hand back 7.0 for a field the operator typed 7
    into and treating that as off would disable the feature silently. A fraction
    is refused rather than rounded, because rounding is a guess about intent.
    """
    if value is None or isinstance(value, bool):
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        number = float(text)
    except (TypeError, ValueError):
        return None
    if number != int(number):
        return None
    days = int(number)
    return days if days > 0 else None


def retention_days_problem(value):
    """Say why a configured retention cannot be used, or None. Pure.

    "Off" and "you typed something I cannot use" look identical from the outside,
    and the second is worth a log line: the operator sees a number in the
    interface and nothing is ever deleted.
    """
    if value is None or str(value).strip() == "":
        return None
    if isinstance(value, bool):
        return f"expected a number of days, got {value!r}"
    text = str(value).strip()
    try:
        number = float(text)
    except (TypeError, ValueError):
        return f"{text!r} is not a number of days"
    if number != int(number):
        return f"{text!r} is not a whole number of days"
    return None


def csv_exports_to_delete(entries, retention_days, now, protect=None):
    """Which of this plugin's CSV exports are old enough to remove. Pure.

    `entries` is a sequence of (filename, modification time) pairs, normally the
    whole shared export directory. Returns the names to delete, sorted.

    Four rules, each of which exists because of a way this can go wrong.

    OFF UNLESS CONFIGURED. Anything that is not a positive whole number of days,
    including 0, a negative, blank, None and unparseable text, deletes nothing, so
    nobody loses files merely by upgrading.

    THE FILE JUST WRITTEN IS NEVER DELETED, whatever the age arithmetic says.

    ONE OF OURS ALWAYS SURVIVES, so a small number typed into the setting cannot
    empty the directory. The file just written is the natural survivor; otherwise
    it is the most recent.

    A MODIFICATION TIME THAT IS NOT A NUMBER IS SKIPPED ENTIRELY rather than kept.
    Keeping it looks harmless and is not: every comparison against it is false, so
    it wins the "which is newest" test, becomes the survivor, and every readable
    file is deleted instead of one being kept.

    The age comparison is strict, so a file exactly N days old is not older than
    N days.
    """
    days = retention_days_value(retention_days)
    if days is None:
        return []

    ours = []
    for name, mtime in entries or ():
        if not is_our_export(name):
            continue
        try:
            stamp = float(mtime)
        except (TypeError, ValueError):
            continue
        if stamp != stamp:  # a NaN: its age cannot be compared
            continue
        ours.append((name, stamp))
    if not ours:
        return []

    survivor = protect if any(name == protect for name, _ in ours) else None
    if survivor is None:
        survivor = max(ours, key=lambda pair: (pair[1], pair[0]))[0]

    cutoff = float(now) - days * SECONDS_PER_DAY
    return sorted(name for name, stamp in ours
                  if stamp < cutoff and name != survivor)


def prune_csv_exports(directory, retention_days, now=None, protect=None,
                      logger=None, listdir=None, getmtime=None, remove=None):
    """Delete this plugin's CSV exports in `directory` older than retention_days.

    Returns how many were removed. NEVER RAISES: this runs immediately after a
    successful export, and a failure to tidy up must not turn that export into a
    reported error.

    The three directory calls are arguments so this half is testable with no
    filesystem, the same reason compile_pattern takes an injectable engine. The
    decision itself is csv_exports_to_delete, which touches nothing.
    """
    import os
    import time

    listdir = os.listdir if listdir is None else listdir
    getmtime = os.path.getmtime if getmtime is None else getmtime
    remove = os.remove if remove is None else remove
    now = time.time() if now is None else now

    # Decide BEFORE touching the filesystem. Retention is off by default, and the
    # shared export directory held 126 files when this was measured, so without
    # this every export paid one listdir and 126 stat calls to produce an empty
    # list on the default setting.
    if retention_days_value(retention_days) is None:
        # Distinguish "switched off" from "configured with something unusable".
        # The second leaves the operator looking at a number in the interface
        # while nothing is ever deleted, so it gets a line to explain itself.
        problem = retention_days_problem(retention_days)
        if problem and logger is not None:
            logger.warning(
                f"Delete CSV Exports Older Than is set to something unusable, so "
                f"no export is being deleted: {problem}")
        return 0

    try:
        names = listdir(directory)
    except OSError:
        return 0

    entries = []
    for name in names:
        # Only our own files are stat'd. The other 112 in that directory belong
        # to five sibling plugins and can never be selected anyway.
        if not is_our_export(name):
            continue
        try:
            entries.append((name, getmtime(os.path.join(directory, name))))
        except OSError:
            # It vanished between listing and asking, so there is nothing to delete.
            continue

    removed = 0
    for name in csv_exports_to_delete(entries, retention_days, now, protect):
        try:
            remove(os.path.join(directory, name))
            removed += 1
            if logger is not None:
                logger.info(f"Deleted CSV export older than {retention_days} days: {name}")
        except OSError as exc:
            if logger is not None:
                logger.warning(f"Could not delete old CSV export {name}: {exc}")
    return removed


# --- the preamble on the CSV reports this plugin writes --------------------------
#
# WHOLE FILE PLAIN ASCII ON PURPOSE. A spreadsheet opening a CSV under another
# codepage turns any other character into mojibake, so nothing this plugin writes
# into the preamble may leave ASCII. A value the OPERATOR typed, such as a channel
# group name carrying an emoji, is passed through untouched: it is their text and
# mangling it would be worse than the codepage risk.

REPORT_INTRO_LINES = (
    "Event Channel Managarr channel visibility report.",
    "Every line starting with # is a preamble. Tell your spreadsheet to skip "
    "these lines, or delete them, before reading the columns below.",
)

# How each setting is written in the interface, and how to render its value.
# THE LABEL IS THE ONE ON THE SETTINGS FORM, so a reader who wants to change what
# they are looking at can find it. The internal ids are no help there and one of
# them is actively misleading: auto_set_dummy_epg_on_hide says set and it REMOVES.
#
# kind: "yesno" for a checkbox, "hours" for a number of hours, "days" for a
# number of days, "plain" otherwise.
SETTINGS_REPORT = (
    ("timezone", "Timezone (read from Dispatcharr, not a plugin setting)", "plain"),
    ("channel_profile_name", "Channel Profile Names", "plain"),
    ("channel_groups", "Channel Groups", "plain"),
    ("name_source", "Name Source", "plain"),
    ("stream_name_groups", "Stream Name Groups", "plain"),
    ("group_default_event_day", "Default Event Day by Group", "plain"),
    ("date_format", "Date Format in Channel Names", "plain"),
    ("hide_rules_priority", "Hide Rules Priority", "plain"),
    ("regex_channels_to_ignore", "Regex: Channel Names to Ignore", "plain"),
    ("regex_mark_inactive", "Regex: Mark Channel as Inactive", "plain"),
    ("regex_force_visible", "Regex: Force Visible Channels", "plain"),
    ("past_date_grace_hours", "Past Date Grace Period", "hours"),
    ("undated_event_grace_hours", "Undated Event Grace Period", "hours"),
    ("duplicate_strategy", "Duplicate Handling Strategy", "plain"),
    ("keep_duplicates", "Keep Duplicate Channels", "yesno"),
    ("auto_set_dummy_epg_on_hide", "Auto-Remove EPG on Hide", "yesno"),
    ("manage_dummy_epg", "Manage Dummy EPG", "yesno"),
    ("override_existing_epg", "Replace Guides That Have No Programmes", "yesno"),
    ("placeholder_guide_titles", "Regex: Placeholder Guide Titles", "plain"),
    ("dummy_epg_channel_format", "Channel Name Format", "plain"),
    ("dummy_epg_event_duration_hours", "Event Duration", "hours"),
    ("dummy_epg_event_timezone", "Channel Name Event Timezone", "plain"),
    ("group_epg_source_map", "Per-Group EPG Sources", "plain"),
    ("scheduled_times", "Scheduled Run Times", "plain"),
    ("enable_scheduled_csv_export", "Enable Scheduled CSV Export", "yesno"),
    ("csv_retention_days", "Delete CSV Exports Older Than", "days"),
    ("auto_rescan_on_m3u_refresh", "Auto-rescan after M3U refresh", "yesno"),
    ("rate_limiting", "Rate Limiting", "plain"),
)

def setting_is_true(value, default=False):
    """Is this stored checkbox on? The ONE rule, shared with the run. Pure.

    Dispatcharr stores some of these booleans as the STRING "true", and this
    mirrors Plugin._get_bool_setting exactly, which delegates here.

    THE TWO USED TO DISAGREE and the report was the loser. An earlier version of
    yes_no accepted "1", "on" and "yes" as true while the run accepted only
    "true", so a checkbox stored as "on" printed Yes in the CSV preamble while
    the scan acted on False. A report whose whole job is to explain a run must
    not be able to contradict it, so there is one rule and both callers use it.
    """
    if value is None:
        return bool(default)
    if isinstance(value, str):
        return value.strip().lower() == "true"
    return bool(value)


def yes_no(value):
    """Render a stored checkbox as Yes or No, saying what the RUN does. Pure."""
    return "Yes" if setting_is_true(value) else "No"


# Channel Name Format "AT": the managed dummy EPG patterns for names that put the
# event date after an @ sign, as one sports provider names every league slot:
#   "NHL Game Pass 01: Kraken @ Red Wings @ 9 Oct 07:00 PM ET"
#   "MLB 02 | Los Angeles Dodgers at Atlanta Braves NATIONAL @ 7 Oct 06:00 PM ET"
#   "NCAA Baseball 01: Oklahoma vs #5 North Carolina @ Jun 22 07:00 PM ET"
# The date may be day first ("9 Oct") or month first ("Jun 22"). The patterns are
# handed to Dispatcharr's dummy EPG renderer, which reads the groups title, hour,
# minute, ampm, month and day, accepts a month name under "month", and takes the
# year from the current date. Named groups use the JavaScript (?<name>) form for the
# reason given beside the US patterns in plugin.py, and no group name is used twice,
# because Python's re rejects a repeated name.
#
# Every part is anchored on an @ that is followed by a date, because the title can
# carry its own @ ("Kraken @ Red Wings"). A month is only read as a whole word, so
# "Marlins" or "Mayweather" after an @ is not taken for March or May.
_AT_MONTHS = (
    r"(?:January|February|March|April|June|July|August|September|October|November"
    r"|December|Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)"
)
# "t?" admits "Sept", which the renderer cannot look up, so the month group below
# stops before it and captures "Sep".
_AT_MONTH_WORD = _AT_MONTHS + r"t?\.?(?![A-Za-z])"
_AT_DATE_WORDS = (
    r"(?:\d{1,2}\s+" + _AT_MONTH_WORD
    + r"|" + _AT_MONTH_WORD + r"\s+\d{1,2}(?:st|nd|rd|th)?(?![\d:]))"
)
# "(?![\d:])" after a month-first day stops "@ Oct 7:30 PM", which carries no day,
# from reading the clock hour 7 as the day. AT_DATE_PATTERN applies the same guard.

# The slot prefix holds no colon or pipe, so the title starts after the FIRST
# "NN:" or "NN |" and keeps any colon of its own ("NHL on TNT: Penguins at Capitals").
AT_TITLE_PATTERN = (
    r"^[^:|]*?\d{1,3}\s*[:|]\s*(?<title>.+?)\s*@\s*(?=" + _AT_DATE_WORDS + r")"
)
# The clock time is read only where it follows the @ date, so a number in the title
# ("Nets vs 76ers", "#5 North Carolina") can never be taken for the air time. The am/pm
# marker is optional: without it the renderer reads the hour as a 24-hour clock.
#
# The lookahead before the hour refuses an hour above 12 beside am/pm ("20:00pm") and a
# minute above 59. Dispatcharr checks neither, and the error it raises blanks the channel
# in the guide and ends the XMLTV export early (measured 2026-12-12).
AT_TIME_PATTERN = (
    r"@\s*" + _AT_DATE_WORDS + r"(?:,?\s+\d{4})?,?\s+"
    r"(?!(?:1[3-9]|[2-9]\d)(?::\d{2})?\s*[AaPp][Mm](?![A-Za-z\d])|\d{1,2}:[6-9]\d)"
    r"(?<hour>\d{1,2})(?::(?<minute>\d{2}))?\s*(?<ampm>[AaPp][Mm])?(?![A-Za-z\d])"
)
# Superseded on 2026-12-12 by the pattern above. plugin.py lists it as a stock default, so
# a source still carrying it is upgraded.
AT_TIME_PATTERN_ANY_HOUR = (
    r"@\s*" + _AT_DATE_WORDS + r"(?:,?\s+\d{4})?,?\s+"
    r"(?<hour>\d{1,2})(?::(?<minute>\d{2}))?\s*(?<ampm>[AaPp][Mm])?(?![A-Za-z\d])"
)
# Two lookaheads from the same @ read the month and the day whichever comes first.
AT_DATE_PATTERN = (
    r"@\s*(?=(?:\d{1,2}\s+)?(?<month>" + _AT_MONTHS + r")t?\.?(?![A-Za-z]))"
    r"(?=(?:[A-Za-z]+\.?\s+)?(?<day>\d{1,2})(?![\d:]))"
)


# How a stored choice is written in the interface. The report uses the interface
# wording, because "lowest_number" is not a phrase anyone can find on the settings
# form. tests/contract/test_report_value_labels.py holds this equal to the options
# the form actually offers, so the two cannot drift.
SETTING_VALUE_LABELS = {
    "name_source": (("Channel_Name", "Channel Name"), ("Stream_Name", "Stream Name")),
    "date_format": (("Auto", "Auto-detect (recommended)"), ("US", "US (MM/DD)"),
                    ("EU", "EU (DD/MM)")),
    "duplicate_strategy": (("lowest_number", "Keep Lowest Channel Number"),
                           ("highest_number", "Keep Highest Channel Number"),
                           ("longest_name", "Keep Longest Channel Name")),
    "dummy_epg_channel_format": (
        ("US", "US:  PPV/LIVE EVENT ##: Title (MM.DD HH:MM AM/PM TZ)"),
        ("SE", "SE:  PREFIX | Title | DDD DD Mon HH:MM TZ | extras | channel name"),
        ("AT", "AT:  PREFIX ##: Title @ DD Mon HH:MM AM/PM TZ")),
    "rate_limiting": (("none", "None (fastest)"), ("low", "Low (~0.05s / channel)"),
                      ("medium", "Medium (~0.2s / channel)"),
                      ("high", "High (~0.5s / channel)")),
}


def value_label(setting_id, value):
    """The interface wording for a stored choice, or the stored value unchanged.

    An unrecognised value is returned as it is rather than hidden, so a stored
    value the plugin does not know about is visible in the report instead of
    being quietly translated into something it is not.
    """
    for stored, label in SETTING_VALUE_LABELS.get(setting_id, ()):
        if stored == value:
            return label
    return value


def _plural(text, unit):
    """"1 hour" rather than "1 hours", without pretending to know English."""
    try:
        one = float(text) == 1
    except (TypeError, ValueError):
        one = False
    return f"{text} {unit}" if one else f"{text} {unit}s"


def _unset_with_default(setting_id, default, unit=None):
    """One phrasing for "nothing is stored, so this is what happens instead".

    The default is passed IN from the plugin's live field list rather than written
    down here, so this can never announce a default the plugin no longer uses.
    """
    if default is None or str(default).strip() == "":
        return "not set"
    shown = str(default).strip()
    shown = _plural(shown, unit) if unit else str(value_label(setting_id, shown))
    return f"not set, so the default applies: {shown}"


def _one_line(value):
    """Collapse a stored value onto one line. Pure.

    The caller writes each preamble line as "# " + line + a newline, so a raw
    newline in a value ENDS the comment prefix and the rest of it lands in the
    CSV as data rows ahead of the column header. Per-Group EPG Sources is
    documented as one mapping per line, so this is reachable as soon as an
    operator configures a second mapping. Applied to EVERY kind, not only text:
    a property test over all of them found the number kinds still leaking.
    """
    return " / ".join(part.strip() for part in str(value).splitlines() if part.strip())


def _render(setting_id, kind, value, default=None):
    if kind == "yesno":
        return yes_no(value)
    unset = value is None or str(value).strip() == ""
    if kind == "hours":
        if unset:
            return _unset_with_default(setting_id, default, "hour")
        return _plural(_one_line(value), "hour")
    if kind == "days":
        if unset or str(value).strip() in ("0", "0.0"):
            return "not set, which keeps every export"
        return _plural(_one_line(value), "day")
    if unset:
        # An unset CHOICE still has an effect, because the plugin falls back to its
        # own default. Printing "(empty)" implied nothing was being applied, which a
        # user read as duplicate handling being off while it was running normally.
        # The default is passed IN rather than written down here, so this can never
        # announce a default the plugin no longer uses. It comes AFTER the units
        # branches above: naming the retention default as a bare "0" says less than
        # "keeps every export", which is what those branches already say.
        if default is not None and str(default).strip() != "":
            return _unset_with_default(setting_id, default)
        return "(empty)"
    # A newline here would end the "# " comment prefix the caller adds, so the
    # rest of a multi-line setting would land in the CSV as data rows AHEAD of
    # the column header. group_epg_source_map is documented as one mapping per
    # line, so this is reachable as soon as an operator configures two of them.
    return _one_line(value_label(setting_id, str(value).strip()))


def settings_report_lines(settings, defaults=None):
    """The indented "  Label: value" lines for the report preamble. Pure.

    Every setting that changes what a run does is listed, including the ones that
    are off, because a reader working out why a run behaved as it did needs to see
    that a setting was off rather than find it missing and wonder.

    `defaults` maps a setting id to the value the plugin falls back to when nothing
    is stored. Pass the plugin's OWN live field defaults, never a copy: an unset
    setting still has an effect, and a report that prints "(empty)" for it says the
    opposite of what happens.
    """
    settings = settings or {}
    defaults = defaults or {}
    return [f"  {label}: {_render(sid, kind, settings.get(sid), defaults.get(sid))}"
            for sid, label, kind in SETTINGS_REPORT]


BUILTIN_ALL_PROFILE_NAMES = ("all", "all channels", "all profiles")
BUILTIN_ALL_PROFILE_HINT = (
    "'All' is Dispatcharr's built-in view of every channel, not a Channel Profile, "
    "so this plugin cannot hide channels in it. Create a Channel Profile, add your "
    "channels to it, and enter that profile's name here."
)


def builtin_all_profile_hint(missing_profile_names):
    """Return the explanation to append when a configured profile is Dispatcharr's "All".

    The picker's "All" entry is a synthetic view, not a ChannelProfile row, so a name
    that matched no row and reads as "all" can never work. Returns the hint when any
    of the unmatched names is one of those words (case and surrounding space ignored),
    otherwise an empty string.
    """
    for name in missing_profile_names or ():
        if str(name).strip().lower() in BUILTIN_ALL_PROFILE_NAMES:
            return BUILTIN_ALL_PROFILE_HINT
    return ""


# --- Default Event Day by Group, and the [WrongDayOfWeek] tolerance -----------------
#
# A provider can name a weekly slate with a kickoff time and no date or day word
# ("NFL  | 10 - 1pm Giants at Commanders"). Nothing then knows which day the game is
# on, so the channel shows, and Dispatcharr's dummy guide draws the game, on every
# day. A group's default day supplies the missing day to [WrongDayOfWeek], and the
# rule's number sets how many days either side still count: [WrongDayOfWeek:0] is the
# named day only, while plain [WrongDayOfWeek] keeps the historical one day either
# side for names whose day can roll over another viewer's calendar.

WEEKDAY_WORDS = {
    "monday": 0, "mon": 0, "tuesday": 1, "tue": 1, "tues": 1, "wednesday": 2, "wed": 2,
    "thursday": 3, "thu": 3, "thur": 3, "thurs": 3, "friday": 4, "fri": 4,
    "saturday": 5, "sat": 5, "sunday": 6, "sun": 6,
}
WEEKDAY_NAMES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
WRONG_DAY_DEFAULT_TOLERANCE = 1
WRONG_DAY_MAX_TOLERANCE = 3


def parse_group_default_days(raw):
    """Parse 'Group = Day' lines. Returns (mapping, problems). Pure, never raises.

    `mapping` is casefolded group name -> weekday number (0 Monday .. 6 Sunday).
    `problems` holds one plain-language string per line that was skipped.
    """
    mapping, problems = {}, []
    if raw is None:
        return mapping, problems
    try:
        text = str(raw)
    except Exception:
        return mapping, ["the default event day setting could not be read as text"]
    for number, line in enumerate(text.splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        group, sep, day = line.partition("=")
        group, day = group.strip(), day.strip()
        if not sep or not group or not day:
            problems.append(f"line {number} {line!r} is not written as Group Name = Day")
            continue
        weekday = WEEKDAY_WORDS.get(day.casefold())
        if weekday is None:
            problems.append(f"line {number}: {day!r} is not a day of the week")
            continue
        key = group.casefold()
        if key in mapping:
            problems.append(f"line {number}: {group!r} is already given a day above; "
                            f"keeping {WEEKDAY_NAMES[mapping[key]]}")
            continue
        mapping[key] = weekday
    return mapping, problems


def wrong_day_hides(named_day, default_day, today, tolerance):
    """[WrongDayOfWeek]: should the channel hide today? Returns (hide, day, source). Pure.

    `named_day` is the day read from the name, `default_day` the group's default day,
    both 0 Monday .. 6 Sunday or None. The name wins. `tolerance` is the rule's
    number: None keeps the historical 1, and anything else is clamped to 0..3, since 3
    either side already allows every day. `source` is "name", "group default" or None.
    """
    if named_day is not None:
        day, source = named_day, "name"
    elif default_day is not None:
        day, source = default_day, "group default"
    else:
        return False, None, None
    if tolerance is None:
        tolerance = WRONG_DAY_DEFAULT_TOLERANCE
    tolerance = max(0, min(WRONG_DAY_MAX_TOLERANCE, int(tolerance)))
    distance = min((day - today) % 7, (today - day) % 7)
    return distance > tolerance, day, source


def scheduler_threads_to_stop(threads, name, stop_attr, current=None):
    """Which scheduler threads to stop, each with its stop event. Pure, never raises.

    Returns ``[(thread, stop_event_or_None), ...]`` for every live thread named
    ``name`` other than ``current``. A thread started by a plugin version older
    than the per-thread stop event has no ``stop_attr`` and is returned with
    None, so the caller can report it rather than mistake it for a stopped one.
    """
    found = []
    for thread in threads or ():
        try:
            if thread is current or getattr(thread, "name", None) != name:
                continue
            if not thread.is_alive():
                continue
            found.append((thread, getattr(thread, stop_attr, None)))
        except Exception:
            continue
    return found


def status_for_dispatcharr(result):
    """Mark a successful scan that ended with notices, and a "warning" result,
    as "partial". Pure, never raises.

    Dispatcharr 0.34 draws a "partial" result as an orange notification and a
    yellow badge in the action's run history, so a run whose summary carries a
    notice (a setting that matched nothing, kept guides, a better name format)
    no longer looks like a plain success. 0.34 knows no "warning" status: it
    draws one green and records it as ok, so Validate Configuration finding
    problems looked like a pass. 0.33 shows no status, so nothing changes
    there. Apply this only where a result leaves the plugin: code inside the
    plugin tests for "success". Returns ``result``, changed in place.
    """
    try:
        if not isinstance(result, dict):
            return result
        if result.get("status") == "warning":
            result["status"] = "partial"
        elif (result.get("status") == "success"
                and (result.get("results") or {}).get("notices")):
            result["status"] = "partial"
    except Exception:
        pass
    return result


def placeholder_regex_notice(text):
    """The short toast notice for an invalid Placeholder Guide Titles pattern,
    or None when the setting is empty or compiles. Pure, never raises.

    The pattern is compiled the way the override check compiles it
    (case-insensitive). An invalid pattern replaces no guide, which used to be
    reported only in the log and by Validate Configuration.
    """
    try:
        pattern = str(text or "").strip()
        if not pattern:
            return None
        re.compile(pattern, re.IGNORECASE)
        return None
    except re.error as exc:
        return f"Placeholder Guide Titles regex is invalid and was ignored ({exc})"
    except Exception:
        return None
