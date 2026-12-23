# Event Channel Managarr
A Dispatcharr plugin that automatically manages channel visibility based on EPG data and channel names. It hides channels that currently have no event information and shows channels that do. An optional managed dummy EPG so the guide still shows something useful (event title during the window; "Upcoming at <time>: <title>" before; "Ended at <time>: <title>" after) for channels that never have real EPG assigned.

> [!TIP]
> **New to Dispatcharr plugins?** Start with the **[Dispatcharr Plugin Workflow guide](https://piratesirc.github.io/Dispatcharr-Plugin-Workflow/)**.
> It explains what each plugin and tool does, where they overlap, and what order to use them in.

[![Dispatcharr plugin](https://img.shields.io/badge/Dispatcharr-plugin-8A2BE2)](https://github.com/Dispatcharr/Dispatcharr)
[![Ask DeepWiki](https://deepwiki.com/badge.svg)](https://deepwiki.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin)
[![Workflow Guide](https://img.shields.io/badge/%F0%9F%93%96-Workflow_Guide-1F6FEB?style=flat)](https://piratesirc.github.io/Dispatcharr-Plugin-Workflow/workflow/05-event-channel-managarr/)
[![Discord](https://img.shields.io/badge/Discord-Discussion-5865F2?logo=discord&logoColor=white)](https://discord.gg/Sp45V5BcxU)
[![Sponsor](https://img.shields.io/badge/Sponsor-%E2%9D%A4-db61a2?logo=githubsponsors&logoColor=white)](https://github.com/sponsors/PiratesIRC)

[![GitHub Release](https://img.shields.io/github/v/release/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin?include_prereleases&logo=github)](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases)
[![Downloads](https://img.shields.io/github/downloads/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/total?color=success&label=Downloads&logo=github)](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/releases)
[![Hub Downloads](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fdispatcharr.github.io%2FPlugins%2Fmetadata%2Fevent-channel-managarr%2Fmanifest.json&query=%24.manifest.download_count&label=Hub%20downloads)](https://github.com/Dispatcharr/Plugins/tree/main/plugins/event-channel-managarr)

![Top Language](https://img.shields.io/github/languages/top/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin)
![Repo Size](https://img.shields.io/github/repo-size/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin)
![Last Commit](https://img.shields.io/github/last-commit/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin)
![License](https://img.shields.io/github/license/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin)

## Features

**Decides visibility from the channel name.** A fully customisable rule list
decides what to hide: a channel that matches any rule in it is hidden, and the
first rule that matches is named as the reason. Rules cover a past date, a date
too far ahead, a name that never carries a date at all, a name too short to describe an event, the wrong day of the week, a
blank or placeholder name, and a pattern you supply yourself. A name carrying a
clock time but no date is hidden once that event's inferred end, plus a grace
period you set, has passed.

**Reads either the channel name or the stream name.** Providers that leave the
channel name fixed and put the game in the stream name are handled by switching one
setting, or by listing just those channel groups in **Stream Name Groups** so other
groups keep reading channel names. On Dispatcharr 0.32.0 or later such a group can
also get its own guide source that reads the stream name.

**Fills the guide for channels that have no EPG.** An optional plugin-managed dummy
EPG source renders the event title during its window, `Upcoming at <time>: <title>`
before it and `Ended at <time>: <title>` after, in the viewer's local time. Channels
whose names claim a different timezone get their own source rather than being pulled
back and forth. Three channel-name layouts are understood: the US form
(`PPV EVENT 12: Title (MM.DD HH:MM AM/PM TZ)`, and bare numbered slots such as
`07 - 8/14 7pm Broncos at Falcons`), the Swedish pipe-delimited form, and the `AT`
form with the date after an `@` (`NHL 01: Kraken @ Red Wings @ 9 Oct 07:00 PM ET`).

**Gives a channel group its own guide source.** Groups whose events are labelled in
different timezones, or that need different durations or title patterns, can each be
mapped to their own dummy EPG source. The plugin creates the source and seeds it from
your settings, then leaves it alone so you can edit it in Dispatcharr. A group you do
not map keeps the shared source.

**Hides duplicates of the same event**, keeping the lowest number, the highest
number or the longest name, whichever you choose.

**Scopes precisely.** Monitor several channel profiles at once, narrow to named
channel groups, skip channels by regular expression, and force chosen channels to
stay visible whatever the rules say.

**Runs on a schedule**, at times you set in Dispatcharr's own timezone, and
optionally straight after each M3U refresh. A cross-process lock means at most one
scan runs at a time across every worker, and a lock left behind by a dead process is
broken automatically after fifteen minutes.

**Reports what it did, and what it ignored.** Every run writes a CSV giving the
action, the reason and the rule for each channel. Channel groups that matched
nothing, and regular expressions that matched nothing, are named in the result and
in the CSV header, so a setting that is quietly doing nothing is visible rather than
silent.

**Previews safely.** Dry Run reports what would change and writes the CSV without
touching a single channel or creating any EPG binding.

**Makes no outbound network requests.** The plugin works only with Dispatcharr's database and Dispatcharr's own web interface.

## Requirements

* An active Dispatcharr installation, v0.20.0 or newer (declared as
  `min_dispatcharr_version` in `plugin.json`).

## Installation

1. Log in to Dispatcharr's web interface.
2. Go to **Plugins**.
3. Click **Import Plugin** and upload the plugin zip file.
4. Enable the plugin after installation.

Then read the **[user guide](docs/USER-GUIDE.md)**: the settings that decide scope
are the ones worth getting right before the first applied run.

## Documentation

| Page | What is in it |
| :--- | :--- |
| **[User guide](docs/USER-GUIDE.md)** | Every setting and action, how the hide rules decide, the managed dummy EPG, client setup for Jellyfin, Plex and Emby, file locations, the CSV format, and troubleshooting by symptom |
| **[Changelog](docs/CHANGELOG.md)** | Every released version with a link to its release notes |
| **[Development notes](docs/DEVELOPMENT.md)** | The runtime model, code map, deploying, testing, adding a setting or action, the release procedure, and how to contribute |
| **[Documentation index](docs/README.md)** | The above, described by who is reading |

## No usage reporting

This plugin does not send usage counts or any other telemetry. Earlier versions reported a work total and a random install id by default; that code and its setting were removed.

## Where Event Channel Managarr keeps its files

The plugin keeps its private files in its data folder, `/data/plugins/_data/event-channel-managarr/`. Dispatcharr creates that folder and names it for the plugin's key, `event-channel-managarr`. On the first start after an upgrade the plugin copies the files it used to keep under `/data` into that folder. The copy never deletes, renames or edits an old file, and a file already in the data folder is left as it is. The copy is recorded in `migrated.json` in the data folder.

Inside the data folder:

- `settings.json`: a copy of the saved settings. Dispatcharr's database row is the source of truth; this file is a cache of it.
- `results.json`: the output of the last scan.
- `undated_first_seen.json`: the first-seen record that `[UndatedAge:N]` and `[UndatedEnded]` read.
- `group_sources.json`: the record of the dummy EPG sources the plugin created for each group mapping. The plugin uses it to move a channel back off a source later. Keep it: if it is lost, channels stay where they are and nothing is moved back.
- `ledger.jsonl`: the run ledger, one line per applied run that changed a channel. It is append only and rotates once to `ledger.jsonl.1` at 5 MB. `ledger.offsets.json` and `ledger.lock` are bookkeeping for the copy of the ledger.
- `migrated.json`: when the copy ran, which files it copied and which it could not.

Beside the data folder, in `/data/plugins/_data/`:

- `event-channel-managarr.last_run.json`: the last run of each scheduled time. Every worker reads it, so it sits beside the folder rather than inside it.
- `event-channel-managarr.scan.lock`: the lock that keeps two scans from running at once.

Outside both:

- `/data/exports/`: the CSV exports. Seven plugins share this folder, and the plugin deletes only its own exports from it.

Dispatcharr's **Delete data** option on uninstall removes the data folder. It does not remove the two files beside it.

During the release that moves the files, a worker still running the previous release keeps writing the old files under `/data`. The new release reads both copies of the last-run record and takes both locks, so a scheduled run or a scan that the old worker has started or claimed is not repeated. The old files are safe to delete only when `migrated.json` has an empty `failed` list and none of the old files has changed since the time recorded in it. An old file that still changes means a worker on the previous release is still running.

The old `/data` files were `event_channel_managarr_settings.json`, `event_channel_managarr_results.json`, `event_channel_managarr_undated_first_seen.json`, `event_channel_managarr_group_sources.json`, `event_channel_managarr_ledger.jsonl` (and `.1`), `event_channel_managarr_last_run.json` and `event_channel_managarr_scan.lock`. Nothing reads `event_channel_managarr_version_check.json` any more, since the update check was removed, so it is not moved.

## Disclaimer

**Event Channel Managarr provides no television content of any kind.** It supplies no channels, no
playlists, no streams, no electronic programme guide data and no provider accounts, and it contains
no list of where to obtain any of those. It bundles no reference data at all: everything it works on
already exists in **your** Dispatcharr installation.

What it reads is channel *names* and the programme data already stored against your channels. It
parses event titles, dates and times out of those names to decide which channels currently
have an event. **It never opens, reads, decodes, records, restreams or redistributes a stream**, and
it never reads a stream URL. **It makes no outbound network requests.** The update checker that
once called the GitHub releases API was removed in `1.26.2251616`, along with the code behind it.

What it writes is confined to your own Dispatcharr database and its data directory: channel
visibility in the profiles you select, bindings to a dummy EPG source it manages, and CSV exports (see [Where Event Channel Managarr keeps its files](#where-event-channel-managarr-keeps-its-files)).
The main scan has a **Dry Run** that writes nothing and exports what it *would* do to CSV. Run that
first. The other actions that change data (**Run Now**, **Remove EPG from Hidden Channels**, **Clear
CSV Exports**, **Cleanup Orphaned Tasks**) each ask for confirmation before they act.

**You are responsible for what you connect Dispatcharr to.** Whether a particular provider,
subscription, playlist or stream is lawful for you to use depends on your agreement with that
provider and on the law where you live. Use only sources you are authorised to use. Nothing in this
project is intended to enable, encourage or assist access to content you have no right to access.

All product names, channel names, network names, trademarks and registered trademarks mentioned in
this project, or appearing in its examples, are the property of their respective owners. This project
is an independent, community-built plugin. It is not affiliated with, endorsed by, or sponsored by
any television network, broadcaster, streaming service or IPTV provider, and it is not affiliated
with the Dispatcharr project beyond being a plugin written for it.

## Sponsor

This plugin is free and always will be. If it saves you time and you would like
to support the work, you can sponsor it at
[github.com/sponsors/PiratesIRC](https://github.com/sponsors/PiratesIRC).

Sponsoring buys no priority, no private support and no influence over what gets
built. Bug reports and pull requests are just as welcome from everyone.

## License

Released under the MIT License. See **[LICENSE](LICENSE)**.
