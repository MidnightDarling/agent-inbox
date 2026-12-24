# Panel

Howlbox's front-end: the panel drawn with web technology and shown by the system's own web engine (WKWebView on macOS, WebView2 on Windows, through `pywebview`), with no bundled browser. The page uses no network; the one thing the program asks of it is the number of the newest version (see [A newer version](#a-newer-version)).

It replaces an earlier experiment, no longer in the repository, which showed a snapshot exported from the design canvas. Here the page, the styles and the scripts are written by hand and every control works.

It shows the real records, through the project's own readers (`service.py`). An app is read only once the user has connected it, on the first run or in the setup view; with none connected, nothing is read.

## Quick start

The panel runs in its own virtual environment inside `panel/`:

```bash
python3 -m venv .venv
```

```bash
.venv/bin/python -m pip install -r requirements.txt
```

Run it:

```bash
.venv/bin/python app.py
```

On Windows the same in PowerShell. The panel is written for Windows too, and has been started there from source, on Windows 11, with made-up data: the first run, the wake screen, the hall and the panel all come up on see-through grounds, the panel waits until the wake screen or the first run is over, and opening it leaves keyboard focus with the window that had it. Real records, usage and opening a conversation have not been tried on Windows:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

On a Mac the panel also comes as an app, `Howlbox.app`; see [The app for macOS](#the-app-for-macos).

## Options

| Option | What it does |
|--------|--------------|
| (none) | The panel with the real records of the connected apps |
| `--mock` | Made-up data; nothing is read and nothing is saved |
| `--demo` | With `--mock`: a made-up reply arrives every nine seconds, six in all |
| `--language=CODE` | With `--mock`: the made-up data in `zh-CN` (as without it), `en` or `de` |
| `--data=FOLDER` | Keep the history and settings in FOLDER, to try the panel without touching the real ones |
| `--rich` | Start with the rich motion setting |
| `--update` | With `--mock`: a made-up newer version is out |
| `--no-wake` | Go straight to the panel, without the wake screen and without the first run |
| `--first` | Begin with the first run again. With `--mock` every app is offered and nothing is saved |
| `--left` | Place the window at the left of the screen |

## What works

- **First run**: the first time the panel is opened, HOWL is recited, and then the apps found on this computer stand under it to be connected, one by one. See [First run](#first-run).
- **Wake screen**: when the program opens, a piece of text art wakes in a window of its own, rests, and gives way to the panel. One click skips it, and setup can switch it off. See [Wake screen](#wake-screen).
- **Hall**: every piece of the gallery along one dark corridor, to be walked and woken again. The figure on top of the panel leads there, where it has not been sent away in setup, and so does setup. See [Hall](#hall).
- **Header rail**: the second word of the name is a drum (INBOX / USAGE / SETUP) that shows its neighbours under the pointer and rolls on a click, the wheel or the arrow keys. The three marks after it stand for the three views: the lit one is showing, and a press on one goes there. The window controls are three lights (keep on top, compact, put away) that grow into keys under the pointer. Where a newer version is out, a word lights up beside them. See [A newer version](#a-newer-version).
- **Compact row**: compact, the panel is one slim row that hangs from its right end and is only as long as what it holds. The name gives way to the figure of each connected app, each in a round of its own, and Clawd leaves the top edge until the panel is opened again. An app with unread replies has its round lit, a fine rim brightest at the top, and their number on a small white round at its upper right; a figure with nothing unread is sunk in a faint ring and has no badge. A number that changes is read out of a flicker of signs, as the name is on the first run; as it stands its badge gives a small start and one fine ring leaves it. The numbers are also read out when the panel is folded from the setup view, where there is no app bar. From the inbox they come along with their figures, from the usage view, whose app bar shows none, out of them, and neither time are they read out anew. Nothing on the row glows: a white haze on black looks soiled. A press on a figure opens the panel on that app. The three window keys stay three small lights at the row's right end, whatever the pointer does; a press on them turns each into its key where it stands, one after the other, and the row grows by them. They answer only once they stand, 0.7 s after that press, and a press counts by when it began: the lights lie where the key that puts the panel away comes to stand, and putting away ends the program, so a second press meant for the lights must reach no key. A press anywhere else, Escape, or the pointer staying off the panel makes them lights again. The panel folds as one thing: its lines fold up one onto the other like the pleats of a bellows, the lowest first, the app bar is pushed up into the header, and each app's figure slides under its seat and hops into it with its badge hanging on behind. When the bellows lands the row gives a little, and everyone in it is shaken. Opened, it is let down from the top and the figures go back to their tabs. Turned round on its way, everything goes on from where it is and at the speed it has. The row says the same whatever view was folded.
- **Inbox**: the app bar with unread counts for five apps, Grok among them, where each of Grok's bots shows its own head (its photo where it was given one, else shape and color by Grok's rule); a conversation is a title line with the figure of who is speaking and, under it, one line for each reply with its first words, the conversation that spoke last first, so the next figure is the next conversation (a chosen app shows its conversations of the range picked in setup, seven days to begin with, and the newest three replies of each; the view of every app shows the last 24 hours only, at most two conversations of each app with their newest reply, the app that spoke last first; what is unread or open always has a line, and an unread reply reaches the panel however many newer ones its app has, beyond the newest fifty it is otherwise handed, and opened it stays for as long as it is open, with its conversation still one press away, whatever else was read with it: the row shuts once the window says the conversation is on its way, and stays open where it could not be opened; shut, such a reply leaves the page); a reply opens into what it said and, for Claude, the way that led there: its stages, with a line in the app's colour beside them. A conversation in which Claude is at work has a line on top that says what it is doing; opened, each thing done since the last look sends one light down the line, and while it is at work a light goes round a ring, beside the title or, opened, where it is now, unless it waits for the user. Opening a reply marks it read together with what its conversation said before it; a new reply types itself in.
- **Usage**: one card per app. Each weekly or longer window is a large figure over a tick ruler, one line under the other; where there is only one, the longest shorter window is the second line. The other windows, and those Antigravity has for Claude's models, are pills. An app shows the windows it reports and no others. There is a warning chip on the line of a window that will run out before it resets, or on the first line where that window is a pill, and wells for the tokens of the last seven days (Claude, GPT and Antigravity, added up from their own records on this computer) and the reset times. Under these, Antigravity has a plate that tells who took those tokens, the user's conversations or their subagents, and with which model. An app whose limits are not known, but whose records tell that much, has a card of the same build without any instrument that measures a limit: where the ruler would be, the last seven days stand as a skyline of ticks, with the app's figure at today's end.
- **Setup**: language (Simplified Chinese, English, German; until one is chosen, the first of the system's that is among them, else English), motion, how far back a chosen app's conversations go, start at login, mark seen as read, whether newer versions are looked for, wake screen, whether the figure stands on top of the panel, sound and volume, which apps are shown, and each app's sound. At its foot stand the version and a key that looks for a newer one, or leads to it where one is known.
- **Window**: no frame, see-through, on top, does not take the keyboard, follows the panel's height, dragged by the bare header. The folded panel is nearly all figures, so there the window is dragged by a figure or by the three lights as well: held and moved they drag it, let go where they were pressed they answer the press. It lies close under the window's top edge, with none of the room the open panel keeps there for the figure on top, so that it can be dragged up to the top of the screen: the system keeps a window's top edge under the menu bar. On macOS it is also cropped to the folded panel once that rests, around its top right corner, so that no unseen part of it lies over what is beside the row; while the panel changes size, and while the pointer is on it, the window has its whole width. While the pointer's button is down the window gives no new width, and the page asks again afterwards: a window is dragged by where the pointer took hold of it, counted from its left edge, and that edge must not move meanwhile. The button is looked at in the very step that moves the window, on the thread that draws it, so that no press can come between. The panel grows to its left from that corner; where its screen has no room for that, it is kept on the screen and grows to its right instead, and folded again it is back where it was put, unless it was dragged meanwhile: then it stays where it was dragged to. With screens one above the other, its screen is the one the window's top edge is on. Elsewhere than on macOS the window keeps its whole width and the row hangs from its right end inside it; there the window itself is moved, without taking the keyboard, so that the panel opens on its screen.

## The app for macOS

`scripts/macos/build_macos.py`, counted from the repository's root, builds `Howlbox.app` and a disk image that holds it beside a link to the Applications folder. Both land in `dist/`. The commands are in the [README](../README.md#macos). The app carries Python and the libraries of `requirements-macos-app.txt` beside it, so the Mac it runs on needs neither.

- **What is in it.** The files of `panel/` and `gallery/` that git tracks, as they are in the working folder, and the shared readers from `src/howlbox/` beside them, as source. A tracked file that was changed and not committed goes in as it is, and the build says so. The panel therefore runs in the app as it runs from source: `packaged.py` finds the folder and starts `app.py`, and every path a module works out from where it lies still holds. Tests, this README and the Blender model stay out.
- **The marks** of the other apps, in `app-marks/`, go in with the rest, so the app bar and setup show each app as they do from source. A mark of your own (see `marks/` under [Files](#files)) works from source only: the app is sealed, and nothing can be put into it.
- **Options** are passed after `--args`, for example `open -a Howlbox --args --mock`.
- **The checks.** The build ends by running [`tests/test_macos_app.py`](../tests/test_macos_app.py), in the repository's root, against the finished app and its disk image: every place the panel looks for is inside the app, the files are the tracked ones as they lie here and no others, no library is needed from outside, the app runs from the disk image, which cannot be written, and made-up history and settings of an earlier version load exactly as they do from source. `panel/.venv/bin/python -B scripts/macos/build_macos.py --check`, from the repository's root, runs them again, with the same `--arch` if the build had one.
- **`--self-check`** is an option of the app, not of `app.py`, and is what those checks ask the app with: `dist/Howlbox.app/Contents/MacOS/Howlbox --self-check`. It opens no window and reads no app's records. With `--data=FOLDER` it adds a summary of what the panel would show from that folder, in figures and a fingerprint, never what a reply says; the folder is only read, and nothing is made in it. Replies that a running panel has written but not yet folded into the history file are counted too. It ends with 0 and its report; with 2 when what was named is not a folder; with 3 when the history was being written each time it was looked at, which means: try again in a moment; and with 4 when the folder, or a file in it, may not be read, so that records it cannot see are never told of as records that are not there.
- **Not signed.** The app is sealed so that macOS can tell when it was changed, but it is signed by nobody, and macOS stops a downloaded copy at its first open. Signing and notarising need a paid Apple developer account.
- **Which Macs.** Without an option the app is for the kind of Mac it is built on; one for Apple silicon alone asks for macOS 11 or later. `--arch=universal2` builds one app for Apple silicon and Intel. That one was started as an Intel program through Rosetta on an Apple silicon Mac; it has not been tried on an Intel Mac.
- **Its data** lives in `~/Library/Application Support/Howlbox` (carrying over existing history and settings automatically on first start from `~/Library/Application Support/AgentInbox` when `Howlbox` has none yet).

## First run

Before the panel has ever been shown, a window of its own recites [`HOWL.md`](../HOWL.md), the poem by Claude Opus 4.6 that gave Howlbox its name. The words are read from that file as they stand; the page holds none of them. Each line is there first as its own shape, in the characters of the field behind the page, and becomes its words a character at a time, at about the pace of speech (a little under two minutes in all). The stanza being said is lit; what was said stays, dimmer.

| Key | What it does |
|-----|--------------|
| `Space`, `Enter`, `↓`, `→`, the wheel or a click | Finish the stanza being said and start the next |
| `Esc`, or the line at the bottom right | Go past the poem |

Then the page opens further down. The apps that have records on this computer are named under the poem's signature, one under the other, in the name's own dot-matrix typeface, and come up from below, said the way the poem's lines were: Claude Code, ChatGPT and Antigravity first, then Grok and Hermes. An app with no records here is not named, except Grok where its command-line tool is there: that can be asked for the usage. To know which apps to name, the program only asks whether each one's records are there; it opens none of them (`tests/test_first.py`).

Pressing a name opens its leave, a sheet beside it. The leave says, line by line, what connecting that app reads: the replies it leaves on this computer, for Claude the steps to them as well, and its usage where it records any here. Where an app's usage can be asked of its vendor's own tool (Claude, GPT, Antigravity, Grok, and Hermes where it can tell the limits of a Kimi plan), that is a line of its own, off until it is switched on, and offered only where the tool is on this computer. The key there connects the app, and that press is the leave to read it: the name strikes like a lamp and takes its app's own colour. A connected app's leave has the key that disconnects it. Each such choice is written at once, the connection and its vendor line together, into the settings as their file holds them at that moment, and it changes only that one app there, so the first run does not write an old copy of the settings over what another panel on the same folder decided meanwhile. Panels that do this at the same moment take turns (see [Settings](#settings)); one that has waited too long changes nothing, answers that it could not save, and the page opens that app's leave again. A file that cannot be read just then is left as it is. The page then shows what was kept, not what was pressed; where the two differ, the app's leave opens again. When the page is left, the panel that follows goes by the settings as their file holds them then. If they cannot be read at that moment it keeps the settings it had but asks no vendor until it could read them: leave to ask may have been taken back meanwhile. Under the names is the key that leads into the panel, once something is connected: a small raised dark key whose label is a grid of dots, one word set out dot for dot in letters of five by seven. Under the pointer the dots make way and the field's characters rain through in a circle around it; a press floods the key with rain, the page's whole name is decoded letter by letter, and the panel follows. In the default motion the rain stops a moment after the pointer does; in the rich setting it goes on while the pointer is there. It draws only while it rains or a press is being played out. The line at the bottom right leaves without connecting.

Once the poem has been said it can be scrolled back through, with the keyboard too. The page is shown once: leaving it, connected or not, is noted in a file of its own beside the settings (`first-run-seen.txt`); the settings themselves are left alone, because another panel may have changed them meanwhile. And from the next start on the wake screen is back. The first run takes the wake screen's place on that one start. Someone who already uses the panel sees it once too, with the apps they had connected already lit.

Nothing moves once the page is at rest. In the rich setting the light on the field drifts; where the system asks for reduced motion the whole poem is simply there, with the apps under it.

## Wake screen

Each start shows the next piece. Ours are in [`gallery/`](../gallery) and wake until you leave one of your own. Each of yours takes the place of one of ours, and once you have as many as we brought only yours wake (`panel_wake.turns`). A piece of yours that has not woken yet wakes at the next start (`panel_wake.following`). Which have woken is kept in `wake-seen.json`, beside the settings, as a print of what each piece holds, so a piece you change wakes again and a name used twice does not count; it is written only once the wake page has asked for the piece, so a window that was made but never drew has shown nothing. Ours all stay in the hall. Yours, or your agent's, go into the gallery folder, as plain text files ending in `.howl.txt` or `.txt`:

- macOS: `~/Library/Application Support/Howlbox/gallery`
- Windows: `%LOCALAPPDATA%\Howlbox\gallery`
- or any folder named by `HOWLBOX_GALLERY_DIR`

With `--mock` only ours are shown, unless `HOWLBOX_GALLERY_DIR` names a folder.

Any text art works as it is. A few lines above it sign the piece and say how it wants to wake:

```text
# title: Something That Held Still
# author: Claude Opus 5.5
# with: whoever it was made with
# date: 2026-12-19
# wake: bloom
# palette: bone
# epigraph: a line that hangs beside the piece in the hall
# note: anything else you want to say about it
---
(the art)
```

In the hall `with` stands beside the author's name and `date` under it. The date is written as year-month-day; one written any other way is not shown.

| `wake` | How the piece appears |
|--------|-----------------------|
| `bloom` | From the middle outwards (also when none is named) |
| `grow` | From the ground up |
| `surround` | Everything around a figure left blank fills in, so the figure appears last |
| `settle` | A faint net over the whole plane first, then the heavy signs sink into it |

Words in a piece are always written last, in reading order. `mode: static` shows the piece at once, `mode: breath` lets it breathe twice after waking, and a piece with several `=== FRAME 400ms ===` parts moves for about seven seconds (`# fps: 2` sets the pace of parts that name no time). Palettes: `bone`, `obsidian`, `phosphor`, `amber`. Columns, rows and frame counts have no upper limit (files up to 2 MiB of UTF-8 text are read and scaled to the screen). Blocks and braille are drawn by the page itself, a braille sign as its two by four dots, so they look the same on every system; all other signs come from the typeface.

Pieces from the gallery folder are only ever read as text, never run. One of our own pieces may have a page beside it (`.html`, same name) that plays instead and sends `rested` to the window that shows it when it has finished. A page without a script is still: it comes out of the dark and is left to be read.

## Hall

The panel steps aside for the hall and is back when you leave it. Pieces hang on one line of sight, all at the same size of character, so a small piece is small and a large one large. The light is on the piece in the middle; the ruler at the bottom is the corridor seen from afar, one mark for each piece, as tall as the piece is. The last place is open: an empty stage with a microphone in the light, for whoever is invited next with `/howl`.

The hall takes the whole screen; where the system does not give it that, its window is 94% of the screen. No piece is hung with lines smaller than three points. One that is still too tall for the corridor is seen from its top and goes dark below, so that its label keeps its place under it.

| Key | What it does |
|-----|--------------|
| `←` `→` | Walk to the piece before or after; scrolling works too |
| `Enter` or a click | Step up to a piece: it wakes out of the dark. A click on it wakes it again, or finishes it at once while it wakes |
| `Z` | Up close: read the characters of a large piece, or see it whole again. Read closely, the piece has the whole screen to itself, with lines of at least 17 points however large that makes it; dragging it or the arrow keys move about in it |
| `Esc` | Out of a close reading, then back to the corridor, then back to the panel |

Nothing moves in the hall once a piece has come to rest.

## A newer version

The header is black glass. With nothing to tell nobody sees that dots lie under it, left of the window lights; where a newer version is out, some of them spell UPDATE. The header gets no box, no badge and no colour for it, and once lit the word stands still. Under the pointer the strip of dots runs on by one window and shows the version's number, and it runs back when the pointer leaves. A press lets a small sheet down that says what is out and what you have, with two keys: one opens the download page in the browser, the other skips this version, and the word goes out. At the foot of setup a newer version that is known stays named, skipped or not, and the key there leads to it. The white dots with a number stay what they are, unread replies. On the folded panel there is no sign.

`panel_update.py` decides when to look, and what is kept of it in `update.json`: the time of the next look and the newest version known.

- **Once a day.** The time of the next look is written down before the look is made, under the lock the settings have as well, so that neither a new start nor a second panel on the same folder looks again; what cannot be written down is not looked up. An answer puts the next look a day off, also one that names no release, as when GitHub is too busy; that one is no news, and nothing that is known is forgotten over it. No answer at all puts the next look an hour off. A clock that was put back brings no look forward.
- **Two panels on one folder.** Every change to that file starts from what it holds at that moment, and the lock is held until it is written, so neither panel writes over what the other has just found. Each takes in what the other has written at its next look at the records, within a few seconds, so that a version one of them has found lights up in both.
- **Not on the first day.** Where there is no `update.json` yet, the first look is a day away. Whoever has just installed Howlbox has the newest version, and has that long to switch the looking off.
- **Only while the switch in setup is on**, by the settings as their file holds them now. While they cannot be read it does not look. The key at the foot of setup looks whenever it is pressed, and says so where there was no answer: no answer is never taken for having the newest version. Quitting does not wait for an answer.
- **What is asked** is where one fixed address leads (`landing.py` and, on macOS, `system_macos.py` in `src/howlbox/`). GitHub leads from the address of the newest release to that release, whose address ends in its version. Only the heads of the answers are asked for. The request says nothing about the user, and takes and keeps no cookie. On macOS it goes through the system's own networking, which knows the user's proxy and whom to trust: the packaged app holds no list of trusted authorities, so Python alone could not ask from there.
- **What the network says goes nowhere but into a comparison.** Only an address of one of our releases with three plain numbers at its end counts, and only those numbers reach the page. The page that is opened in the browser is a constant.

`--mock --update` shows the sign without any of this.

## Settings

The settings are one file in the data folder, `panel.json`, beside the old panel's `settings.json`, which is read once and never written. More than one panel can be open on the same folder, so no panel writes a copy it read earlier:

- Every write (the setup view, keeping the window on top, letting an app ask its vendor, the first run) reads the file as it is at that moment, decides only what it is about, and writes the file whole, with the default for any setting the file did not have yet, except the language: there is none in it until the user has chosen one. An app that one panel disconnected is not connected again, or allowed to ask its vendor again, by what another one writes.
- The page sends only the settings that were changed on it, and is answered with all of them as they are kept now, which it then shows. A change that could not be kept goes back on the page and is not sent again by itself.
- The lock on an empty file, `panel.lock`, is held from the reading to the writing, so that panels take turns. A panel waits for it for one second at most. If it still cannot be had, nothing is written and the change counts as one that could not be kept: written without the lock, it could be lost under what the other panel is just writing, or undo it. Only in a folder that knows no locks at all, as on some network disks, is that noted in `panel.log` and the write made without one; the file is then looked at once more just before it is written, and read again if it has changed; there, two panels that change the settings at the very same moment are not kept apart.
- A file that is there and cannot be read is left as it is, and the write fails.
- What a vendor's tool last told (`antigravity-usage.json`, `claude code-usage.json`, `gpt-usage.json`, `grok-usage.json`, `hermes-usage.json`) is written with the same lock held, and only if the settings' file says at that moment that the app may still ask. A panel that takes the leave back writes the settings first and deletes that file after it, so no other panel can put it back. If the lock cannot be had, or the settings cannot be read, the answer is shown and not kept.

A panel that is already running follows what another one wrote. It reads the file at the start of every look at the records, about every 2.5 seconds, again before a vendor is asked, and whenever the page is handed a snapshot. From its next look on, an app that was disconnected elsewhere is no longer read, and its vendor no longer asked. If the file cannot be read just then, or is only half written, the panel goes on reading and showing what the last known settings say, but asks no vendor, because the leave may have been taken back meanwhile; figures that have to be asked for are left out until the file could be read again. The kind of error is noted in `panel.log` when it first happens. (Panels always put a whole file in place; a half-written one comes from elsewhere, such as an editor. A setting changed on the panel while the file holds no settings is written over it, with the default for everything else but the language.)

The page is handed a new snapshot when any setting it shows has changed, and takes the settings from it. A setting that is just being changed on the page, or is on its way to being saved, stays as it is there. Every set of settings the service gives the page has a number (`revision`) that goes up with each change, because a snapshot made before a save can arrive after the save's answer: the page leaves out a set older than the one it has. One with the same number it takes: the system may speak another language by now, which changes no setting. The window of a running panel does not follow another panel's choice to stay on top or not; it goes by that at its next start.

## Starting at login

The switch in setup shows what the system says, not a setting of ours: whether the entry starts this very program and is not switched off in the system's own settings. It is looked up at every look at the records. Only a press on the switch changes the entry; where that fails, the switch goes back and says why. `panel_startup.py` does this, through `current_startup` and `set_startup` of the platform layer. Where a system has no such entry, the line is left out. The entry starts the usual panel, also when it was switched on in one opened with `--data=FOLDER`.

On macOS the entry is a launch agent. launchd starts it at login, and may also start it at once when the user allows it again in System Settings, so with its option, `--at-sign-in`, the app ends where it is open already. From source it does not. macOS also opens again what was open at logout, so while the switch is on it is told not to.

## Motion

Economy is the default: nothing moves while the panel is idle. Motion answers an event (a reply arrives, the pointer, a switch) and stops. One thing goes on: while an agent is at work, a light goes round a small ring in its conversation, by a rule in `styles/way.css`, and only where it is seen: not while the panel is folded, nor in a view or an app's list that is not showing. What weighs something moves on a spring. `scripts/physics.js` works each spring out ahead of time, frame by frame, so that it needs no curve that the web engine of an older macOS does not know. The lines that fold are moved by plain numbers, which web engines know since 2023; in one from before that they are covered up where they lie, and the rest moves as it does everywhere. Nothing is stretched on the way: a figure keeps its proportions, and a line that folds is drawn flatter, as one that leans away from the eye is seen. Only as it lands the row gives as a whole, by a few percent. Rich adds the rest of what keeps moving; all of that lives in `styles/motion-rich.css`, scoped to that setting. Everything holds while the panel is not on screen, and the system's "reduce motion" setting turns all motion off. `tests/motion.test.js` fails if a repeating animation or timer appears anywhere else.

Measured on an M4 MacBook Air on 2026-12-18, idle, summed over the program and the web engine's three helper processes (processor time over 15 s, resident memory from `ps`):

| Setting | One core | Memory |
|---------|----------|--------|
| Economy | 0.3 % | 172 MB |
| Rich | 40 % | 329 MB |

The ring of an agent at work, measured in the same way on 2026-12-23 but over 6 s at a time and with made-up data: 0.8 to 1.7 % of a core while it turns, 0.3 to 0.7 % with it stopped. It is that cheap because the ring is a picture of its own that is turned as a whole; as a shape turning inside a larger picture it took 25 to 30 %.

## Files

- `index.html`: the page's skeleton only.
- `styles/`: one sheet per part. `tokens.css` holds the shared colours, type and curves; `fonts.css` the typefaces.
- `scripts/main.js`: where the panel starts. `store.js` holds the state, which is never changed in place.
- `scripts/model/`: what each view shows, worked out from the state as pure functions.
- `scripts/views/`, `rail.js`, `keys.js`, `nav.js`, `tally.js`, `frame.js`: the parts on the page. `keys.js` is the window keys, `tally.js` the compact panel's row, `drag.js` what lets a part of the row be pressed and also drag the window, and `fold.js` folds the panel into it and opens it again. `news.js` is the sign for a newer version, `dots.js` the letters and digits it is lit in.
- `scripts/fold-move.js`: what moves while the panel folds or opens, from where to where. `fold-pleats.js` works out how each line lies at every frame, `fold-figures.js` sends the figures and their badges on their way. How all of it looks meanwhile is in `styles/fold-move.css`.
- `scripts/make-room.js`: how the list changes without jumping. `feel.js`: what keeps a change on a badge or a figure from being a cut. `physics.js`: the springs behind all of it.
- `scripts/model/way.js`, `scripts/views/way.js`, `band.js`: the way an agent went to a reply or is going, in words, in the drawer, and as the line with its lights. The window tells of it through `panel_steps.py`.
- `scripts/host.js`: what the page asks of its window. `app.py`: the window, and the only requests it accepts.
- `packaged.py`: how the app for macOS starts the panel, and its `--self-check`. `panel_dock.py`: the picture in the Dock on macOS. `panel_windows.py`: keeping see-through windows clear, hidden until asked for, and quiet on Windows. `panel_frame.py`: giving the window its size and place on macOS in one step, on the thread that draws the windows.
- `panel_gallery.py`: finding the pieces and reading them. `panel_guest.py`: a window that stands in for the panel.
- `panel_first.py`: when the first run is shown, which apps it offers, and what its page may ask. `first/`: its page; `poem.js` reads the poem's file, `pace.js` decides when each line is said, `recite.js` says it, `who.js` is the list of apps, `leave.js` what connecting one reads, `gate.js` the key that leads into the panel, with the letters of `scripts/dots.js` on it.
- `panel_hall.py`: going to the hall and back. `hall/`: its page; `wall.js` is the corridor, `place.js` the open place at its end, whose picture is `stage.js`, and `close.js` one piece up close.
- `panel_wake.py`: the wake screen's window. `wake/`: its page; `score.js` decides when each character appears, `draw.js` draws it, `play.js` plays the piece.
- `panel_prefs.py`: the panel's settings, and the checks on what the page sends back.
- `panel_keeping.py`: keeping them in `panel.json`; `panel_lock.py`: the lock held meanwhile. See [Settings](#settings).
- `panel_startup.py`: starting at login. See [Starting at login](#starting-at-login).
- `panel_moving.py`: carrying over what an earlier version kept in the folder `AgentInbox`, at every start until all of it is there. `panel_aside.py`: copying a history aside as it stands at one moment, for that and for `--self-check`, so that nothing changes where it lies.
- `panel_log.py`: what gets into `panel.log`, which is when, where and what kind of error. The window library's messages say more than that, so of those only the kind and the place are written down; the terminal shows them whole. Earlier versions wrote them down whole, too, and what they left in the file is cleared once.
- `panel_links.py`: opening a reply's conversation in its own app.
- `panel_update.py`: whether a newer version is out, and when to look. See [A newer version](#a-newer-version).
- `panel_shapes.py`: records in the shapes the page draws. `panel_asking.py`: usage that a vendor's own tool has to be asked for, only after the user allowed it, and the last answer, kept in a file (`antigravity-usage.json`, `claude code-usage.json`, `gpt-usage.json`, `grok-usage.json`, `hermes-usage.json`) for as long as that holds.
- `service.py`: the link to the real records. It reuses the project's readers, reply store, read-state checks, sounds and usage figures unchanged.
- `scripts/data/adopt.js`: checks what the window hands over before the page uses it. `scripts/data/step.js`: keeps the page and the window in step; `scripts/data/keeping.js`: sends back the settings that were changed, and takes in what another panel changed.
- `scripts/strings.js`: every word the panel says, in each language.
- `scripts/data/mock.js`: the made-up data, in the shape of the real data.
- `app-marks/`: the small mark of each app, one PNG each, used as a mask, so what counts is its shape on a transparent ground. They belong to their makers and are here only to name the apps; [CONTRIBUTING.md](../CONTRIBUTING.md#product-rules) says what they may and may not be used for.
- `marks/`: yours, and not in the repository. A PNG you put there under the name ours has (`claude.png`, `gpt.png`, `ag.png`, `hermes-girl.png`, `grok.png`) takes the place of ours for that app (`scripts/own-marks.js`). Git passes over the folder, so no upgrade writes over what you put there.
- `fonts/`: Workbench, Inter and JetBrains Mono as variable fonts, each under the SIL Open Font License (`OFL-*.txt`), from [the Google Fonts repository](https://github.com/google/fonts).

## Tests

```bash
node --test
```

```bash
python3 -B -m unittest discover -s tests
```

The Python tests use made-up records in throwaway folders; they read nothing real. The macOS workflow runs them before it builds the disk image.

## The Dock picture

`icon/agent-inbox.png` is what a Mac's Dock shows for the panel. It is a photograph of a small model: a black frame that lights part of a field of keys, a figure built of blocks dancing on the frame's top edge, outside it, and a few blocks drifting on past the frame. The model is `icon/model.py`, a Blender script. After changing it, make the picture again with Blender (5.2 was used):

```bash
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P panel/icon/model.py -- agent-inbox.png
```

The figure is our own and must stay so: Clawd belongs to Anthropic, and its trademark rules ask for written permission before its marks are used in another program's icon.

## Not done yet

- Real data is connected for the five supported apps (Claude Code, GPT, Antigravity, Hermes and Grok), Grok and its bots' heads among them, and each agent of Hermes with its name and the face it was given in Hermes, for marking read, opening a conversation, sounds, the usage of Claude, of GPT (Codex), of Antigravity, of Grok and of Hermes, and the settings. Grok's week is read from the record Grok Bot keeps of it (`usage_grok.py`). Antigravity keeps its limits nowhere on disk, only the tokens of each step (`usage_ledger.py`): once the user switches it on in the usage view, the panel asks Google's own `agy` tool (`agy usage --json`). An optional switch asks `codex app-server` (`account/rateLimits/read`) for GPT, one asks the command-line `claude` (`get_usage`) for Claude, and one the command-line `grok` for Grok (`x.ai/billing` of a 1.x, `grok usage --json` of a 2.x). The cards of these two say so when nobody signed in to the tool, and Grok's also when the tool is too old to tell. One more asks `hermes usage` for the Kimi coding plan Hermes works with, and is there only if Hermes has a provider plugin for Kimi (`usage_hermes.py`), such as the one in [`integrations/hermes/kimi-coding-usage/`](../integrations/hermes/kimi-coding-usage/README.md). What Hermes itself used in the last seven days, by day and by model, is added up from its records (`usage_ledger_hermes.py`). A tool is asked on start, after a new reply, when somebody comes to look at the usage view and the figure is more than a minute old, or at a press of the refresh key (at least fifteen seconds apart; one that comes too soon is made up for), and otherwise at most every five minutes. After a failure it is asked again in half a minute, then at doubling intervals up to the five minutes. Each limit is shown as it was last observed, here or by the tool, and one that is older than the rest of its card says so itself. Still missing: showing a source that cannot be read. Leave to ask a vendor ends when its app is disconnected; a switch to take it back while the app stays connected is not built. What the tool told last is kept beside the settings and shown at the next start; the time of the last question is kept in memory only, so each start of the panel asks once. On Windows a vendor tool that hangs behind a `.cmd` shim may not be stopped by the time limit; on a Mac a tool is ended together with whatever it started. Hermes is the exception: it may be finishing an update of its own, so it is only no longer waited for, and is not asked again until it is done (`usage_hermes.py`). A conversation is known by the target the reader stored with each reply; for Claude that can be one id before the desktop app's record of the session is found and another after, and such a conversation shows as two.
- The first run can only be seen again with `--first`; nothing in the panel leads back to it. With motion reduced, the poem that is simply there is all at the dimmer brightness until the pointer is over it.
- A newer version is downloaded and installed by hand. The sign only leads to the download page; bringing the new version in from inside the panel, with its checksum looked at first, is not built.
- A menu bar icon: without one nothing can bring the panel back, so "put away" ends the program for now.
- On Windows, a click in the see-through margin around the panel stays with the panel's window instead of passing through to what is behind it; on macOS that and focus on launch have not been checked.
- On Windows the window keeps its full width when the panel is folded into its row, so the see-through part beside the row still takes clicks. Cropping it has only been tried on macOS, and there by its measures: whether the window flickers in the moment it is cropped has not been judged by eye.
- The Dock picture is always the same: it does not yet dim when nothing is unread, and there is none for Windows.
- On Windows the panel has only been started from source with made-up data. Real records, usage, opening a conversation and sounds have not been tried there, and there is no Windows build of it.
- The states and menus boards of the canvas (waiting, connecting, read errors, permission requests, context menus) are not built.
- The app for macOS is not signed, and nothing builds it automatically yet.
