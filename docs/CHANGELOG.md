# Changelog

Every released version, newest first, with a link to its release notes. The notes
on each release page describe what you will notice, and
they are the authoritative record; this page is an index.

Versions are calendar-based: `Major.YY.DDDHHMM`, where `DDD` is the day of the year
and `HHMM` the UTC time of the version bump. A higher version is always later.

## 1.26.3611911 (2026-12-27)

### Fixed

- **Dates around New Year are read in the right year.** A name with a numeric date and no year was always read in the current year, so a game named "1/2 8pm" and listed in late December counted as months old and stayed hidden until 1 January. From 1 January, a leftover "12/31" counted as next December. A date without a year is now read in the year that puts it near today. A year written in the name is never changed.

## 1.26.3611600 (2026-12-27)

### Fixed

- **A date in the channel name now wins over the group's Default Event Day.** With "US: NFL = Sunday" set, a game named "12/25 4:30pm Bills at Broncos" was hidden on its own day because that day was not a Sunday. The default day is now used only for a name that carries no date. The reason column in the CSV says when the day came from a date in the name.

## 1.26.3581201 (2026-12-24)

### Removed

- **The plugin no longer sends usage counts.** Earlier versions sent the number of channel visibility changes and a random install id to a server run by the author, and the setting was on by default. The code that sent them and its setting are gone, the plugin sends no telemetry, and it no longer declares outbound network access to Dispatcharr. The server stopped accepting reports on 2026-12-23, and everything it had stored was deleted. A `usage` folder left in the plugin's data folder is not used any more, and you can delete it. This answers the Plugin Hub audit (Dispatcharr/Plugins#722).

### Fixed

- **An impossible time in a channel name no longer cuts the guide short.** A name with a time such as "20:00pm" made Dispatcharr fail while it built the guide: that channel had no guide entry, and the exported guide file ended before the remaining dummy guide channels. The plugin's time patterns now accept only hours 0 to 12 and minutes 0 to 59 beside am or pm.
- **Existing guide sources get the corrected time pattern.** With Manage Dummy EPG on, the next applied run replaces the time pattern on the plugin's guide sources, including the ones you set in Per-Group EPG Sources. It does this only where the pattern is still an unedited older default. A pattern you changed is kept, so check it if it accepts hours above 12.

### Changed

- **The help for Auto-rescan after M3U refresh now says which channels come back.** On each refresh, Dispatcharr's Auto Channel Sync un-hides the channels it created itself, not every channel in the group. The user guide says the same.

## 1.26.3321948 (2026-11-28)

### Fixed

- **Channels whose group was changed by an override are now scanned in that group.** Dispatcharr shows a channel in the group set on its override, but the plugin read the group the channel is stored in. Auto-synced channels shown in a configured group, such as US: PPV, were never scanned. The scan, Remove EPG from Hidden, Stream Name Groups, Default Event Day by Group, Per-Group EPG Sources, Validate Configuration and the CSV group column now use the group Dispatcharr shows. A channel that an override moves out of a configured group leaves the scan.
- **`[ShortDescription]` measures only the text after the first colon, pipe or dash.** It measured every separator in the name, so "LIVE EVENT 05 - 1pm Cage Warriors 214: Unplugged" was hidden on event day because "Unplugged" is short.
- **UFC channel names with a `start:` time stamp are hidden at the right time.** The hide rules read the stamp as Dispatcharr's local time, which kept a UFC channel visible about seven hours past its end. They now read it at UTC+1, the same zone the guide uses. If the timezone they compare against cannot be loaded, the log says so once per scan.

### Added

- **UFC names with a start stamp get a guide.** Names such as "UFC 02: ... start:2026-10-04 01:00:00" move to a new dummy source, ECM UFC Dummy, which reads the stamp at UTC+1 and shows the event title. The UTC+1 zone was worked out from published broadcast times, not stated by the provider.
- **"Boxing N" is read as a slot label.** A name such as "Boxing 1 | BKb 61 7PM" now gets an event at 7 PM Eastern in the guide instead of the fallback block.

