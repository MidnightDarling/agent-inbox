# Web shell trial

An experiment, not the product: it shows a board of the design canvas as a real floating panel drawn by the system's own web engine (WKWebView on macOS, through `pywebview`), to find out whether the canvas design survives outside a browser and how such a window behaves on a real desktop.

## Quick start

The trial has its own environment, separate from the project's.

```bash
python3 -m venv .venv
```

```bash
.venv/bin/python -m pip install -r requirements.txt
```

Export a board from a canvas folder (one that holds `render.js`, `marks/` and `project/<Board>.dc.html`; the tools are kept under `.archive/canvas-tools/` in the main checkout, the boards in the canvas working folder):

```bash
./export.sh /path/to/canvas Panel
```

Run it:

```bash
.venv/bin/python app.py --rail
```

## Options

| Option | What it does |
|--------|--------------|
| (none) | Controls in a dock under the panel that rests as a small handle |
| `--top` | The same dock shrunk into the header (rejected: it does not belong there) |
| `--rail` | The accepted design: the second word of the name is a drum that rolls between the views, and the window controls are three small lights |
| `--left` | Place the window at the left of the screen, to compare two variants side by side |
| `--still` | Freeze every animation, to measure the idle cost |
| `--hover=N` | Show an open state without a pointer, for screenshots |

## Files

- `app.py`: the window (no frame, see-through, always on top, does not take the keyboard), cropped to the panel.
- `export.sh`: turns a canvas board into `page/panel.html`. The page and the app marks copied beside it are generated and are not committed: the marks belong to their owners.
- `floating.css`: what changes when the panel floats over a desktop instead of the canvas's dark room.
- `trial.css`, `trial.js`: the dock variants.
- `rail.css`, `rail.js`: the header rail variant.

## What was learned (2026-12-18, M4 MacBook Air)

- The canvas look survives intact.
- Hover and clicks work in a window that cannot take the keyboard.
- With the canvas's always-running animations the panel costs 30 to 44 % of one core and 320 to 380 MB; with every animation frozen, 0 % and 160 to 220 MB. The existing Qt panel uses about 61 MB. So nothing may animate while the panel is idle.
- The canvas's see-through glass washes out over a bright page; a floating panel needs a nearly solid shell.
- A view taller than the first pushes content out of a fixed-size window; the real window has to resize with its content.

## Not solved here

- The page loads its fonts from Google Fonts. The product must ship its fonts, because it may not use the network.
- The page is a snapshot: only the controls in `trial.js` and `rail.js` do anything.
- Clicks on the see-through margin around the panel, the Dock icon, and focus on launch were not checked.
- Windows was not tried.
