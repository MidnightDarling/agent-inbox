# Panel

Agent Inbox's own front-end: the panel drawn with web technology and shown by the system's own web engine (WKWebView on macOS, WebView2 on Windows, through `pywebview`), with no bundled browser and no network use.

It replaces an earlier experiment, no longer in the repository, which showed a snapshot exported from the design canvas. Here the page, the styles and the scripts are written by hand and every control works.

It shows the real records, through the project's own readers (`service.py`). An app is read only once it is ticked in the setup view; with none ticked, nothing is read.

## Quick start

The panel has its own environment, separate from the project's.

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

On Windows the same in PowerShell. The panel is written for Windows too, but has not been tried there yet:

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
| `--demo` | With `--mock`: a made-up reply arrives every nine seconds, seven in all |
| `--data=FOLDER` | Keep the history and settings in FOLDER, to try the panel without touching the real ones |
| `--rich` | Start with the rich motion setting |
| `--no-wake` | Go straight to the panel, without the wake screen |
| `--left` | Place the window at the left of the screen |

## What works

- **Wake screen**: when the program opens, a piece of text art wakes in a window of its own, rests, and gives way to the panel. One click skips it, and setup can switch it off. See [Wake screen](#wake-screen).
- **Hall**: every piece of the gallery along one dark corridor, to be walked and woken again. The figure on top of the panel leads there, and so does setup. See [Hall](#hall).
- **Header rail**: the second word of the name is a drum (INBOX / USAGE / SETUP) that shows its neighbours under the pointer and rolls on a click, the wheel or the arrow keys. The window controls are three lights (keep on top, compact, put away) that grow into keys under the pointer.
- **Inbox**: the app bar with unread counts for seven apps, Grok among them, where each of Grok's bots shows its own head (shape and color by Grok's rule, drawn as in the existing panel); a conversation is a title line with the figure of who is speaking and, under it, one line for each reply with its first words, the conversation that spoke last first, so the next figure is the next conversation (a chosen app shows the newest three replies of each, the view of every app only the newest; what is unread or open always has a line); a reply opens into the steps the agent took and what it said, and opening it marks it read together with what its conversation said before it; a new reply types itself in.
- **Usage**: one card per app with the first window as a large figure over a tick ruler, the other windows as pills, a warning chip when a window will run out before it resets, and wells for this week and the reset times.
- **Setup**: language (Simplified Chinese, English, German), motion, start at login, mark seen as read, wake screen, sound and volume, which apps are shown, and each app's sound.
- **Window**: no frame, see-through, on top, does not take the keyboard, follows the panel's height, dragged by the bare header.

## The app for macOS

`build_macos.py`, in the repository's root, builds `Howlbox.app` and a disk image that holds it beside a link to the Applications folder. Both land in `dist/`. The commands are in the [README](../README.md#macos). The app carries Python and the libraries of `requirements-macos-app.txt`, so the Mac it runs on needs neither.

- **What is in it.** The files of `panel/` and `gallery/` that git tracks, as they are in the working folder, and the shared readers from the root beside them, as source. A tracked file that was changed and not committed goes in as it is, and the build says so. The panel therefore runs in the app as it runs from source: `packaged.py` finds the folder and starts `app.py`, and every path a module works out from where it lies still holds. Tests, this README and the Blender model stay out.
- **The marks** of the other apps, in `app-marks/`, go in with the rest, so the app bar and setup show each app as they do from source. A mark of your own (see `marks/` under [Files](#files)) works from source only: the app is sealed, and nothing can be put into it.
- **Options** are passed after `--args`, for example `open -a Howlbox --args --mock`.
- **The checks.** The build ends by running `test_macos_app.py` against the finished app and its disk image: every place the panel looks for is inside the app, the files are the tracked ones as they lie here and no others, no library is needed from outside, the app runs from the disk image, which cannot be written, and made-up history and settings of an earlier version load exactly as they do from source. `panel/.venv/bin/python -B build_macos.py --check` runs them again, with the same `--arch` if the build had one.
- **`--self-check`** is an option of the app, not of `app.py`, and is what those checks ask the app with: `dist/Howlbox.app/Contents/MacOS/Howlbox --self-check`. It opens no window and reads no app's records. With `--data=FOLDER` it adds a summary of what the panel would show from that folder, in figures and a fingerprint, never what a reply says; the folder is only read, and nothing is made in it.
- **Not signed.** The app is sealed so that macOS can tell when it was changed, but it is signed by nobody, and macOS stops a downloaded copy at its first open. Signing and notarising need a paid Apple developer account.
- **Which Macs.** Without an option the app is for the kind of Mac it is built on; one for Apple silicon alone asks for macOS 11 or later. `--arch=universal2` builds one app for Apple silicon and Intel. That one was started as an Intel program through Rosetta on an Apple silicon Mac; it has not been tried on an Intel Mac.
- **Its data** is where the panel's data has always been, `~/Library/Application Support/AgentInbox`.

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
# wake: bloom
# palette: bone
# epigraph: a line that hangs beside the piece in the hall
# note: anything else you want to say about it
---
(the art)
```

| `wake` | How the piece appears |
|--------|-----------------------|
| `bloom` | From the middle outwards (also when none is named) |
| `grow` | From the ground up |
| `surround` | Everything around a figure left blank fills in, so the figure appears last |
| `settle` | A faint net over the whole plane first, then the heavy signs sink into it |

Words in a piece are always written last, in reading order. `mode: static` shows the piece at once, `mode: breath` lets it breathe twice after waking, and a piece with several `=== FRAME 400ms ===` parts moves for about seven seconds (`# fps: 2` sets the pace of parts that name no time). Palettes: `bone`, `obsidian`, `phosphor`, `amber`. Columns, rows and frame counts have no upper limit (files up to 2 MiB of UTF-8 text are read and scaled to the screen).

Pieces from the gallery folder are only ever read as text, never run. One of our own pieces may have a page beside it (`.html`, same name) that plays instead and sends `rested` to the window that shows it when it has finished. A page without a script is still: it comes out of the dark and is left to be read.

## Hall

The panel steps aside for the hall and is back when you leave it. Pieces hang on one line of sight, all at the same size of character, so a small piece is small and a large one large. The light is on the piece in the middle; the ruler at the bottom is the corridor seen from afar, one mark for each piece, as tall as the piece is.

| Key | What it does |
|-----|--------------|
| `←` `→` | Walk to the piece before or after; scrolling works too |
| `Enter` or a click | Step up to a piece: it wakes out of the dark. A click on it wakes it again, or finishes it at once while it wakes |
| `Z` | Up close: read the characters of a large piece, where the arrow keys move about in it, or see it whole |
| `Esc` | Back to the corridor, then back to the panel |

Nothing moves in the hall once a piece has come to rest.

## Motion

Economy is the default: nothing moves while the panel is idle. Motion answers an event (a reply arrives, the pointer, a switch) and stops. Rich adds what keeps moving; all of it lives in `styles/motion-rich.css`, scoped to that setting. Everything holds while the panel is not on screen, and the system's "reduce motion" setting turns all motion off. `tests/motion.test.js` fails if a repeating animation or timer appears anywhere else.

Measured on an M4 MacBook Air on 2026-12-18, idle, summed over the program and the web engine's three helper processes (processor time over 15 s, resident memory from `ps`):

| Setting | One core | Memory |
|---------|----------|--------|
| Economy | 0.3 % | 172 MB |
| Rich | 40 % | 329 MB |

The existing Qt panel uses about 61 MB.

## Files

- `index.html`: the page's skeleton only.
- `styles/`: one sheet per part. `tokens.css` holds the shared colours, type and curves; `fonts.css` the typefaces.
- `scripts/main.js`: where the panel starts. `store.js` holds the state, which is never changed in place.
- `scripts/model/`: what each view shows, worked out from the state as pure functions.
- `scripts/views/`, `rail.js`, `nav.js`, `frame.js`: the parts on the page.
- `scripts/host.js`: what the page asks of its window. `app.py`: the window, and the only requests it accepts.
- `packaged.py`: how the app for macOS starts the panel, and its `--self-check`.
- `panel_gallery.py`: finding the pieces and reading them. `panel_guest.py`: a window that stands in for the panel.
- `panel_hall.py`: going to the hall and back. `hall/`: its page; `wall.js` is the corridor, `close.js` one piece up close.
- `panel_wake.py`: the wake screen's window. `wake/`: its page; `score.js` decides when each character appears, `draw.js` draws it, `play.js` plays the piece.
- `panel_prefs.py`: the panel's settings, and the checks on what the page sends back.
- `panel_links.py`: opening a reply's conversation in its own app.
- `panel_shapes.py`: records in the shapes the page draws. `panel_asking.py`: usage that a vendor's own tool has to be asked for, only after the user allowed it.
- `service.py`: the link to the real records. It reuses the project's readers, reply store, read-state checks, sounds and usage figures unchanged, and keeps the panel's settings in `panel.json` beside the old panel's `settings.json`, which it reads once and never writes.
- `scripts/data/adopt.js`: checks what the window hands over before the page uses it.
- `scripts/strings.js`: every word the panel says, in each language.
- `scripts/data/mock.js`: the made-up data, in the shape of the real data.
- `app-marks/`: the small mark of each app, one PNG each, used as a mask, so what counts is its shape on a transparent ground. They belong to their makers and are here only to name the apps; [CONTRIBUTING.md](../CONTRIBUTING.md#product-rules) says what they may and may not be used for.
- `marks/`: yours, and not in the repository. A PNG you put there under the name ours has (`claude.png`, `gpt.png`, `kimi.png`, `ag.png`, `zcode.png`, `hermes-girl.png`) takes the place of ours for that app (`scripts/own-marks.js`). Git passes over the folder, so no upgrade writes over what you put there.
- `fonts/`: Workbench, Inter and JetBrains Mono as variable fonts, each under the SIL Open Font License (`OFL-*.txt`), from [the Google Fonts repository](https://github.com/google/fonts).

## Tests

```bash
node --test
```

```bash
python3 -B -m unittest discover -s tests
```

The Python tests use made-up records in throwaway folders; they read nothing real. The project's Windows workflow does not run these yet.

## The Dock picture

`icon/agent-inbox.png` is what a Mac's Dock shows for the panel. It is a photograph of a small model: a black frame that lights part of a field of keys, a figure built of blocks dancing on the frame's top edge, outside it, and a few blocks drifting on past the frame. The model is `icon/model.py`, a Blender script. After changing it, make the picture again with Blender (5.2 was used):

```bash
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P panel/icon/model.py -- agent-inbox.png
```

The figure is our own and must stay so: Clawd belongs to Anthropic, and its trademark rules ask for written permission before its marks are used in another program's icon.

## Not done yet

- Real data is connected for the seven apps of the existing readers, Grok and its bots' heads among them, for marking read, opening a conversation, sounds, the usage of Claude, of GPT (Codex) and of Antigravity, and the settings. Antigravity keeps no usage on disk: once the user switches it on in the usage view, the panel asks Google's own `agy` tool (`agy usage --json`), at most every ten minutes. Still missing: the names of Hermes agents, usage for Kimi and ZCode (they need the user's own key), start at login (the line is left out), and showing a source that cannot be read. The refresh key in the usage view still changes only what the page holds. Leave to ask a vendor ends when its app is disconnected; a switch to take it back while the app stays connected is not built. The time of the last question to a vendor is kept in memory only, so each start of the panel asks once. On Windows a vendor tool that hangs behind a `.cmd` shim may not be stopped by the time limit. A conversation is known by the target the reader stored with each reply; for Claude that can be one id before the desktop app's record of the session is found and another after, and such a conversation shows as two.
- A menu bar icon: without one nothing can bring the panel back, so "put away" ends the program for now.
- Clicks on the see-through margin around the panel and focus on launch have not been checked.
- The Dock picture is always the same: it does not yet dim when nothing is unread, and there is none for Windows.
- Windows has not been tried.
- The states and menus boards of the canvas (waiting, connecting, read errors, permission requests, context menus) are not built.
- With the compact panel in the setup view, the explanations under the window keys run past the window's lower edge.
- A Grok bot's saved picture is not shown yet, only its drawn head. Grok's tab in the app bar is a head of our own drawing, in place of a mark.
- The app for macOS is not signed, and nothing builds it automatically yet.