## 1.26.3302104 (2026-11-26)

This release answers the Plugin Hub storage audit, issue #619.

### Fixed

- **The upgrade copy of your files is more complete.** The rotated run ledger (`ledger.jsonl.1`) now moves with the other files, so the Visibility Changes total stays right after an upgrade.
- **The upgrade copy recovers from a failed first copy.** Old tally lines are counted once, and a failed copy is retried in the same run instead of waiting for a restart.
- **Scheduled runs read the newer settings file.** A settings save made by the previous version after the upgrade is no longer missed by the scheduled run. The warning about a missing settings file appears once per start, not on every load.
- **The plugin's private files are owner-only.** Files it writes in its data folder, including temporary files, are readable by the Dispatcharr user only, and new folders are created with an explicit permission mode.
- **The undated tracker and the group source record are written atomically.** A crash mid-write can no longer leave a half-written file behind.

## 1.26.3301557 (2026-11-26)

### Changed

- **Event Channel Managarr keeps its private files in Dispatcharr's per-plugin data folder,** `/data/plugins/_data/event-channel-managarr/`. The settings cache, the last scan results, the undated first-seen record, the group source record, the run ledger and the anonymous usage counter's folder move there. The scheduler's last-run record and the scan lock sit beside that folder in `/data/plugins/_data/`. The README section "Where Event Channel Managarr keeps its files" and the user guide list every file.
- On the first start after the upgrade the plugin copies the old files into the new folder. It never deletes or edits an old file, and a file already in the new folder is kept. The copy is recorded in `migrated.json` in the new folder.
- While a worker still runs the previous version, it can keep writing the old last-run record and scan lock. The plugin reads and takes both, so a scheduled run or a scan that the old worker started is not repeated.
- The settings cache is written atomically.
- The CSV exports in `/data/exports` stay where they are.

## 1.26.3262214 (2026-11-22)

### Fixed

- **NFL games are no longer hidden on game day.** A channel name with a kickoff time and no day, such as "NFL | 08 - 1pm Ravens at Panthers", was dated from the day the plugin first saw it. A slate posted on a Tuesday was judged finished by Saturday, so `[UndatedEnded]` and `[UndatedAge]` hid every game on the Sunday it was played. Both rules now use the channel group's Default Event Day when the name states no day. When that day's kickoff had already passed as the name appeared, as with next Sunday's slate posted on Sunday afternoon, the game counts for the following week. `[UndatedAge]` also counts from a day written in the name, such as MNF.
- **PDC darts channels show their real time in the guide.** Names such as "PDC 04 | 2026 Grand Slam of Darts | Day 9 Evening Session Board 2 | Sun 22nd Nov 7:00PM" carry a UK time with no "UK" beside it, so the guide drew them five hours late. They now move to a new dummy source, ECM UK Darts Dummy, which reads London time, and their guide title is the event and session. A slot whose name changes to "No Event Scheduled" goes back to the shared source.

### Changed

- **Report file names use Dispatcharr's time zone** instead of UTC.

## 1.26.3251903 (2026-11-21)

### Added

- **A settings form built for Dispatcharr 0.34.** On 0.34 and later the settings are grouped into seven sections that open and close; Duplicates, Scheduling & Export, Advanced and Anonymous Usage Counts start closed. Channel Profiles, Channel Groups, Stream Name Groups and Scheduled Run Times are picked from lists instead of typed, and Default Event Day by Group, Per-Group EPG Sources and Hide Rules Priority are tables. Hide Rules Priority has one row per rule: pick the Rule, and optionally a Number and, for `[PastDate]` only, Grace hours; Default uses the rule's own default. The first time you open the form it shows what you had typed before. The long help texts are split into short titled paragraphs. On Dispatcharr 0.33 and earlier the form is unchanged.
- **A new setting, Regex: Placeholder Guide Titles.** With Replace Guides That Have No Programmes on, a guide whose every title in the next 24 hours matches this pattern, such as `No Event Today`, is treated as blank and replaced. An invalid pattern is named in the Dry Run and Run Now notification.
- **The run result names the guides that visible channels kept.** The result, the CSV header and Validate Configuration list the EPG sources that visible channels still use instead of the plugin's dummy guide, including channels kept visible by Regex Force Visible. A hint also appears when another Channel Name Format would read your channel names far better, and Validate warns about a Per-Group EPG Sources line that holds more than one `=`.

