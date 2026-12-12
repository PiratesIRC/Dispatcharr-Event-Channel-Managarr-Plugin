# Event Channel Managarr user guide

Everything needed to run the plugin. The guide starts with the step-by-step
workflow, troubleshooting arranged by symptom, and how to update. After those come
the reference sections: what each setting does, how the hide rules decide, what the
managed dummy EPG can and cannot show, how to point Jellyfin, Plex or Emby at the
right URLs, and where every file is written.

The **[project front page](../README.md)** describes what the plugin is and what it
does. The **[changelog](CHANGELOG.md)** lists what changed in each version.

---

## Usage Guide

### Step-by-Step Workflow
1.  **Configure Profile(s)**
    * Enter the **Channel Profile Name(s)** you want the plugin to manage (e.g., `PPV Events, Sports Events`). This is required.
    * Optionally, specify **Channel Groups** to narrow the scope.
2.  **Set Rules & Schedule**
    * Configure your **Hide Rules Priority**. The default is a great starting point.
    * Optionally, add regular expressions for ignoring or forcing channels to be visible.
    * Choose your **Duplicate Handling Strategy**.
    * Enter **Scheduled Run Times** in HHMM format (e.g., `0600,1800`) or leave blank.
    * Click **💾 Save Schedule**. This saves all settings and activates the schedule if times are provided.
