# Panel

Agent Inbox's own front-end: the panel drawn with web technology and shown by the system's own web engine (WKWebView on macOS, WebView2 on Windows, through `pywebview`), with no bundled browser and no network use.

It replaces the experiment in `../webshell/`, which showed a snapshot exported from the design canvas. Here the page, the styles and the scripts are written by hand and every control works. The data is still made up: the panel is not connected to the real records yet.

## Quick start

The panel has its own environment, separate from the project's.

```bash
python3 -m venv .venv
```

```bash
.venv/bin/python -m pip install -r requirements.txt
```

The app marks belong to their owners and are not kept in the repository. Copy them from a canvas export (see `../webshell/README.md`) into `marks/`:

```bash
cp ../webshell/page/marks/{claude,gpt,kimi,ag,zcode,hermes-girl}.png marks/
```

Run it:

```bash
.venv/bin/python app.py
```

## Options

| Option | What it does |
|--------|--------------|
| (none) | The panel with made-up data, economy motion |
| `--demo` | A made-up reply arrives every nine seconds, six in all |
| `--rich` | Start with the rich motion setting |
| `--left` | Place the window at the left of the screen |

## What works

- **Header rail**: the second word of the name is a drum (INBOX / USAGE / SETUP) that shows its neighbours under the pointer and rolls on a click, the wheel or the arrow keys. The window controls are three lights (keep on top, compact, put away) that grow into keys under the pointer.
- **Inbox**: the app bar with unread counts for seven apps, Grok among them, where each of Grok's bots shows its own head (shape and color by Grok's rule, drawn as in the existing panel); a reply opens into the steps the agent took and what it said, and opening it marks it read; a new reply types itself in.
- **Usage**: one card per app with the first window as a large figure over a tick ruler, the other windows as pills, a warning chip when a window will run out before it resets, and wells for this week and the reset times.
- **Setup**: language (Simplified Chinese, English, German), motion, start at login, mark seen as read, sound and volume, which apps are shown, and each app's sound.
- **Window**: no frame, see-through, on top, does not take the keyboard, follows the panel's height, dragged by the bare header.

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
- `scripts/host.js`: what the page asks of its window. `app.py`: the window, and the only four requests it accepts.
- `scripts/strings.js`: every word the panel says, in each language.
- `scripts/data/mock.js`: the made-up data, in the shape the real data will take.
- `fonts/`: Workbench, Inter and JetBrains Mono as variable fonts, each under the SIL Open Font License (`OFL-*.txt`), from [the Google Fonts repository](https://github.com/google/fonts).

## Tests

```bash
node --test
```

```bash
python3 -B -m unittest discover -s tests
```

The project's Windows workflow does not run these yet.

## Not done yet

- Real data: replies from the existing readers, Claude usage from `usage.py`. Until then "open conversation", the usage switch, refresh and every setting change only what the page holds, and nothing is saved.
- A menu bar icon: without one nothing can bring the panel back, so "put away" ends the program for now.
- Clicks on the see-through margin around the panel, the Dock icon, and focus on launch have not been checked.
- Windows has not been tried.
- The states and menus boards of the canvas (waiting, connecting, read errors, permission requests, context menus) are not built.
- With the compact panel in the setup view, the explanations under the window keys run past the window's lower edge.
- A Grok bot's saved picture is not shown yet, only its drawn head. Grok's tab in the app bar is a head of our own drawing, in place of a mark.
- The marks need a home that can be shipped: an app whose mark image is missing is not drawn.