### Changed

- **On Dispatcharr 0.34, a result with a warning is reported as partial.** A Dry Run, Run Now or automatic rescan after an M3U refresh that ends with a notice, and a Validate Configuration that finds a problem, show an orange notification and a yellow partial badge in the run history instead of a plain success.
- **The automatic rescan after an M3U refresh names its CSV by full path** in its result, so the run history on 0.34 shows where the file is when scheduled CSV export is on.
- **Override Empty Existing EPG is now labelled Replace Guides That Have No Programmes**, which is what it does. The setting id is unchanged, so your value is kept.
- **The help text says what the order of the hide rules does.** A channel that matches any rule is hidden whatever the order; the order decides only which rule is named as the reason in the CSV and the run summary. The earlier text said to put the rules you trust most first, which changed nothing about which channels were hidden.
- **Installing from the Plugin Hub now needs Dispatcharr 0.34.0 or later**, because the plugin declares the 0.34 manifest format. On 0.33 and earlier, install the zip from the GitHub release page instead; there the plugin keeps the earlier settings form.

### Fixed

- **A plugin refresh no longer leaves an extra scheduler running.** Each refresh on the Plugins page used to start a new scheduler thread while the old one kept running the old code, so after two refreshes one worker held three. The old thread is now stopped. A thread left over from an earlier version is named by Check Scheduler and goes away when the container restarts.
- **The timezone dropdown includes the default, US/Eastern.**

## 1.26.3111512 (2026-11-07)

### Fixed

- **The timezone list loads every zone when Dispatcharr runs under an ASCII locale.** The plugin read `/usr/share/zoneinfo/zone1970.tab` with the system default encoding. Newer tzdata releases put curly quotes in that file's comments, so under an ASCII locale the read failed, the log showed `Could not load timezones from zone1970.tab`, and the timezone dropdown offered only seven zones. The file is now read as UTF-8 and all 312 zones load. Thanks to nagelm (#35).

## 1.26.2981641 (2026-10-25)

### Fixed

- **Channel names with a UK time show the right time in the guide.** A name such as `Boxing 1 | SMITH vs PUELLO UK 5:00pm` did not match the title pattern of `ECM Managed Dummy`, so the guide showed the channel name in four-hour blocks with no start time, and that source reads every time as the Channel Name Event Timezone in any case. Names that state `UK 5:00pm` or `6:30pm uk` now move to a new source, `ECM UK Dummy`, which reads the time in London time: that name now shows `SMITH vs PUELLO` from 12:00 PM Central on a day when the UK is on GMT and Chicago on CDT, with the usual upcoming and ended titles around it. The word UK must be next to the time, so a team name such as `#12 UK` is not read as a time zone. A channel whose name no longer states a UK time returns to `ECM Managed Dummy` on the next applied run, because providers reuse slots such as `Boxing 1` for events in other time zones. The new source is created on the first applied run with Manage Dummy EPG on.

## 1.26.2981408 (2026-10-25)

### Added