3.  **(Optional) Enable Managed Dummy EPG**
    * In the **🔌 EPG Management** section, toggle **Manage Dummy EPG** on.
    * Pick the **Channel Name Format** (`US`, `SE` or `AT`) that matches how your provider names event channels. See [Channel Name Formats](#channel-name-formats) below.
    * Set **Event Duration (hours)** and **Channel Name Event Timezone** to match your event-channel conventions.
    * Check whether your event channels already have a guide. In Dispatcharr's channel list, look at the EPG column. The plugin attaches its guide only to channels with no EPG, so a channel linked to your provider's guide keeps that guide, even when it only says something like `No Event Today`. Clear the EPG on those channels, or see **🧩 Regex: Placeholder Guide Titles** in the settings reference.
    * On the next scan, visible channels with no EPG get bound to the plugin-managed dummy source. The guide will then show `Upcoming at <start-time>: <title>` before the window, the event title during it, and `Ended at <end-time>: <title>` after.
4.  **Preview Changes (Dry Run)**
    * Click **👁️ Dry Run**.
    * This will not change anything but will generate a CSV file in `/data/exports/`.
    * Review the CSV, especially the `reason`, `hide_rule`, `managed_epg_assigned`, and `managed_epg_detached` columns, to see what would happen and why.
5.  **Apply Changes**
    * When you are satisfied with the preview, click **▶️ Run Now** (confirm the dialog).
    * The plugin will immediately apply the visibility changes, attach/detach managed EPG (if enabled), and generate a final report CSV.
6.  **Maintenance (Optional)**
    * **🧹 Remove EPG from Hidden Channels**: delete EPG data from disabled channels (confirmation required; destructive).
    * **🗑️ Clear CSV Exports**: remove accumulated export files (confirmation required).
    * **🧼 Cleanup Orphaned Tasks**: remove leftover Celery Beat tasks from older plugin versions (confirmation required).

## Troubleshooting

### General Issues
* **"Channel Profile not found"**: Ensure the name(s) entered in the settings exactly match the names in Dispatcharr. Check for typos or extra spaces if using multiple comma-separated names.
* **"No channels found…"**: Verify that the specified profile(s) have channels assigned and that the group names (if used) are spelled correctly. Run **🔎 Validate**. As of v1.26.1711720 it distinguishes a misspelled group ("not found in Dispatcharr") from a real group that simply has no channels in the selected profile(s) ("will match 0 this scan"), and matches profile names case-insensitively (consistent with Run Now). Group names in the **Channel Groups** box are also matched case-insensitively.
* **Scheduler Not Running**: After changing the schedule, you must click **💾 Save Schedule** to save and activate it. Ensure the times are in `HHMM` format (e.g., `0700` for 7 AM).
* **One of my scheduled times never runs**: Valid entries are `0000` to `2359`. **Midnight is `0000`, not `2400`**. `2400` is four digits but is not a real time, and it used to be discarded without a word, so that run simply never happened. Both **🔎 Validate** and **💾 Save Schedule** now name any entry they are going to ignore, and Validate judges the times with the same parser the scheduler arms itself from, so the two can no longer disagree.
* **Fewer channels were processed than I expected / a group I listed did nothing**: Check the result message and the CSV header for **"Channel Groups that matched no channels"**. The usual cause is separating group names in **Channel Groups** with `|` instead of commas: that field is comma-separated, `|` belongs only in the three regex fields, and using it glues several real group names into one name that exists nowhere. Group names are matched case-insensitively, but the spelling must match.
* **A regex field I filled in seems to do nothing**: The CSV header's **Regex Field Matches** block counts what each one matched, and a field that matched zero channels is called out in the result message. The three regex fields are matched against the channel or stream name only, never against guide programme titles, so text copied out of the TV Guide will never match. Filler text such as a "guide information is currently unavailable" line is a programme description generated by Dispatcharr, not a channel name. Characters such as `[ ] ( ) | . +` have a special meaning in a regular expression, so a name pasted in as it is may not match itself: `ESPN [HD]` does not match the name `ESPN [HD]`, while `ESPN \[HD\]` or plain `ESPN` does.
* **I set Force Visible to one channel and the others stay visible**: **✅ Regex: Force Visible Channels** keeps the channels it matches visible and does nothing to any other channel. Every channel it does not match still goes through **Hide Rules Priority**, so it cannot be used as a list of the only channels to show. To hide the rest, use **💤 Regex: Mark Channel as Inactive** with the `[InactiveRegex]` rule, or the other hide rules.
* **A channel with a blank name stays visible**: `[BlankName]` hides a name that is empty or only spaces, but only when it is in **Hide Rules Priority**. With **Name Source** set to `Stream_Name` it checks the first stream's name instead, so a blank channel whose stream has a name is not seen as blank.
* **A log line says "No match found"**: this plugin does not write that message, so it comes from another plugin or from Dispatcharr itself. When a regex field matches nothing, this plugin logs `'Regex: Force Visible Channels' is set but matched no channels this scan` (or the same line naming the field that matched nothing).
* **Channels named `NO EVENT`, or with nothing after the colon, are never hidden**: check **Name Source**. With `Stream_Name` every rule reads the name of the first stream, not the channel name you see, so a placeholder that exists only in the channel name is invisible to `[NoEventPattern]` and `[EmptyPlaceholder]`. Switch to `Channel_Name` and compare the two with a **Dry Run**.
* **Cancelled events stay visible**: no rule reads the word. Put `CANCELL?ED` in **💤 Regex: Mark Channel as Inactive** and keep `[InactiveRegex]` in **Hide Rules Priority**.
* **Can a channel be hidden while its guide shows a particular programme, such as "Pause"?** Not at present. The hide rules read the channel or stream name only. `[NoEPG]`, the one rule that looks at the guide, checks only whether the channel has any programme in the next 24 hours and never reads a title. A rule of that kind could also act only when a scan runs, so it would follow the guide only as closely as your scan schedule.
* **Event channels are visible when nothing is playing right now**: Look at the channel names. If they carry a date in the next day or two, this is `[FutureDate:2]` behaving as configured. See "How far ahead should a channel appear?" below, and use `[FutureDate:0]` if you want a channel to appear only on the day of its event.
* **Every channel in my groups is hidden and the lineup is empty**: open the newest CSV and count the `hide_rule` column. When the provider is publishing only placeholders (`[EmptyPlaceholder]`, `[NoEventPattern]`) and finished events (`[PastDate]`), an empty lineup is the correct result, and channels come back as the provider names them for new events. Also check the header for **Channel Groups that matched no channels**, which means a group name matches nothing in the profile.
* **Nothing runs on a schedule**: an empty **Scheduled Run Times** box means only **Run Now**, **Dry Run** and the **Auto-rescan after M3U refresh** ever run the scan.
* **Two similar channels get different treatment and it looks arbitrary**: Check the `reason` column in the CSV. `[ShortDescription]` measures the characters after the separator against a cutoff, so `NCAAF 25: FS1 [1080p]` (11 characters after the colon) is hidden while `NCAAF 26: SEC NETWORK [1080p]` (19) is not. The reason line reports both the measured length and the cutoff. Move the cutoff by writing a number in the tag, for example `[ShortDescription:25]`, or drop the tag from **Hide Rules Priority** if the rule does not suit your channel names.
* **A year-round channel in an event group keeps getting hidden**: Channels like a league's RedZone or Network feed carry no date, so `[UndatedAge:N]` hides them once they have been around for N days. Put them in **✅ Regex: Force Visible Channels**, for example `NFL REDZONE\|NFL NETWORK`.
* **Hidden channels still show in Dispatcharr's TV Guide page**: That page's profile filter is probably set to **All Profiles**, which shows every channel by design. Select the managed profile instead.
* **A run reports "Channels to Hide: 0" and "Channels to Show: 0"**: That reads identically to a run where no channels entered scope at all, so check scope before rules. In order: does the group exist and have channels; do those channels have a membership row in the configured **profile** (a channel with no membership row is invisible both to Dispatcharr and to this plugin); and only then look at the hide rules. A group named in your settings but absent from the CSV means zero channels in scope, not zero changes.
* **Channels Aren't Hiding/Showing**: Run a **Dry Run** and check the `reason` and `hide_rule` columns for that channel. This will tell you exactly why a decision was made. You may need to adjust your **Hide Rules Priority** list.
* **"Another scan is already running"**: A cross-process lock prevents concurrent scans. Wait for the current scan to finish. Scheduled runs will skip cleanly when a manual scan is in progress.
* **Hidden channels reappear after a while / after an M3U refresh**: Dispatcharr's **Auto Channel Sync** re-enables every channel in a synced group on each M3U refresh, overriding the plugin's hide. To fix this, enable **🔄 Auto-rescan after M3U refresh** (in the **⏰ Scheduling & Export** section) so the plugin re-runs its scan automatically right after each M3U refresh and re-hides affected channels. Alternatively, turn off Auto Channel Sync for the managed groups in Dispatcharr's M3U account settings.

### Managed Dummy EPG Issues
* **The guide shows a placeholder such as `No Event Today` on an event channel, even during a live game**: that text comes from another guide, usually your provider's, not from this plugin. The plugin attaches its guide only to a channel with no EPG and never replaces a guide that has programmes in it, placeholder programmes included. The result of every run, and **🔎 Validate**, now say how many visible channels kept another guide and name it, and the CSV column `epg_source` names the guide for each channel. To fix it, either clear the EPG on those channels in Dispatcharr and press **▶️ Run Now**, or turn on **♻️ Replace Guides That Have No Programmes** and put the placeholder text in **🧩 Regex: Placeholder Guide Titles**, for example `NO EVENT`. If the provider guide comes back after an M3U refresh or an EPG auto-match, something in Dispatcharr is linking it again.
* **Guide still shows nothing for a channel after enabling Manage Dummy EPG**: Check the CSV. Two common causes: (1) the channel didn't end up **visible** post-scan (e.g., a rule hid it), because only visible channels are attached; or (2) `has_epg` is `Yes` but `managed_epg_assigned` is `False`, meaning the channel is **already linked to another EPG source** that simply has no programmes for it. By default the managed dummy never overwrites an existing link. Enable **♻️ Replace Guides That Have No Programmes** (called Override Empty Existing EPG before this version) to let it take over channels whose linked EPG is blank, then re-run a scan. (Alternatively, clear that channel's EPG in Dispatcharr so it has none, and re-run.)
* **The guide repeats the channel name in blocks all day instead of showing the event**: **📡 Channel Name Format** does not match how your channels are named. When another format reads the names far better, the run result says so and names it, for example `Channel Name Format is US, which reads 0 visible channel name(s); AT reads 52`.
* **A Per-Group EPG Sources mapping does nothing, or a source appears with a long run-together name**: two mappings were probably typed on one line. Each mapping needs its own line. **🔎 Validate** reports a line with more than one equals sign and says how it was read.
* **Guide shows the wrong time**: Verify the **Channel Name Event Timezone** setting matches the timezone encoded in channel names, and that Dispatcharr's **General Settings → Time Zone** is set to your display zone (ECM uses it for guide display; it falls back to UTC when unset).
* **Swedish (pipe-delimited) channels show no title, or the wrong guide name**: Set **📡 Channel Name Format** to `SE` and re-run a scan. `SE` parses `… \| Title \| DDD DD Mon HH:MM TZ \| … \| channel name` and stores the last pipe segment as the broadcaster display name. If you'd left it on `US`, the PPV/LIVE pattern won't match and the channel falls back to its plain name. (Switching formats auto-refreshes the patterns unless you've customized them.)
* **Sports channels named like `NBA 01: Title @ 9 Oct 07:00 PM ET` show the whole channel name in repeating blocks instead of the game**: Set **📡 Channel Name Format** to `AT` and run a scan. Also check **Channel Name Event Timezone**: these names say `ET`, so it should be `US/Eastern`; a different zone puts the game at the wrong hour.
* **Want the managed source gone**: Toggle **Manage Dummy EPG** off and run a scan. Every managed binding is detached. The source row itself stays in the DB (inert) for cheap re-adoption later.
* **Guide shows the literal text `{channel_name}` as the programme title** (e.g. in Emby/Jellyfin EPG): **fixed.** This affected managed channels whose names don't match the event title pattern, so they fall back to `fallback_title_template`. Dispatcharr's dummy-EPG renderer uses that template *verbatim*. It never substitutes `{channel_name}` (the description only showed the real name because ECM left the description template empty, triggering the renderer's built-in default). ECM now sets `fallback_title_template = ""`, which makes the renderer fall back to the real channel name, plus a static `fallback_description_template`. If you still see the literal text, re-run a scan so the plugin rewrites the managed source's templates, then refresh your EPG.
* **Guide shows literal `{month}/{day}` or `{starttime}` in the programme title** (e.g. `GOBI Live From Coachella 2026 {month}/{day} {starttime} CDT`): **fixed.** This hit *matched* event channels whose name has no parseable date **and** time (a bare year like `2026` is not a date). The timezone-localized title template embedded those placeholders, and the renderer leaves any placeholder it can't fill as literal text. ECM now uses a plain `{title}` for the live title, and timed channels still land in the correct, timezone-converted guide slot, and the `Upcoming at` title keeps the localized date and time (it only renders when a date and time were parsed). The `Ended at` title carries the end time only, see the next entry. A related fix lets the event-number separator be `-` (e.g. `LIVE EVENT 31 - GOBI ...`) so the leading `- ` no longer leaks into the title. Re-run a scan and refresh your EPG if you still see the old behavior.
* **The `Ended at` title shows the day before the event ended** (e.g. `Ended at 9/19 12 AM CDT` for an event that ended at midnight on 9/20): **fixed in v1.26.2621024.** Dispatcharr fills `{month}` and `{day}` with the date the event started and has no placeholder for the date it ended, so any event running past midnight got the wrong date. The `Ended at` title now carries the end time and zone only, for example `Ended at 12 AM CDT: RAF 13`. Update the plugin and run one applied scan (not a dry run), which rewrites the managed source's templates.
* **The EPG column reads Not Assigned on hidden channels**: expected with **🔌 Auto-Remove EPG on Hide** on, which removes the guide binding when a channel is hidden, and the managed dummy is attached only to visible channels. Once a channel stays visible, the next scan attaches the managed dummy again if **Manage Dummy EPG** is on.
* **Guide title is a fragment of the air time, such as `00pm` or `Ended at 7 PM CDT: 00pm`**: **fixed in v1.26.2420322.** It affected names whose slot number is followed by text rather than by a date or a time, such as `Boxing 3 : MOSES vs HRGOVIC  4:00pm`. The pattern skipped the slot number and started matching at the air time instead, reading `4` as the slot number and capturing `00pm` as the title. The default pattern now refuses to start a match inside a clock time, so such a name falls back to the plain channel name. Update the plugin and run one scan, which rewrites the managed source's pattern; a pattern you have edited yourself is left alone.
* **My channel names don't match the default pattern**: the default `title_pattern` matches `PPV EVENT ##`, `LIVE EVENT ##`, bare `EVENT ##:` names (the `PPV`/`LIVE` prefix is optional as of v1.26.1711623), and a bare slot number followed by a separator and then a date or a time, such as `07 - 8/14 7pm Broncos at Falcons` (v1.26.2261346). A bare slot number is not accepted when the only number-and-separator in the name is the air time itself, so `Boxing 3 : MOSES vs HRGOVIC  4:00pm` falls back to the plain channel name rather than producing a title of `00pm` (v1.26.2420322). Other formats that lack both the `EVENT` keyword and a date or time after the number (e.g. `USA NBA 01: …`, `Pay Per View 19: …`) still fall back to the plain channel name. You can set your own regex in Dispatcharr under **EPG Sources → ECM Managed Dummy → Pattern Configuration**. **Your custom `title_pattern` / `time_pattern` / `date_pattern` now persist across plugin runs**. The plugin no longer overwrites a pattern you've changed (it only refreshes patterns left at a default it shipped). Use JS-style named groups `(?<title>…)` / `(?<hour>…)` / `(?<month>…)` (the UI validator rejects Python-style `(?P<…>)`; Dispatcharr converts JS groups server-side). The date group must be named `month` even when matching a text month (e.g. `(?<month>Jan|Feb|…)`).

### CSV Export Issues
* Ensure `/data/exports/` directory exists and is writable
* Check available disk space
* Verify no permission issues with the Dispatcharr data directory

## Updating the Plugin

The plugin no longer checks GitHub for a newer release, and the settings page no longer shows a
version status line. Earlier versions checked on every settings-page render, which made the page
depend on outbound internet access; the check was moved behind a button in v1.26.2241846 and removed
outright afterwards. The installed version is shown by Dispatcharr on the Plugins page, and releases
are listed on the GitHub releases page and in the Dispatcharr Plugin Hub.

**Do not delete the plugin to update it.** On Dispatcharr 0.33.0, deleting a plugin with the
trash icon also removes the settings Dispatcharr saved for it, so the settings form comes back
empty and every profile, group and rule has to be entered again. Earlier versions of this guide
told you to delete first; that advice was wrong.

To update from a previous version:

1. **Installed from Find Plugins (the Dispatcharr Plugin Hub):** install the newer version from
   **Find Plugins**. Dispatcharr replaces the plugin files and keeps your settings.
2. **Installed from a zip:** use **Import Plugin** and upload the new zip. Dispatcharr does not
   replace an installed plugin unless the import is told to overwrite it, so choose the overwrite
   option when it is offered.
3. No container restart is needed. If the Plugins page still shows the old version, press the
   refresh control on the Plugins page.
4. Open the plugin's settings, press **🔎 Validate**, then press **▶️ Run Now** once. Several fixes
   only reach the managed guide source on an applied run, not on a dry run.

**If you already deleted the plugin:** install it again and re-enter the settings. The newest CSV
in `/data/exports` lists every setting you had under `Settings:` in its header lines.

## Settings Reference

Settings are grouped into seven sections in the UI. On Dispatcharr 0.34 and later each section can be collapsed; Duplicates, Scheduling & Export, Advanced and Anonymous Usage Counts start collapsed, so expand them to see their settings.

On Dispatcharr 0.34 and later, seven settings are picked from lists instead of typed: **Channel Profiles**, **Channel Groups**, **Stream Name Groups** and **Scheduled Run Times** are pick lists, **Default Event Day by Group** and **Per-Group EPG Sources** are tables with one row per group, and **Hide Rules Priority** is a table with one row per rule. The first time you open the form, they show what you had typed before. The profile and group lists are read when the plugin loads, and the group list holds only groups that contain at least one channel; after creating a profile or adding channels to a new group, press the refresh control on the Plugins page to see it. Scheduled Run Times offers every five minutes. On Dispatcharr 0.33 and earlier these seven settings stay text boxes, written as the tables below describe.

### 📍 Scope

| Setting | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| **📺 Channel Profiles (Required)** | pick list (0.34+), `text` (0.33) | - | Channel Profile(s) to monitor. On 0.33, use comma-separated names for multiple profiles. |
| **📂 Channel Groups** | pick list (0.34+), `text` (0.33) | - | On 0.34, pick the groups; the notes below are about the 0.33 text box. Comma-separated group names to monitor. Leave empty for all groups in the profile(s). Matched **case-insensitively** (as of v1.26.1711623). ⚠️ **Separate these with commas, not `\|`.** The `\|` character belongs only in the three regex fields below; using it here glues several group names into one name that matches nothing, silently dropping them from the scan. Any configured group name that matches no channels is now named in the result message and the CSV header on **every** run, not only when the scan finds nothing at all. |
| **🔤 Name Source** | `select` | `Channel_Name` | Choose the source for rule matching: `Channel_Name` uses the channel name, `Stream_Name` uses the first stream's name in the channel. The three regex fields below are not affected by this setting: they always read the Dispatcharr channel name. |
| **📆 Default Event Day by Group** | table (0.34+), `text` (0.33) | *(empty)* | One row per group (0.34), or one line per group on 0.33, `Group Name = Day`, for example `US: NFL = Sunday`. For names in that group that carry a time but no date and no day word, `[WrongDayOfWeek]` treats the event as on that day, so the channel is hidden on other days instead of appearing in the guide as on today. A day word in the name (including MNF, TNF, SNF) still wins. Use `[WrongDayOfWeek:0]` to show such channels on that day only. |
| **🔀 Stream Name Groups** | pick list (0.34+), `text` (0.33) | *(empty)* | Channel groups (comma-separated on 0.33) that read the first stream's name whatever **Name Source** says. Each must also be in **Channel Groups**. A group listed here and mapped in **Per-Group EPG Sources** gets a newly created source that reads the stream name for the guide too (Dispatcharr 0.32.0 or later). See [Providers that keep the event in the STREAM name](#providers-that-keep-the-event-in-the-stream-name). |

### 🎯 Hide Rules

| Setting | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| **📜 Hide Rules Priority** | table (0.34+), `text` (0.33) | (see default) | The rules that hide a channel. On 0.34, one row per rule: pick the **Rule**, and optionally a **Number** and, for `[PastDate]` only, **Grace hours**; leaving a number on **Default** uses the rule's own default. On 0.33, comma-separated tags such as `[PastDate:0:4h]`. A channel that matches any rule is hidden; the order only decides which rule is named as the reason. An empty table or text box applies the default rules. See "Hide Rule Logic" below. |
| **🚫 Regex: Channel Names to Ignore** | `text` | - | Regular expression to match channel names that should be skipped entirely. |
| **💤 Regex: Mark Channel as Inactive** | `text` | - | Regular expression to hide channels. Processed as part of the `[InactiveRegex]` hide rule. For example, `CANCELL?ED` hides a channel whose name contains CANCELLED or CANCELED, in any case. Before v1.26.2621024 a backslash sequence such as `\b` (word boundary) never matched in this one field, so a pattern like `\bCANCELLED\b` hid nothing; it now behaves as it does in the other two regex fields. |
| **✅ Regex: Force Visible Channels** | `text` | - | Regular expression to match channels that should ALWAYS be visible, overriding any hide rules. Use this for year-round channels that sit in an event group, such as a league's RedZone or Network feed, which carry no date and are otherwise hidden by `[UndatedAge:N]`. |
| **📅 Past Date Grace Period (Hours)** | `number` | `4` | Extra hours to wait before hiding a past event, used by the `[PastDate]` rule. For day-only names this is the wait after midnight; for names carrying a clock time it is added on top of the event's start + Event Duration. |
| **🕒 Undated Event Grace Period (Hours)** | `number` | `1` | Extra hours to wait past an undated event's inferred end before hiding it, used by the `[UndatedEnded]` rule. Raise it for events that overrun. `[UndatedEnded:hours]` overrides it for one rule list. |

**All three regex fields above are matched against the Dispatcharr channel name, whatever the Name Source setting is set to.** Those three fields pick out a particular channel to skip, hide or keep visible, and you write them while looking at the channel list, so they do not follow **Name Source**; the stream bound to a channel can also be replaced on any M3U refresh. Every other hide rule does read the **Name Source** text. Earlier versions matched these three fields against the **Name Source** text too, so setting **Name Source** to `Stream_Name` made a pattern written for channel names quietly stop matching. They are never matched against guide programme titles or descriptions, so text copied out of the TV Guide will not match anything. Separate alternatives with `|`, for example `NFL REDZONE|NFL NETWORK`. A regex field that you have filled in but that matched no channels is reported in the result message and counted in the CSV header under **Regex Field Matches**, so a pattern that can never fire is visible rather than looking like one that works.

**A common mistake, and what warns you about it.** Because `|` separates alternatives, pasting names that already contain a `|` into one of these fields quietly turns each fragment into its own alternative. Typing four channel group names such as `USA | Sports` and `USA | Kids` into the ignore field gives the pattern the alternatives `USA `, ` Sports `, `USA `, ` Kids ` and so on, so every channel whose name contains the text `USA ` is skipped. The pattern is valid, it just does not mean what it looks like. **Validate Configuration** now reports this: an alternative that begins or ends with a space, or an empty alternative left by a stray `|`, is called out with the offending text, and the full explanation for each one is written to the Dispatcharr log. Short alternatives with no surrounding space, such as `NFL|NHL|NBA`, are not flagged, because that is the normal way to write a list of league codes.

### 🎭 Duplicates

| Setting | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| **🎭 Duplicate Handling Strategy** | `select` | `lowest_number` | Which copy stays visible when several channels carry the same event: **Keep Lowest Channel Number**, **Keep Highest Channel Number** or **Keep Longest Channel Name**. A blank value behaves as Keep Lowest Channel Number. You cannot name one particular channel as the one to keep. |
| **🔄 Keep Duplicate Channels** | `boolean` | `False` | If enabled, duplicate channels will be kept visible instead of being hidden. The duplicate strategy above will be ignored. |

### 🔌 EPG Management

| Setting | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| **🔌 Auto-Remove EPG on Hide** | `boolean` | `True` | If enabled, **removes** EPG data from a channel when the plugin hides it (clears stale guide data). This does *not* create EPG. To give visible channels a placeholder guide use **🗓️ Manage Dummy EPG** below. |
| **🗓️ Manage Dummy EPG** | `boolean` | `False` | The setting that **creates** guide data: visible channels with no EPG get bound to the plugin-managed dummy EPG source. Disables cleanly: toggling off detaches all channels from the managed source on the next scan. |
| **♻️ Replace Guides That Have No Programmes** | `boolean` | `False` | Requires **🗓️ Manage Dummy EPG**. Lets the managed dummy also take over visible channels already linked to a real (non-managed) EPG source that currently has **no programmes** in the next 24h (a blank guide). Channels whose linked EPG has any upcoming programme are never touched, including a guide that only repeats a placeholder such as `No Event Today`; see the next setting for that. Default off so real EPG is never overwritten unless you opt in. (new in v1.26.1711623; labelled **Override Empty Existing EPG** until this version) |
| **🧩 Regex: Placeholder Guide Titles** | `text` | *(empty)* | Requires **♻️ Replace Guides That Have No Programmes**. A linked guide in which **every** programme title in the next 24h matches this pattern is treated as having no programmes, so the managed dummy replaces it. For a provider guide that fills event channels with `No Event Today`, enter `NO EVENT`. A guide with even one title that does not match is never replaced. Case-insensitive regular expression. This is the only regex field that reads guide programme titles; the other three read channel names. Leave blank to disable. |
| **📡 Channel Name Format** | `select` | `US` | How channel names are structured for the dummy EPG parser. `US` = `PPV/LIVE EVENT ##: Title (MM.DD HH:MM AM/PM TZ)`, bare `EVENT ##: Title (…)` (no `PPV`/`LIVE` prefix required, as of v1.26.1711623), and a bare slot number followed by a date or a time such as `07 - 8/14 7pm Broncos at Falcons` (v1.26.2261346). `SE` = pipe-delimited `PREFIX \| Title \| DDD DD Mon HH:MM TZ \| extras \| channel name` (24-hour time, textual month); the last pipe segment (e.g. `SE: VIAPLAY PPV 20`) is stored as the EPG display name so the guide's channel list shows the broadcaster instead of the full stream name. `AT` = `PREFIX ##: Title @ DD Mon HH:MM AM/PM TZ`, the date after an `@`, day first or month first, such as `NHL 01: Kraken @ Red Wings @ 9 Oct 07:00 PM ET`. |
| **⏱️ Event Duration (hours)** | `number` | `3` | How long each scheduled event appears in the guide. Before this window the guide shows `Upcoming at <start-time>: <title>`; after, `Ended at <end-time>: <title>`. |
| **📺 Channel Name Event Timezone** | `select` | `US/Eastern` | Timezone encoded in event times within channel names (e.g., `US/Eastern` for channels like `(4.17 8:30 PM ET)`). Independent of Dispatcharr's global time zone. |
| **🗂️ Per-Group EPG Sources** | table (0.34+), `text` (0.33) | *(empty)* | Gives a channel group its own dummy EPG source: one row per group with the source name typed in (0.34), or one mapping per line as `Group Name = Source Name` (0.33). A group you do not list keeps the shared source, so leaving this blank changes nothing. See [Per-Group EPG Sources](#per-group-epg-sources) below. (new in v1.26.2451734) |

### ⏰ Scheduling & Export

| Setting | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| **⏰ Scheduled Run Times** | pick list (0.34+), `text` (0.33) | - | Times to run daily. On 0.34, pick from a list in five-minute steps; on 0.33, type comma-separated 24-hour HHMM times. Leave empty to disable. |
| **📄 Enable Scheduled CSV Export** | `boolean` | `False` | If enabled, a CSV report is written when the plugin runs on a schedule and after each automatic rescan following an M3U refresh. On Dispatcharr 0.34 and later, the run history of **Auto-rescan after M3U refresh** (under Tasks, **View history**) names each rescan's CSV by its full path. The history cannot link to the file: open it from `/data/exports`. |
| **🧹 Delete CSV Exports Older Than (Days)** | `number` | `0` | Housekeeping for the CSV files this plugin writes to `/data/exports`. After each export, its own exports older than this many days are deleted. `0` keeps every file and is the default, so nothing is removed unless you ask for it. Exactly this many days old does not count as older. The file just written is never deleted and at least one file always survives, so a small number cannot empty the directory. **Only files this plugin wrote are touched.** See [CSV housekeeping](#csv-housekeeping) below. |
| **🔄 Auto-rescan after M3U refresh** | `boolean` | `False` | If enabled, the plugin re-runs its visibility scan automatically after each M3U account refresh. Dispatcharr's Auto Channel Sync re-enables (un-hides) channels in synced groups on every refresh; this re-hides them right after. Leave off if you do not use Auto Channel Sync. |


### CSV housekeeping

`/data/exports` is shared. Measured on one live installation it held 126 files written by six
different plugins, of which 14 belonged to this one. That is why the cleanup selects files by this
plugin's own filename prefixes as well as the `.csv` ending, and never by a wildcard: a rule that
matched on the ending alone would delete other plugins' reports.

The cleanup runs immediately after each export, which is the only moment the directory grows, so
there is no separate scheduled job to configure or to go wrong. It never interrupts an export: if a
file cannot be deleted it is logged and the run carries on.

**The Clear CSV Exports button ignores this setting** and still deletes every CSV this plugin has
written, which is what pressing it implies.

Two exports are covered, because the plugin writes two kinds: the scan reports named
`event_channel_managarr_*.csv` and the removal report named `epg_removal_*.csv` that the
**Remove EPG from Hidden Channels** action writes.

### ⚙️ Advanced

| Setting | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| **🐢 Rate Limiting** | `select` | `none` | Pause between per-channel ORM operations. Options: `None (fastest)` / `Low (~0.05s)` / `Medium (~0.2s)` / `High (~0.5s)` per channel. Useful for very large profiles or constrained databases. |
| **📊 Share Anonymous Usage Counts** | `boolean` | on | Sends this plugin's Visibility Changes total and a random id to the plugin author's counter. See [Anonymous Usage Counts](#anonymous-usage-counts). |

## Hide Rule Logic
The plugin checks each channel against the **Hide Rules Priority** rules in the order you define. A channel that matches any rule is marked to be hidden; if no rule matches, it is marked to be shown. Every rule can only hide a channel, so the order never changes which channels are hidden: it decides only which rule is named as the reason in the CSV `reason` column and the run summary, because checking stops at the first rule that matches.

On Dispatcharr 0.34 and later the rules are a table with one row per rule. **Rule** picks the tag, **Number** is the number a tag takes after its colon (leave it on **Default** for the rule's own default), and **Grace hours** is the `Xh` part of `[PastDate:days:Xh]`, used by `[PastDate]` only. The table cannot move a row up or down: to change the order, change the **Rule** in each row. The first time you open the form, the table shows the tags you had typed before.

**Default Rules:**
`[InactiveRegex],[BlankName],[WrongDayOfWeek],[NoEventPattern],[EmptyPlaceholder],[PastDate:0],[FutureDate:2],[UndatedEnded],[UndatedAge:2],[ShortDescription],[ShortChannelName]`

**Available Rule Tags:**

| Rule | Parameter | Description |
| :--- | :--- | :--- |
| **[NoEPG]** | - | Hides if no EPG is assigned OR if the assigned EPG has no program data for the next 24 hours. (Skips custom dummy EPG, including the plugin-managed source.) |
| **[BlankName]** | - | Hides if the channel name is blank. |
| **[WrongDayOfWeek]**, **[WrongDayOfWeek:days]** | days either side, default 1 | Hides if the name contains a day name (e.g., "MONDAY", "Mon", "Saturday", "Sat") and the named day is more than the given number of days from today in Dispatcharr's time zone. Plain `[WrongDayOfWeek]` allows one day either side, which keeps US/EU named channels visible to viewers in distant timezones (e.g., Australia seeing "Monday Night Football" on local Tuesday). `[WrongDayOfWeek:0]` means the named day only. Recognizes full/abbreviated day names plus MNF/TNF/SNF. A name with no day word uses its group's day from **Default Event Day by Group**, if one is set. |
| **[NoEventPattern]** | - | Hides if the name contains patterns like "no event", "offline", "no games scheduled". |
| **[EmptyPlaceholder]** | - | Hides if the name ends with a separator (`:`, `\|`, `-`) and has no event title after it, OR if the name contains a parenthesized literal template token like `(MM.DD h:mmAM/PM ET)` indicating an unpopulated stub channel. |
| **[ShortDescription]** or **[ShortDescription:chars]** | optional `chars` (int) | Hides if the event title (the text after a `:`, `\|` or ` - ` separator) is shorter than `chars` characters. Defaults to **15** when no number is given, which is the value this rule always used. Give it a number to move the line: on one provider's channels `NCAAF 25: FS1 [1080p]` is hidden (11 characters after the colon) while `NCAAF 26: SEC NETWORK [1080p]` stays visible (19), and `[ShortDescription:25]` would catch both. The threshold applied is recorded in the CSV `reason` column. |
| **[ShortChannelName]** or **[ShortChannelName:chars]** | optional `chars` (int) | Hides if the *entire name* is shorter than `chars` characters and has *no* separator. Defaults to **25** when no number is given, which is the value this rule always used. |
| **[NumberOnly]** | - | Hides if the channel name is just a prefix followed by a number (e.g., "PPV 12", "EVENT 15") with no event details. |
| **[PastDate:days]** or **[PastDate:days:Xh]** | `days` (int), optional `Xh` (grace hours) | Hides if the name contains a date that is more than `days` in the past (e.g., `[PastDate:0]` hides yesterday's events). Optionally specify grace period inline like `[PastDate:0:4h]` to override the global grace period setting. **Time-aware matching (v1.26.1711623):** if the name carries an explicit `stop:YYYY-MM-DD HH:MM:SS` end timestamp, the rule compares the **actual end time** (`stop:` + `days`/grace); if it carries a clock time but no `stop:` (e.g. `(6.19 7:30 PM ET)`), the event is assumed to end **Event Duration hours** after its start (localized in the **Channel Name Event Timezone**), and the rule hides it once that end + `days`/grace has elapsed. Day-only names (no parseable time) keep the original calendar-day behavior. |
| **[FutureDate:days]** | `days` (int) | Hides if the name contains a date that is more than `days` in the future (e.g., `[FutureDate:2]` hides events 3+ days from now). "Today" is resolved in Dispatcharr's time zone, consistent with the other date rules (v1.26.1711623). |
| **[PreEvent]** or **[PreEvent:minutes]** | optional `minutes` (int, 0 or more) | Hides a channel whose name carries a **date and a clock time** until `minutes` before the event starts. Defaults to **15** when no number is given. The start is read the same way `[PastDate]` reads it, in the **Channel Name Event Timezone**, so `NCAAF 84: USC vs. Wisconsin @ 24 Oct 07:00 PM ET` appears at 6:45 PM Eastern (5:45 PM Central). A name with no date or no clock time is never hidden by this rule. **Not in the default list**; see "Show a channel only shortly before its event" below. |
| **[UndatedAge:days]** | `days` (int) | Hides channels whose names contain **no parseable date** once they've been visible for more than `days` days. Persists per-channel first-seen state in `/data/plugins/_data/event-channel-managarr/undated_first_seen.json`. Resets a channel's age when its name changes. Days are calendar days in Dispatcharr's time zone, so `[UndatedAge:0]` hides an undated channel from the day after it was first seen, not on the same day. A low number also hides a live game whose name carries no date, because the rule has nothing in the name to tell it the game is on. |
| **[UndatedEnded]** or **[UndatedEnded:hours]** | optional `hours` (int) | Hides a channel whose name carries a **clock time but no date** once that event's inferred end has passed. The window starts on the day the name states, when it states one: a name carrying a full day of the week, or the football markers `MNF`, `TNF` or `SNF`, is anchored to the first such day on or after the date the channel was first seen, so a slate published on a Thursday for a Monday night game is not treated as a Thursday event. A name stating no day uses the first-seen date itself (the same `undated_first_seen.json` record `[UndatedAge:days]` uses). To that start the rule adds the time read from the name, plus the event duration and time pattern taken from the dummy EPG source the channel is bound to (falling back to the **Event Duration** and **Channel Name Event Timezone** settings), plus the grace period. Without a number it reads the **Undated Event Grace Period (Hours)** setting. Every step fails open: a channel with no first-seen record, no readable time or an unusable timezone stays visible and is left to `[UndatedAge:days]`. |
| **[InactiveRegex]** | - | Hides if the name matches the `Regex: Mark Channel as Inactive` setting. |

#### Undated events with a clock time (`[UndatedEnded]`)

Some providers name a channel with a start time and no date at all, such as `Boxing 3 : MOSES vs HRGOVIC  4:00pm`. `[UndatedAge:days]` can only count whole calendar days for such a name, so it hides a late-evening event at midnight or keeps a finished one until the next day. `[UndatedEnded]` computes the real window instead and hides the channel once the event has actually ended, plus the grace period.

Things worth knowing before you rely on it:

* **It controls visibility only.** Dispatcharr renders a dateless time as a programme that recurs every day, so the repeated guide entry stops when the channel is hidden and not before. The plugin cannot make Dispatcharr stop generating that entry.
* **The hide happens on the next scan**, so schedule a run shortly after your latest events end. A channel stays visible until a scan evaluates it.
* **A long grace period keeps a finished event in the guide as if it were still to come.** Because Dispatcharr repeats a dateless event every day, a channel that stays visible after its event shows `Upcoming at <time>` again the next day. A grace of several days, for example `[UndatedEnded:96]` together with `[UndatedAge:4]`, is useful when a provider publishes a weekend slate on the Thursday before, because the name gives no way to tell a Friday event from a Saturday one. The cost is that Friday's finished events stay visible, listed as upcoming, until the grace runs out.
* **From Dispatcharr 0.32.0, a dateless event that runs past midnight in the guide source's timezone shows as upcoming once that midnight passes.** Dispatcharr 0.32.0 places a dateless event on the current date in the source timezone, so after midnight there the game that began the previous evening is no longer shown as on now, and the guide grid shows `Upcoming at <time>` for the next day's occurrence instead. With the default source timezone, US/Eastern, this starts at midnight Eastern, which is 11 PM Central. The date in an `Upcoming at {month}/{day}` label is taken from the Dispatcharr server's own clock, so on a server whose timezone is behind the source timezone it can name the previous day until midnight on the server. This is Dispatcharr's guide generation, not a plugin setting, and it does not change which channels the plugin shows or hides.
* **A name that states a day of the week is anchored to that day.** A full day name, or the football markers `MNF`, `TNF` and `SNF`, is resolved to the first such day on or after the date the channel was first seen. A provider that publishes a weekend slate several days early would otherwise have every one of its events judged against the day the channels appeared. The day is read from the name and never guessed from its absence, and it only ever moves the window later, never earlier. No short form is read at all, so `Wed`, `Thu` and the rest anchor nothing: `Sat` and `Sun` appear inside ordinary names such as the broadcaster SAT.1 and the team Arizona State Sun Devils, and a day taken from an ordinary word would move the window rather than widen it, so the whole set is left out rather than some of it. A full day name is read wherever it appears, including inside a programme title, so a channel called `Saturday Night Live 11:30pm` is anchored to Saturday. That can only keep such a channel visible longer, never hide it sooner, and `[UndatedAge:days]` remains the outer bound.
* **Keep `[UndatedAge:days]` in the list after it.** It is the outer bound for a channel whose first-seen record was written late or rebuilt, where the inferred window would be wrong by a day.
* **A setting the rule cannot read is reported in the log, once per run.** If a dummy EPG source carries a time pattern that is not a valid regular expression, or a program duration that is not a whole number of minutes, or a timezone this installation does not know, the plugin writes a warning naming the source and the value, and says what it used instead. These substitutions all shorten or abandon the event window, so without the warning a mistyped value would look exactly like the rule working correctly.
* **A time pattern that matches nothing is respected.** If you narrow a source's time pattern so that, for example, a slot number is not read as an hour, a name your pattern refuses is treated as carrying no time. Earlier behaviour silently fell back to the built-in am/pm pattern, which undid the narrowing. A pattern that does not compile at all still falls back to the built-in one, so a typing mistake does not stop names being read, and that fallback is now logged.
* **A channel that appears after its inferred window has already closed is left visible.** A channel first seen at 23:00 and named for a 1:00am event is named for the next 1:00am, not the one that ended eighteen hours earlier, so the rule declines to act rather than hiding a channel whose event has not started. This needs the first-seen moment, which the plugin began recording alongside the date in this version; a record written by an earlier version carries the date only and does not get the check until its channel name next changes. A channel whose name states a day is checked against the window for that day, so a channel that used to be left visible for ever by this check can now be hidden once its real event has ended.
* **An existing installation keeps its stored rule list.** Dispatcharr never prunes or rewrites a setting you have saved, so if you have edited **Hide Rules Priority** you must add `[UndatedEnded]` to it by hand, before `[UndatedAge:2]`.

#### How far ahead should a channel appear? (`[FutureDate:days]`)

This is the most commonly misread rule, because a channel named for a game that has not started yet is *supposed* to be visible under the default.

`[FutureDate:days]` hides a channel only when its date is **more than** `days` ahead. With the default `[FutureDate:2]`, a channel named `NFL : 15 - 8/22 10pm Cowboys at Cardinals` is visible all day on 8/20, 8/21 and 8/22, and is hidden only while the date is three or more days out. If you see event channels with no game on right now, check their names: if the date is tomorrow, this is the rule working as configured.

| You want | Use |
| :--- | :--- |
| The channel visible only on the day of the event | `[FutureDate:0]` |
| Visible from the day before | `[FutureDate:1]` |
| Visible up to two days ahead (default) | `[FutureDate:2]` |

`[PastDate:0]` handles the other end, removing the channel once the event has finished plus the **Past Date Grace Period**.

#### Show a channel only shortly before its event (`[PreEvent:minutes]`)

`[FutureDate:days]` works in whole days. `[PreEvent:minutes]` works in minutes, for names that carry a date and a clock time: with `[PreEvent:15]` a channel for a 1:00 PM game stays hidden until 12:45 PM, then appears and stays until `[PastDate:0]` removes it after the game.

* **It is not in the default list.** Add it to **Hide Rules Priority** yourself. If it were added for everyone, every one of today's events would disappear from existing lineups until shortly before it started.
* **The channel appears on the first scan after the cutoff.** The rule is evaluated only when the plugin runs, so schedule runs, or run the plugin from an external scheduler, often enough for the margin you choose. With runs every 15 minutes, `[PreEvent:15]` makes a 1:00 PM channel appear at 12:45 PM at the earliest and at the next run after that at the latest.
* **It controls visibility only.** The guide entry before the event comes from Dispatcharr's dummy EPG, which starts the "Upcoming" entry on the half hour when your client fetches the guide. The plugin cannot change that.
* **One number applies to every group.** There is no per-group value.

### Duplicate Handling
To prevent multiple versions of the same event from being visible, the plugin:
1.  Normalizes channel names *and* event descriptions (e.g., "PPV 1: UFC" and "PPV 2: UFC" are duplicates, but "PPV 1: UFC" and "PPV 1: Boxing" are not).
2.  Groups all channels with the same normalized event.
3.  Within a group, it keeps only one channel visible based on your selected **Duplicate Handling Strategy** and hides all others.

Three details that answer most questions about it:

* **Only channels that would otherwise be visible are compared.** A channel already hidden by a hide rule is not a duplicate of anything, so a run in which every channel is hidden reports 0 duplicates.
* **A duplicate hide carries no hide rule.** Its CSV `reason` reads `[Duplicate] Another channel has the same event and was kept`, and the header counts it under **Duplicates Hidden**. If you show one of these channels by hand, the next scan hides it again. Look for the same event on the other channel number, or turn on **Keep Duplicate Channels**.
* **The plugin hides channels; it never deletes them.** A hidden channel leaves the profile, and so the lineup and guide for that profile, but it is still listed in Dispatcharr. Delete unwanted copies in Dispatcharr's own channel list.

### Supported Date Formats
The plugin can extract dates from channel names in the following formats (checked in priority order):

| Format | Example | Notes |
| :--- | :--- | :--- |
| **start:YYYY-MM-DD HH:MM:SS[ AM/PM]** | `start:2024-12-25 20:00:00` or `start:2024-12-25 08:00:00 PM` | Highest priority. Matches exact datetime in channel name. A trailing 12-hour `AM`/`PM` is optional and converted to 24-hour time. |
| **stop:YYYY-MM-DD HH:MM:SS[ AM/PM]** | `stop:2024-12-25 23:00:00` or `stop:2024-12-25 11:00:00 PM` | Matches end datetime in channel name. Optional `AM`/`PM` supported. |
| **(YYYY-MM-DD HH:MM:SS[ AM/PM])** | `(2025-11-22 15:10:00)` or `(2026-05-01 02:20:00 PM)` | Matches datetime within parentheses. A trailing 12-hour `AM`/`PM` is optional (e.g. `02:20:00 PM` → 14:20); `12 AM` → 00:00, `12 PM` → 12:00. |
| **M/D/YYYY** or **M/D/YY** | `12/25/2024` or `15/04/2026` | Slash-separated date with year. Interpreted per the **Date Format in Channel Names** setting (Auto / US / EU). |
| **(MONTH DD)** | `(Dec 25)` or `(December 25)` | Month name and day in parentheses. |
| **DDth/st/nd/rd MONTH** | `25th Dec` or `1st January` | Day with ordinal suffix followed by month name. |
| **MONTH DD[ HH:MM[:SS][ AM/PM]]** | `Dec 25`, `Nov 8 16:00`, or `Jun 20 4:00 PM` | Month name followed by day (no parentheses), with an optional time. A 24-hour time works as before; a 12-hour time with `AM`/`PM` is now honored and optional seconds are tolerated (v1.26.1711623). |
| **YYYY MM DD** | `2024 12 25` | Space-separated year, month, day. |
| **M.D[ h:mm AM/PM]** | `12.25` or `6.19 7:30 PM` | Dot-separated date (assumes current year). Interpreted per the **Date Format in Channel Names** setting. An optional trailing 12-hour time is captured and attached to the date (v1.26.1711623), so `[PastDate]` can judge by the real event time. |
| **M/D[ h:mm AM/PM]** | `12/25` or `6/19 8:00 PM` | Slash-separated date (assumes current year). Interpreted per the **Date Format in Channel Names** setting. Skipped when followed by a colon (e.g. `1/3:30pm`) so time ranges aren't misread as dates. An optional trailing 12-hour time is captured as above. |

**Date format setting:** The 📅 **Date Format in Channel Names** setting (default `Auto`) controls how numeric `M/D`, `M.D`, and `M/D/YYYY` patterns are interpreted:

* **Auto (recommended)**: try MM/DD first; if the month is invalid (> 12), retry as DD/MM. Handles most regional data without configuration.
* **US (MM/DD)**: always month first. Use this if you want to force US-style parsing (e.g. ambiguous `04/05` always means April 5).
* **EU (DD/MM)**: always day first (e.g. `15/04` = April 15, ambiguous `04/05` means May 4).

**Note:** When using `[PastDate]` or `[FutureDate]` rules, the plugin will attempt to extract a date using these formats. If no date is found, the rule will not match and the next rule in your priority list will be checked. The `[UndatedAge]` rule handles the "no date found" case directly.

## Managed Dummy EPG

When **🗓️ Manage Dummy EPG** is enabled:

* A single plugin-managed `EPGSource(source_type='dummy', name='ECM Managed Dummy')` row is created on first use.
* Visible channels in the monitored profile(s) with **no EPG assigned** are bound to it via a per-channel `EPGData` row keyed by `channel.uuid`.
* Channels that already have a real EPG binding (XMLTV, Schedules Direct) are never touched, **unless** you enable **♻️ Replace Guides That Have No Programmes**, which extends the takeover to channels linked to a non-managed source that has **no programmes in the next 24h** (a blank guide). Channels whose linked EPG has real upcoming programmes are still never touched. (v1.26.1711623) With **🧩 Regex: Placeholder Guide Titles** filled in, a guide whose every upcoming title matches that pattern also counts as blank.
* Every run reports how many visible channels kept another guide, and names the guides, in the result message and in the CSV header line `Guides left in place`.
* The title parser matches `PPV EVENT ##:`, `LIVE EVENT ##`, bare `EVENT ##:` names (the `PPV`/`LIVE` prefix is optional as of v1.26.1711623), and, as of v1.26.2261346, a bare slot number with no keyword at all when it is followed by a separator and then a date or a time (`07 - 8/14 7pm Broncos at Falcons`). A number that is *not* followed by a date or a time is still ignored, so an ordinary channel called `60 Minutes` keeps its full name.
* When the managed EPG is detached from a channel, its now-unreferenced managed `EPGData` row is deleted, so the managed source doesn't accumulate orphan rows over time (v1.26.1711623).
* The detach is **scoped to the groups you actually scan** (v1.26.1711720): running with a narrow **Channel Groups** filter only de-manages channels in those groups and never strips the managed dummy off channels in other groups. Toggling **Manage Dummy EPG** off still performs a full teardown across the whole source.
* **Channels that claim a different timezone get their own source** (v1.26.2241846). A channel whose name positively claims a timezone other than the configured default is re-pointed onto a managed dummy source dedicated to that zone, created on first use. Previously every managed channel shared one source, so a channel needing different guide times was corrected and then reclaimed by the default source within hours, repeatedly. The step runs at the end of the managed pass, moves a channel only when its current EPG binding is safe to move, and leaves any channel that claims nothing exactly where it is. Sources left with no channels are reaped.
* **Channel names with a UK time are read in London time** (v1.26.2981641). A name that states its time as UK, either `UK 5:00pm` or `6:30pm uk`, is moved to its own source, `ECM UK Dummy`, which reads that time in `Europe/London` and shows it in your Dispatcharr time zone. `Boxing 1 | SMITH vs PUELLO UK 5:00pm` appears in the guide as `SMITH vs PUELLO` starting at 12:00 PM Central on a day when the UK is on GMT and Chicago on CDT. The word UK must be next to the time: `VAN vs. #12 UK`, where UK is a team, is not read as a time zone. Providers reuse slots such as `Boxing 1` for events in different time zones, so a channel on `ECM UK Dummy` whose name no longer states a UK time returns to `ECM Managed Dummy` on the next applied run. Like the shared source, `ECM UK Dummy` is maintained by the plugin and cannot be a target in Per-Group EPG Sources. A name with no date is placed on the current day in London, so after midnight London time the guide shows the event as upcoming on the next day; this is how Dispatcharr places any undated event.
* **The `Upcoming at …` and `Ended at …` times follow the channel-name format** (v1.26.2241846). Dispatcharr's dummy renderer offers both 12-hour and 24-hour placeholders and never chooses between them itself, so the plugin picks: `SE` uses the 24-hour form to match the 24-hour times its channel names carry, `US` keeps 12-hour AM/PM. Setting a display timezone converts the *instant*, not the clock format, so it can never produce a 24-hour title on its own.
* Dispatcharr's `generate_custom_dummy_programs` renders the guide on demand using regex patterns + templates stored in the source's `custom_properties`:
  * **During the event window** (length = Event Duration hours, starting at the time extracted from the channel name in the configured Channel Name Event Timezone): the event title.
  * **Before the event window**: `Upcoming at <start-time>: <title>`.
  * **After the event window**: `Ended at <end-time>: <title>`.
  * **For names with no parseable time**: a 24-hour program with the channel name (fallback template).
* Toggling **Manage Dummy EPG** off cleanly unbinds every channel the plugin attached. On the next scan, `epg_data` is set to `None` for any channel still pointing at the managed source. The source row itself is preserved for cheap re-adoption.

### Which fields on the shared source are yours to edit

The plugin keeps the shared `ECM Managed Dummy` source up to date on every applied run, but it
does not own every field on it. Two of them are yours:

- **Fallback title template**
- **Fallback description template**

These are the text the guide shows for a managed channel whose name does not match the event
title pattern. Edit either in Dispatcharr's own EPG source editor and the plugin will leave your
wording alone from then on. It recognises its own shipped defaults, so an installation still
carrying an older default is still upgraded automatically; anything else is treated as yours.

Everything else on that source is maintained by the plugin and hand edits are replaced on the
next applied run. That includes the **title**, **upcoming title** and **ended title** templates,
which are not fixed text: the plugin rebuilds them from your **Channel Name Event Timezone**,
**Date Format** and **Channel Name Format** settings, so they have to change when those settings
change. Change those settings rather than the templates.

The three pattern fields, **title pattern**, **time pattern** and **date pattern**, follow the
same rule as the two fallback templates: yours once you edit them, upgraded automatically while
they still hold a default the plugin shipped.

A per-group source created through **Per-Group EPG Sources** is different again, and every field
on it is yours. See [The source is yours after the plugin creates it](#the-source-is-yours-after-the-plugin-creates-it) below.


### Providers that keep the event in the STREAM name

This catches out anyone whose provider puts the event details in the **stream** name while the **channel** name stays fixed, for example a channel called `NFL : 15 - [1080p]` fed by a stream called `NFL : 15 - 8/22 10pm Cowboys at Cardinals [1080p]`, or channels whose names were right last week while the provider has since renamed the streams for this week's games.

Two things read a name, and each has its own setting:

* **This plugin's hide rules** read the text chosen by **Name Source**, which applies to every group in the scan. To make only some groups read the stream name, list them in **🔀 Stream Name Groups** and leave **Name Source** on `Channel_Name`. Use this when one group keeps stale channel names while another group's channel names are more current than their streams.
* **The guide entry** is rendered by Dispatcharr from a dummy EPG source. Since Dispatcharr 0.32.0 a dummy source can read the stream name: its **Name Source** field in Dispatcharr's EPG source editor. That field belongs to the whole source, so do not switch the shared `ECM Managed Dummy` source unless every group on it should read stream names. Instead, give the group its own source in **Per-Group EPG Sources** and list the group in **Stream Name Groups**: the plugin then creates that source already set to read the stream name. A source that existed before is not changed; set its **Name Source** yourself.

On Dispatcharr before 0.32.0 the guide always reads the channel name, so the guide entry shows the channel name plus the static description `Live event. Guide information is currently unavailable.` while hiding and showing still work.

**The guide shows yesterday's game on a channel whose stream now carries today's.** Many providers reuse the same numbered streams every day and rename them. A channel you created by hand keeps the name it was given, so its guide entry, and this plugin's date rules under `Channel_Name`, keep reading the old game. With **Auto Channel Sync** enabled for the group, Dispatcharr renames each channel it created when the stream's name changes (checked in Dispatcharr 0.31.0 and 0.32.0), which keeps the channel name current. If you turn it on, also enable **🔄 Auto-rescan after M3U refresh**, because each sync turns every channel in the group back on.

### Channel Name Formats

The **📡 Channel Name Format** setting tells the parser how event titles, times, and dates are laid out in your channel names. The parser ships regex defaults for each format and stores them on the managed source's `custom_properties` (you can override them in Dispatcharr's Pattern Configuration; the plugin only auto-refreshes patterns you haven't customized).

| Format | Example channel name | Parsed title | Notes |
|---|---|---|---|
| **US** (default) | `PPV EVENT 12: Cage Fury FC 153 (4.17 8:30 PM ET)` | `Cage Fury FC 153` | 12-hour AM/PM time, numeric `MM.DD` date. Also handles `LIVE EVENT ##`, leading-time variants, bare `EVENT ##: Title (…)` with no `PPV`/`LIVE` prefix (v1.26.1711623), and a bare slot number followed by a date or a time, such as `07 - 8/14 7pm Broncos at Falcons` (v1.26.2261346). |
| **SE** | `LIVE \| GIRONA - REAL SOCIEDAD \| Thu 14 May 19:55 CEST (SE) \| 8K EXCLUSIVE \| SE: TV4 PLAY PPV 7` | `GIRONA - REAL SOCIEDAD` | Pipe-delimited; 24-hour time, textual month (`14 May`). The **last** pipe segment (`SE: TV4 PLAY PPV 7`) becomes the EPG display name, so the guide's channel list shows the broadcaster rather than the full stream name. |
| **AT** | `NHL Game Pass 01: Kraken @ Red Wings @ 9 Oct 07:00 PM ET` | `Kraken @ Red Wings` | The event date follows an `@`, day first (`9 Oct`) or month first (`Jun 22`); 12-hour AM/PM time, or a 24-hour time with no AM/PM. The prefix ends at the first `NN:` or `NN \|`, so `MLB 02 \| Dodgers at Braves NATIONAL @ 7 Oct 06:00 PM ET` reads `Dodgers at Braves NATIONAL`. An `@` inside the title is kept. A name with no date after an `@`, such as `NHL 09: NO EVENT`, keeps the plain fallback block. Month names are read in title case (`Oct`, not `OCT`). |

* **SE display names resync every run.** Because the broadcaster segment can change between M3U refreshes, SE mode re-checks and updates `EPGData.name` for already-attached channels on each scan (US mode only sets it on first attach).
* **Switching formats** auto-refreshes the stock patterns (both formats' historical defaults are recognized), so changing between `US`, `SE` and `AT` and re-scanning picks up the right patterns without manual edits, unless you've customized a pattern, which is always preserved.

### Localized Time in EPG Titles

When **`Event Timezone`** (`dummy_epg_event_timezone`) and **Dispatcharr's global time zone** (General Settings → Time Zone) are different, ECM rewrites the dummy EPG titles to show the program's local time and zone abbreviation:

| Setup | Channel name | Title in guide |
|---|---|---|
| Event TZ `US/Eastern`, Dispatcharr TZ `America/Chicago` (DST active, e.g., May) | `Boxing 5/9 8:30 PM ET` | `Boxing 5/9 7:30 PM CDT` |
| Same setup, standard time (e.g., November) | `Boxing 11/9 8:30 PM ET` | `Boxing 11/9 7:30 PM CST` |
| Event TZ == Dispatcharr TZ | (any) | `Boxing` (plain) |

**The display time zone comes from Dispatcharr's General Settings → Time Zone** (it also drives when scheduled runs fire and the day-of-week/date rules). When that is unset, ECM falls back to `UTC`, so EPG titles will show UTC times until you set a zone in Dispatcharr.

**DST caveat:** the abbreviation (`CST` vs `CDT`) is recomputed every time ECM runs. If you disable scheduling and don't trigger a manual run after a DST transition, the abbreviation will be stale (the *time itself* is always correct, only the trailing label lags). Run ECM once after a DST change to refresh.

**Date format inside the `Upcoming at` title** follows your existing `Date Format` setting:
- `US` or `Auto` → `M/D` (e.g., `5/9`)
- `EU` → `D/M` (e.g., `9/5`)

**Numeric-offset zones** (e.g., `Etc/GMT+5`) suppress the abbreviation suffix. ECM still converts the time but writes no trailing label, since `+0500` would look wrong in a title.

## Per-Group EPG Sources

*New in v1.26.2451734. Requested in [issue 29](https://github.com/PiratesIRC/Dispatcharr-Event-Channel-Managarr-Plugin/issues/29).*

By default every channel this plugin manages shares one dummy EPG source, `ECM Managed
Dummy`, so they all share one timezone, one event duration and one set of title patterns.
That breaks down when groups differ: one provider labels its times in Eastern and another
in Central, college football wants a four hour event and volleyball wants two, and one
group's titles carry a suffix the others do not.

**Per-Group EPG Sources** gives a group its own source. Write one mapping per line in the
setting:

```
NFL Sunday Ticket = ECM - NFL
NCAAF = ECM - NCAAF
SEC+/ACC Extra = ECM - SEC ACC
Big Ten+ = ECM - Big Ten
```

Capitalisation of the group does not have to match. Two groups may point at the same
source. A group you do not list keeps the shared source, so **leaving this blank changes
nothing** and no existing installation is affected.

### The source is yours after the plugin creates it

The plugin creates a listed source and seeds it from your global settings above. **After
that it never writes to that source again.** Its timezone, event duration, title, date and
time patterns, templates, categories and artwork are yours to edit in Dispatcharr's own EPG
source editor, and the plugin will not overwrite them. The shared
source keeps being maintained by the plugin; a mapped source does not.

There is one exception. If the source's time pattern is still an older default of this
plugin that you have not edited, an applied run replaces it with the current default. The
older ones accepted impossible times such as `20:00pm`, and one such channel name could cut
Dispatcharr's guide file short. A pattern you wrote or changed is kept.

Two consequences follow from that:

- The seeded patterns are the US ones. If your global **Channel Name Format** is `SE`, a
  newly created mapped source still starts with the US patterns, so set them yourself. The
  seed is a starting point, not a promise.
- A source that already existed before you mapped it is **adopted, not created**. The
  plugin will route channels onto it, but because it did not create it, it will never move
  channels back off it. Validate Configuration tells you when that has happened.

### Six things that will otherwise look like a bug

1. **Nothing happens unless Manage Dummy EPG is on.** Routing is part of the managed EPG
   pass. With that setting off, a perfect mapping does nothing at all.
2. **A mapped group must also be in scan scope.** If **Channel Groups** above lists any
   groups, a mapped group missing from that list is never scanned, so it routes nothing,
   for ever. Either add it there or clear that field to scan every group. Validate
   Configuration reports this specifically, because a mapping that routes nothing looks
   exactly like a mapping that is working.
3. **Only channels that end a scan visible are moved.** This plugin hides event channels
   that have no event, so at any moment most of a group may be hidden and therefore not
   moved.
4. **Changes take effect on the next applied run, not when you press Save.** Scheduled runs
   read settings from a file that only an action button writes, so after editing the
   mapping press **Validate Configuration** (or Update Schedule, Run Now or Dry Run) or an
   unattended run will keep using the previous mapping.
5. **An M3U refresh can trigger an applied run.** With **Auto-Rescan on M3U Refresh** on,
   source creation and channel moves can happen without you pressing anything.
6. **Clearing the box may not appear to work.** Dispatcharr does not reliably send a field
   you have emptied, and the plugin falls back to the value it has saved rather than
   guessing that you meant to clear it. Validate Configuration prints the mapping the
   plugin actually read, which is how you check.

### Undoing a mapping

Remove the line and run an applied run. Those channels return to the shared source
`ECM Managed Dummy` on the next scan.

Three limits on that:

- **The plugin only takes a channel back off a source it created itself.** A channel you
  had put on your own dummy source is never moved back, which is deliberate: this plugin
  must not rearrange sources it does not own.
- **A channel taken from `DAZN PPV Dummy (GMT)` does not automatically return there.** It
  goes back to the shared source unless its name still matches that source's own pattern,
  in which case the plugin reclaims it on the same run.
- **If the mapping has any error in it, no channel is moved back at all that run.** A
  missing equals sign looks identical to "this group is no longer mapped", so rather than
  risk moving a whole group because of a typo, the plugin does nothing in that direction
  and says so. Fix the error and run again.

### Sources are never deleted

Nothing in this plugin deletes an EPG source, because deleting one also deletes the guide
entries attached to it. A source created from a typo is therefore permanent until you
remove it yourself. To remove one safely: change the mapping and run applied so its
channels move away, confirm nothing is bound to it, then delete it in Dispatcharr's EPG
source editor.

Run **Validate Configuration** after editing the mapping. It reports lines it could not
read, groups that match nothing, groups outside your scan scope, and a source name that
clashes with a non-dummy source, and prints the mapping in use.

## Action Reference

| Action | Style | Description |
| :--- | :--- | :--- |
| **🔎 Validate** | Outline blue | Test and validate all plugin settings before running. |
| **💾 Save Schedule** | Filled green | Save all settings and update/activate the scheduled run times. |
| **👁️ Dry Run** | Outline cyan | Preview which channels would be hidden or shown without making any changes. Pure preview: never creates/modifies the managed dummy EPG source. Runs synchronously; the button's loading spinner covers the busy state and a single notification appears on completion with a compact one-line summary (`Dry run: N channels \| X hide / Y show \| EPG +A/-D \| CSV: <file>`). Full details land in the CSV header and logs. |
| **▶️ Run Now** | Filled green, with confirm | Immediately scan and apply visibility updates based on the current EPG data. Same synchronous + compact-notification behavior as Dry Run. |
| **🧹 Remove EPG from Hidden** | Filled red, with confirm | Delete all EPG data from channels that are currently hidden/disabled in the selected profile(s). Destructive; requires confirmation. |
| **🗑️ Clear CSV Exports** | Filled red, with confirm | Delete all CSV export files created by this plugin to free up disk space. Requires confirmation. |
| **🧼 Cleanup Orphaned Tasks** | Outline orange, with confirm | Remove any orphaned Celery periodic tasks from old plugin versions. Requires confirmation. |
| **Auto-rescan after M3U refresh** | No button | Not something you click. Dispatcharr triggers it after each M3U refresh, and it runs a visibility scan only while **🔄 Auto-rescan after M3U refresh** is enabled in the settings. This is what keeps hidden channels hidden when your M3U account has Auto Channel Sync switched on, since that re-enables every channel in a synced group on each refresh. |
| **🩺 Check Scheduler** | Outline blue | Display scheduler status. Reports this worker's scheduler thread, configured times, the next upcoming run, container-wide last-run history (from shared file), and whether a scan is currently holding the cross-process lock. Because Dispatcharr runs under multiple uwsgi workers and each has its own scheduler thread, pressing the button twice may reach different workers. Coordination is via shared files so each scheduled time fires exactly once regardless. |

On Dispatcharr 0.34 and later, a Dry Run, Run Now or automatic rescan after an M3U refresh that ends with a notice, such as a setting that matched nothing, guides that visible channels kept, or a Placeholder Guide Titles pattern that is not a valid regular expression, is reported as partial: the notification is orange instead of green, and its entry in the run history under Tasks carries a yellow partial badge. The notice text is at the end of the summary line. **🔎 Validate** that finds a problem is reported as partial in the same way.

## File Locations
The plugin's files are listed in [Where Event Channel Managarr keeps its files](../README.md#where-event-channel-managarr-keeps-its-files) in the README. In short, they are in `/data/plugins/_data/event-channel-managarr/`, except the last-run tracker and the scan lock, which sit beside that folder in `/data/plugins/_data/`.

* **Settings Cache**: `/data/plugins/_data/event-channel-managarr/settings.json`
* **Last Run Results**: `/data/plugins/_data/event-channel-managarr/results.json`
* **Last Run Tracker** (scheduled run history, cross-worker safe): `/data/plugins/_data/event-channel-managarr.last_run.json`
* **Scan Lock** (cross-worker mutex): `/data/plugins/_data/event-channel-managarr.scan.lock`
* **Undated-Channel Tracker** (for `[UndatedAge:N]` and `[UndatedEnded]`): `/data/plugins/_data/event-channel-managarr/undated_first_seen.json`. Each entry holds the channel name, the date it was first seen, and the exact moment it was first seen. `[UndatedAge:N]` uses the date; `[UndatedEnded]` uses the moment as well, to reject an event window that closed before the channel existed.
* **Group EPG Source Record** (which dummy EPG sources the plugin created for a group mapping): `/data/plugins/_data/event-channel-managarr/group_sources.json`. This is what allows the plugin to move a channel back off a source later. If it is lost, channels stay where they are and nothing is moved back.
* **Run Ledger**: `/data/plugins/_data/event-channel-managarr/ledger.jsonl` (rotates once to `.jsonl.1` at 5 MB)
* **CSV Exports**: `/data/exports/event_channel_managarr_[dryrun|applied]_YYYYMMDD_HHMMSS.csv`
* **EPG Removal Reports**: `/data/exports/epg_removal_YYYYMMDD_HHMMSS.csv`

### Run Ledger

An append-only record of what applied runs actually **changed**, one JSON line each:

```json
{"ts": "2026-08-22T16:45:00+00:00", "version": "1.26.2341433", "shown": 11, "hidden": 100, "scheduled": true}
```

`shown` and `hidden` are **transition** counts: channels whose visibility actually flipped on that run. They are not the number of channels currently visible or hidden, and not the number processed. The plugin looks at every channel in scope on every scheduled run, so a running total of anything other than transitions would re-count the same channel indefinitely.

A line is written only after the database transaction that applied the changes has committed. **Dry runs never write a line**, and neither does an applied run that found nothing to change, so every line represents real work. A failure to write the ledger is logged as a warning and never fails a scan.

The plugin reads this file only to compute the total sent for the anonymous usage counts (see Anonymous Usage Counts below). Nothing in the plugin displays it, and the **🗑️ Clear CSV Exports** action does not change it.

## CSV Export Format

### Header Lines

Every CSV includes a block of summary header lines (prefixed with `#`) before the column row. After the counts and rule effectiveness, a `Settings:` snapshot records the configuration the scan ran with, so each export is self-describing. The display/scheduler time zone is sourced from Dispatcharr's General Settings → Time Zone and is reported as `timezone (from Dispatcharr)`:

```
# Event Channel Managarr v1.26.1711720 - Applied - 20260620_182324
# Total Channels Processed: 489
# Channels to Hide: 55
# Channels to Show: 0
# Channels Ignored: 0
# Duplicates Hidden: 0
# Managed EPG Attached: 73
# Managed EPG Detached: 0
# Rate Limiting: none
# Rule Effectiveness:
#   NoEventPattern: 20 channels
#   UndatedAge:2: 19 channels
#   EmptyPlaceholder: 13 channels
#   PastDate:0: 2 channels
#   WrongDayOfWeek: 1 channels
# Hide Rules Priority: [InactiveRegex],[BlankName],…
# Settings:
#   timezone (from Dispatcharr): America/Chicago
#   channel_profile_name: …
#   …
#   dummy_epg_event_timezone: America/New_York
#   scheduled_times: 0400,1000,1100,1200
#   enable_scheduled_csv_export: False
```

### Columns

| Column | Description |
| :--- | :--- |
| **channel_id** | Internal Dispatcharr channel ID. |
| **channel_name** | The full name of the channel. |
| **channel_number** | The channel number. |
| **channel_group** | The channel's group name. |
| **current_visibility** | The visibility status before the run (`Visible` or `Hidden`). |
| **action** | The action taken by the plugin (`Show`, `Hide`, `Visible`, `No change`, `Ignored`, `Forced Visible`). |
| **reason** | The reason for the action (e.g., "Event date… is 1 days in the past", "Duplicate channel", "No date in name; first seen …"). |
| **hide_rule** | The specific rule tag that triggered the hide action (e.g., `PastDate:0`, `UndatedAge:2`, `ShortDescription:15`). Rules with a threshold report it here, so `[ShortDescription]` and `[ShortChannelName]` now appear as `ShortDescription:15` and `ShortChannelName:25` rather than bare names. If you group or filter CSV rows by this column, expect that change. A channel hidden because another channel carries the same event now reports `Duplicate` here; it used to leave this column empty, which also made the **Rule Effectiveness** summary at the top of the file print a blank rule name next to the count. |
| **has_epg** | Indicates whether an EPG source is *linked* to the channel (`Yes` or `No`). Note this reflects linkage, not whether that source actually has programmes. Reconciled with this run's attach/detach, so a channel attached this run reads `Yes` and one detached reads `No` (v1.26.1711623). |
| **epg_source** | The name of the EPG source the channel is bound to, or empty when it is bound to none. Added so a reader can see which source a channel landed on when a per-group mapping moved it. (new in v1.26.2451734) |
| **managed_epg_assigned** | `True` if this scan attached the channel to the plugin-managed dummy EPG source, else `False`. |
| **managed_epg_detached** | `True` if this scan detached the channel from the plugin-managed dummy EPG source, else `False`. |

## Client Setup (Jellyfin, Plex, Emby)

Hiding a channel changes what Dispatcharr **serves**. It does not reach into a client that has already imported a channel list, and it only affects the outputs that are scoped to a profile. Most "the plugin isn't hiding anything" reports turn out to be one of the three points below.

### 1. Point the client at the PROFILE's URLs, not the default ones

Open Dispatcharr's **Channels** page, select the profile the plugin manages in the dropdown at the top, and copy the links from there. They look like this, where `Sports` is the profile name:

| Client field | URL to use |
| :--- | :--- |
| Tuner / M3U playlist | `http://<dispatcharr>:<port>/output/m3u/<Profile>` (or the HDHR link, `/hdhr/<Profile>`) |
| Guide / XMLTV provider | `http://<dispatcharr>:<port>/output/epg/<Profile>` |

Both of these exclude channels the plugin has hidden in that profile. The unscoped default URLs do not.

**The single most common mistake is putting the M3U URL into the guide provider field.** An XMLTV parser cannot read an M3U playlist, so the client ends up with no guide data at all and keeps showing whatever channel list it imported previously. The guide URL contains `/output/epg/`, not `/output/m3u/`.

### 2. Refresh the client's guide

Clients cache what they imported. Until the client refreshes, it will keep listing channels Dispatcharr has already stopped serving.

* **Jellyfin**: Dashboard → Scheduled Tasks → **Refresh Guide**. Setting this to run every 1 to 2 hours is reasonable; there is no benefit in going below the plugin's own run frequency.
* **Plex**: DVR settings → refresh the guide.

If hidden channels survive a guide refresh, remove the tuner in the client and add it again, which rebuilds its channel list from scratch.

### 3. A third-party bridge may bypass all of this

The hides exist only in Dispatcharr's own profile-scoped outputs. If a plugin or proxy in front of Dispatcharr (an Xtream-codes bridge, for example) builds its channel list from somewhere else, nothing this plugin does can reach it. Test with the two URLs above directly before assuming the plugin is at fault.

### Checking your work inside Dispatcharr

Dispatcharr's own **TV Guide** page has a profile filter. With it set to **All Profiles** the page deliberately shows every channel, hidden or not, so a correctly hidden channel still appears there. Select the managed profile to see what your clients actually receive.

## Anonymous Usage Counts

The full wording is also in the [README](../README.md#anonymous-usage-counts).

The Visibility Changes and Active Installs badges count every install that leaves
the "Share anonymous usage counts" setting (on by default) ticked and runs at
least one action or scheduled scan. Visibility Changes counts the channels this
plugin switched on or off in applied runs, the same transition count the run
ledger records (see the user guide's Run Ledger section). Dry runs and runs that
change no channel are not counted. An M3U refresh sends nothing unless Auto-rescan after M3U refresh is on.

When an action or a scheduled scan finishes, the plugin sends this plugin's
Visibility Changes total and a random id for this plugin on this install to the
plugin author's counter at plugin-stats.dpas.workers.dev. It sends at most once an hour, or ten minutes after the last successful send when a run has just changed channel visibility. A run that finishes inside that gap is not sent later: the total goes out with the first later action or scheduled scan that is an hour past the last successful send, or with a later run that changes visibility once ten minutes have passed.

The server stores that id with the total and the date of the last report, and
keeps them until this install unticks the setting and the delete succeeds, or
until the plugin author removes them by hand. An install that stops reporting
still counts toward Visibility Changes. The connection shows the server your
public IP address; the server uses it only to limit abuse and does not store it
in its database, though when an install first registers it keeps a salted
one-way hash of it (of its /64 block for IPv6) for up to three days. Cloudflare,
which hosts the server, keeps its own request logs. No names, channels, streams,
URLs, providers or settings are sent. The figures are self-reported by installs
and capped by the server, not verified.

What counts as an active install: an install that sent at least one report in
the last 30 UTC days. A badge changes after the server's hourly recount, which
runs at the start of each UTC hour, and Shields may cache the badge for up to an
hour more, so a new report can take up to about two hours to show.

The setting is the last one in the settings form, in its own section. Unticking
it takes effect when the next action or scheduled scan finishes; the plugin then
asks the server to delete this install's figures. Once the server confirms the
delete, the plugin forgets its id, and ticking the setting again later starts a
new one; if the delete could not reach the server, the plugin keeps the id and
retries. The plugin keeps that id and the timing of its reports in the folder
`usage/event-channel-managarr/` of its data folder (install_id, sent, backoff, disabled,
delete_backoff, lock). To start a new id, untick the setting and let an action run so the server deletes this install's figures; deleting that folder while the setting is ticked leaves the old figures on the server, and the new id then sends the full total again, so the badge counts it twice.