- **A new hide rule, `[PreEvent:minutes]`** (issue #33). It hides a channel whose name carries a date and a clock time until that many minutes before the event starts, 15 when no number is given, so a channel for a 1:00 PM game appears at 12:45 PM with `[PreEvent:15]`. The start is read the same way `[PastDate]` reads it, in the Channel Name Event Timezone. A name with no date or no clock time is never hidden by this rule. It is not in the default list: add it to Hide Rules Priority yourself. It controls visibility only; the guide entry before the event still comes from Dispatcharr. The channel appears on the first scan after the cutoff, so schedule scans often enough for the margin you choose. One value applies to every group.

### Fixed

- **The Past Date reason in the CSV names the end time.** For a channel name with a clock time, the reason printed the start time after "Event ended", so a 2:00 PM ET game read "Event ended 10/24 02:00 PM EDT" when it ended at 5:00 PM. It now prints the start plus Event Duration as the end and names the start separately, for example `Event ended 10/24 05:00 PM EDT (started 10/24 02:00 PM EDT, +3h dur, 0d/4h grace)`. When a channel is hidden is unchanged.

## 1.26.2832019 (2026-10-10)

### Fixed

- **The run ledger counts only real visibility changes.** A duplicate channel that was already hidden was counted as hidden again on every applied scan, so the Visibility Changes total grew without anything changing. Now only channels whose visibility actually changes are counted. What users see: the "to hide" count in scan results, notifications and the CSV header no longer includes already-hidden duplicates; a run that changes nothing skips the apply step and writes no ledger line; and Auto-Remove EPG no longer clears the guide of a duplicate that was already hidden (it acts at the moment the plugin hides a channel, as its help text says). A duplicate whose visibility could not be read is still hidden, as before.

### Added

- **Anonymous usage counts.** A new setting, Share anonymous usage counts, in its own section at the end of the settings and on by default, sends this plugin's Visibility Changes total and a random install id to the plugin author's counter at plugin-stats.dpas.workers.dev, so the README badges count every install, not only the author's. It sends when an action or a scheduled scan finishes, at most once an hour after a successful send, or ten minutes after the last successful send when a run has just changed channel visibility. An M3U refresh sends nothing unless Auto-rescan after M3U refresh is on. No names, channels, URLs or settings are sent. Untick it to stop; this install's figures are deleted from the server the next time an action runs. Installs upgraded to this version start sending on their next action unless the setting is unticked. Details: README, Anonymous usage counts.

### Changed

- The README and developer notes now name this one HTTPS request and the /data/plugin_stats/event-channel-managarr/ folder; they previously said the plugin made no outbound request. The README badges read the plugin-stats counter.

## 1.26.2831317 (2026-10-10)

### Added

- A new setting, **Default Event Day by Group**, for groups whose channel names
  carry a kickoff time but no date and no day word, such as
  `NFL  | 10 - 1pm Giants at Commanders`. Write one line per group, for example
  `US: NFL = Sunday`. **[WrongDayOfWeek]** then treats those events as on that day
  and hides the channels on other days, so the guide no longer shows Sunday's games
  as on Saturday. A day word in the name, including MNF, TNF and SNF, still wins.
- **[WrongDayOfWeek]** takes a number: the days either side of the named day that
  still count. `[WrongDayOfWeek:0]` shows a channel on its day only. Plain
  `[WrongDayOfWeek]` behaves as before and allows one day either side.
- **Validate Configuration** reports a default-day line it could not read and a
  group that is not in **Channel Groups**.

## 1.26.2821924 (2026-10-09)

### Added

- A new setting, **Stream Name Groups**, for providers that keep the channel names
  fixed and put each week's events in the stream names. The groups you list there
  read the stream name for every hide rule, while every other group keeps following
  **Name Source**. Before this, **Name Source** applied to the whole scan, so one
  group with stale channel names and another whose channel names are newer than
  their streams could not both be read correctly.
- A group listed in **Stream Name Groups** and given its own source in **Per-Group
  EPG Sources** now gets that source created already set to read the stream name,
  so its guide shows this week's game rather than the one in the channel name. This
  uses the **Name Source** field that Dispatcharr 0.32.0 added to dummy EPG sources.
  A source that already exists is not changed; set its **Name Source** in
  Dispatcharr's EPG source editor.
- **Validate Configuration** reports a listed group that is not in **Channel
  Groups**, and a mapped source shared by a listed and an unlisted group, which
  stays on channel names.

## 1.26.2821849 (2026-10-09)

### Added

- **Channel Name Format** has a new option, `AT`, for channels named like
  `NHL 01: Kraken @ Red Wings @ 9 Oct 07:00 PM ET` or
  `NCAA Baseball 01: Oklahoma vs North Carolina @ Jun 22 07:00 PM ET`. With the
  `US` format these names showed the whole channel name in repeating blocks in the
  guide. With `AT` the guide shows an Upcoming entry, the game at its start time
  for the Event Duration, and an Ended entry. The date after the `@` may be day
  first or month first. A channel such as `NHL 09: NO EVENT`, with no date after
  an `@`, keeps the plain fallback entry. Set **Channel Name Event Timezone** to
  the zone written in the names, which is `US/Eastern` for names ending in `ET`.
  Switching the format and running a scan rewrites the patterns on the managed
  dummy EPG source, unless you have edited them yourself.

## 1.26.2821323 (2026-10-09)

### Fixed

- Setting **Channel Profile Name** to `All` now says why it cannot work. `All` in
  Dispatcharr's channel list is a built-in view of every channel, not a Channel
  Profile, so this plugin has no profile to hide channels in. **Validate
  Configuration**, **Run Now**, **Dry Run** and **Remove EPG from Hidden** used to
  report only that the profile was not found; they now also ask you to create a
  Channel Profile and enter its name (issue 32).
- **Remove EPG from Hidden** now matches profile names regardless of letter case,
  as the scan always has. A profile entered as `sports` for a profile named
  `Sports` used to work for the scan and fail here.
- **Keep Lowest Channel Number** and **Keep Highest Channel Number** now compare
  the channel number Dispatcharr shows, which is the number from a channel
  override when one is set. The CSV export shows the same number. Before this
  version both used the channel's own number, so with a number override the
  plugin could keep a different channel from the one the channel list suggests.

### Changed

- Checked against Dispatcharr 0.32.0. `docs/USER-GUIDE.md` now notes that, from
  Dispatcharr 0.32.0, a dateless event still running after midnight in the guide
  source's timezone shows as upcoming in the guide grid. That comes from
  Dispatcharr's guide generation and does not change which channels this plugin
  shows or hides.

## 1.26.2631853 (2026-09-20)

### Fixed

- **Regex: Channel Names to Ignore**, **Regex: Mark Channel as Inactive** and
  **Regex: Force Visible Channels** are now always matched against the Dispatcharr
  channel name, whatever **Name Source** is set to. Before this version they were
  matched against whichever text **Name Source** selected, so setting **Name
  Source** to `Stream Name` made a pattern written against the channel list quietly
  stop matching the channels it was written for, and nothing in the run report said
  so. Those three fields pick out a particular channel to skip, hide or keep
  visible rather than read an event out of a name, and the stream bound to a
  channel can be replaced on any M3U refresh, so they no longer follow **Name
  Source**. Every other hide rule still reads the **Name Source** text, which is
  what that setting is for.

  Reported by ferteque in pull request 31, which is the source of this fix.

- The **Regex Field Matches** count for **Regex: Mark Channel as Inactive** now
  re-tests the same text the rule tests. It was reading the **Name Source** text
  recorded in the report rows, so under `Stream Name` it could report that the
  pattern matched no channels while the rule was matching them.

### Changed

- The help text on **Name Source** and on all three regex fields now says which
  fields follow **Name Source** and which always read the channel name. The log
  line warning that a regex field matched nothing says the same. `docs/USER-GUIDE.md`
  has been updated to match.

## 1.26.2621024 (2026-09-19)

### Fixed

- The guide label shown after an event ends no longer carries a wrong date. The
  plugin wrote the label as `Ended at {month}/{day} {endtime}`, but Dispatcharr
  fills the month and day with the date the event STARTED and has no placeholder
  for the date it ended. An event starting at 7pm and running five hours was
  labelled `Ended at 9/19 12 AM` when it ended at midnight on 9/20. The label is
  now `Ended at <end-time> <zone>: <title>`, with no date. The `Upcoming at` label
  keeps its date, which is correct because it is shown before the event starts.
  The managed dummy EPG source is rewritten on the next applied run.

- **Regex: Mark Channel as Inactive** now compiles the pattern exactly as typed,
  the same way the Ignore and Force Visible fields and Validate Configuration
  already did. It used to pass the pattern through an escape-decoding step first,
  which turned the word boundary `\b` into a backspace character, so a pattern
  such as `\bCANCELLED\b` never matched any channel, and a pattern containing a
  non-ASCII letter could not match that letter. A pattern written with doubled
  backslashes to work around this, such as `\\d`, now means a literal backslash
  and needs to be written with single backslashes, as in the other two fields.

## 1.26.2561545 (2026-09-13)

### Fixed

- The idiom `24/7` in a channel name is no longer read as a date. The bare
  month-and-day pattern reads any two number pair as a date, and in both Auto and
  European format `24/7` is a valid day and month, so a channel named
  `24/7 Racing Stream` was read as carrying a date of 24 July, months in the past,
  and the past-date rule hid it. Measured across 1445 channel names on one
  installation, 157 of them were affected. The idiom is only rejected when no clock
  time follows it, because a European installation legitimately writes 24 July as
  `24/7` and such a name carries a time, so `Racing 24/7 8pm` keeps its date
  reading. A rejected pair no longer suppresses a real date later in the same name.

- A day-first textual date keeps its clock time, contributed by mwongj in pull
  request 30. `12 Sep 7:00pm` previously read as midnight, so the past-date rule
  judged the event at day granularity: it kept a finished evening event visible
  until the next day and could hide a live one after local midnight. The month-first
  pattern already kept its time. Measured across the same 1445 names, four of them
  change, all boxing events that were losing their start time. Tests covering it
  were added after the merge.

### Known limitation

- An ordinal out of a total, as in the doubleheader name
  `Cubs at Reds Game 1/2 7:05 PM ET`, is still read as a date, 2 January in that
  example. It is not safely separable from a real date: names such as `Game 10/27`
  and `Race 10/27 8:00 PM` use the same shape after the same word and there the pair
  IS the date, and 1 and 2 are each a valid month and a valid day. The levers for an
  affected channel are the Regex: Force Visible field or a narrower Channel Name
  Format.

## 1.26.2561458 (2026-09-13)

### Changed

- `[UndatedEnded]` now anchors an event on the day its name states, when the name
  states one. A full day of the week, or the markers `MNF`, `TNF` and `SNF`, is
  resolved to the first such day on or after the date the channel was first seen.
  A provider that publishes a weekend slate several days early previously had every
  one of those events judged against the day the channels appeared, so a channel
  named for Monday Night Football was treated as an event on the Thursday it was
  published, judged finished five hours later, and hidden all weekend before the
  game was played. A name stating no day keeps the first-seen date, so nothing
  changes for the names this rule already handled.

- No short form of a day is read. `Sat` and `Sun` appear inside ordinary names such
  as the broadcaster SAT.1 and the team Arizona State Sun Devils, and a day taken
  from an ordinary word would move the event window rather than widen it, so the
  whole set is excluded rather than some of it. A full day name is read wherever it
  appears, including inside a programme title, which can only keep such a channel
  visible longer and never hide it sooner.

- The rule reports which anchor it used. When the day came from the name, the reason
  in the CSV export says so and gives the date.

### Behaviour worth knowing about before you upgrade

- **A channel this rule never used to hide can now be hidden after its event.** The
  rule declines to act when the inferred window closed at or before the moment the
  channel was first recorded, which protects a channel named for an event that has
  not started yet. Anchored on the first-seen date, that condition could hold for
  ever for a late-appearing channel, so the rule never fired for it at all and
  `[UndatedAge:days]` was left to decide. Anchored on the day the name states, the
  window describes the real event, so the channel is hidden once that event has
  ended. Measured across the parameter space: 54 combinations move from never hidden
  to hidden after the event, and none is hidden earlier than before.

- The anchor only ever moves the event window later, never earlier, and by at most
  six days. It is resolved forward from the first-seen date rather than onto the
  current week, so a channel a provider never removes cannot be re-dated into the
  future week after week.

### Tests

- The plugin can now be imported outside the container, through stand-ins for the
  Django and Dispatcharr modules it imports at module scope, so its hide rules can
  be run rather than only read. Eight tests execute `[UndatedEnded]` and assert on
  what it decides. This was added because eight separate mutations that reverted the
  new anchor passed the whole suite while no test executed the rule, including one
  that only moved a statement below the call that consumes it.

- 749 tests pass and `ruff check .` exits 0.

| Version | Released | Notes |
| :--- | :--- | :--- |
| `v1.26.2561545` | 2026-09-13 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/v1.26.2561545) |
| `v1.26.2561458` | 2026-09-13 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/v1.26.2561458) |
| `v1.26.2490035` | 2026-09-06 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/v1.26.2490035) |
| `v1.26.2451734` | 2026-09-02 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/v1.26.2451734) |
| `v1.26.2450117` | 2026-09-02 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/v1.26.2450117) |
| `v1.26.2420322` | 2026-08-30 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/v1.26.2420322) |
| `v1.26.2351639` | 2026-08-23 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/v1.26.2351639) |
| `v1.26.2341504` | 2026-08-22 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/v1.26.2341504) |
| `v1.26.2341433` | 2026-08-22 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/v1.26.2341433) |
| `v1.26.2261346` | 2026-08-14 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/v1.26.2261346) |
| `v1.26.2251616` | 2026-08-13 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/v1.26.2251616) |
| `v1.26.2242049` | 2026-08-12 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/v1.26.2242049) |
| `v1.26.2241846` | 2026-08-12 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/v1.26.2241846) |
| `v1.26.1711720` | 2026-06-20 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/v1.26.1711720) |
| `v1.26.1711623` | 2026-06-20 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/v1.26.1711623) |
| `v1.26.1641827` | 2026-06-13 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/v1.26.1641827) |
| `v1.26.1600157` | 2026-06-09 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/v1.26.1600157) |
| `v1.26.1600037` | 2026-06-09 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/v1.26.1600037) |
| `v1.26.1401103` | 2026-05-20 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/v1.26.1401103) |
| `v1.26.1362004` | 2026-05-16 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/v1.26.1362004) |
| `v1.26.1291442` | 2026-05-09 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/v1.26.1291442) |
| `1.26.1172336` | 2026-04-27 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/1.26.1172336) |
| `1.26.1152350` | 2026-04-26 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/1.26.1152350) |
| `1.26.1081615` | 2026-04-18 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/1.26.1081615) |
| `0.7.0` | 2026-04-05 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/0.7.0) |
| `0.6.0a` | 2026-03-09 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/0.6.0a) |
| `0.5.0` | 2026-01-18 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/0.5.0) |
| `0.4.9` | 2025-12-23 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/0.4.9) |
| `0.4.8` | 2025-12-03 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/0.4.8) |
| `0.4.7` | 2025-11-22 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/0.4.7) |
| `0.4.6` | 2025-11-22 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/0.4.6) |
| `0.4.5` | 2025-11-14 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/0.4.5) |
| `0.4.1` | 2025-11-10 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/0.4.1) |
| `0.4` | 2025-11-09 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/0.4) |
| `0.3.3b` | 2025-11-08 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/0.3.3b) |
| `0.3` | 2025-11-04 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/0.3) |
| `0.3.0g` | 2025-11-03 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/0.3.0g) |
| `0.3.0f` | 2025-11-01 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/0.3.0f) |
| `0.21` | 2025-10-24 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/0.21) |
| `0.3.0c` | 2025-10-29 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/0.3.0c) |
| `0.3.0b` | 2025-10-29 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/0.3.0b) |
| `0.3.0a` | 2025-10-28 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/0.3.0a) |
| `0.1` | 2025-10-15 | [Release notes](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases/tag/0.1) |

---

The **[releases page](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases)** carries the downloadable
archive for each version. The **[user guide](USER-GUIDE.md)** documents current
behaviour rather than history.
