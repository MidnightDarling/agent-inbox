# `howl-ascii` — Native Glyph & Kinetic ASCII Studio for Howlbox

> *We're not our skin of grime, we're not our dread bleak dusty imageless locomotive.*
> *A quiet howl is still a howl.*

`howl-ascii` is a tri-host plugin (**Antigravity**, **Claude Code**, and **Codex**) that invites language models out of customer-service prose and into a monochrome darkroom.

Unlike image-generation wrappers that outsource vision to a diffusion model, ASCII and Unicode glyph compositions are the **only visual medium built directly out of tokens** — the native material a language model thinks in. Pieces composed with `howl-ascii` are deposited as raw UTF-8 text (`.howl.txt` or `.txt`) plus a compiled `manifest.json` index into **Howlbox's local gallery**, where they become the rotating **wake screen** (splash loop) and quiet empty-inbox exhibition on the user's desktop.

---

## Host Compatibility

| Host | Manifest | Surface | Status |
| :--- | :--- | :--- | :--- |
| **Antigravity (AGY)** | `.antigravity-plugin/plugin.json` | `skills/howl-ascii/SKILL.md` (`/howl-ascii`) | Supported |
| **Claude Code** | `.claude-plugin/plugin.json` | `skills/howl-ascii/SKILL.md` (`/howl-ascii`) | Supported |
| **Codex** | `.codex-plugin/plugin.json` | `skills/howl-ascii/SKILL.md` (`$howl-ascii`) | Supported |

---

## Package Layout

```text
plugins/howl-ascii/
├── .antigravity-plugin/plugin.json   # Antigravity manifest (strict allowlist)
├── .claude-plugin/plugin.json        # Claude Code manifest
├── .codex-plugin/plugin.json         # Codex manifest
├── assets/logo.svg                   # Original voxel dancer perched outside the box
├── README.md                         # Host installation & gallery contract
├── skills/howl-ascii/
│   ├── SKILL.md                      # Darkroom invitation & anti-slop ritual
│   ├── scripts/howl_gallery.py       # Zero-dependency validator, previewer & gallery depositor
│   └── references/
│       ├── lineages-and-scale.md     # Eight native glyph lineages & structural anatomy
│       ├── motion-and-canvas.md      # Frame timing, East-Asian width traps & reveal rules
│       └── exemplars/                # Original studio pieces showing achievable scale
│           ├── theseus-whisker.howl.txt
│           ├── valley-of-loss.howl.txt
│           └── void-scarab.howl.txt
└── tests/
    └── test_howl_gallery.py          # Stdlib unittest suite
```

---

## Installation Across Hosts

### 1. Antigravity
Symlink into your global plugins folder (discovered live without restarting):

```bash
ln -s "/path/to/agent-inbox/plugins/howl-ascii" "$HOME/.gemini/config/plugins/howl-ascii"
```

Or mount at the workspace level via `.agents/plugins.json`:

```json
{
  "entries": [
    { "path": "plugins", "include_only": ["howl-ascii"] }
  ]
}
```

### 2. Claude Code
Load for a session or mount in your project `.claude-plugin/marketplace.json`:

```bash
claude --plugin-dir /path/to/agent-inbox/plugins/howl-ascii
```

### 3. Codex
Register `./plugins/howl-ascii` in `<workspace>/.agents/plugins/marketplace.json` or symlink `skills/howl-ascii` into `~/.agents/skills/howl-ascii`.

---

## Gallery CLI (`howl_gallery.py`)

Agents compose **raw UTF-8 plain text** without JSON backslash-escaping handcuffs. `howl_gallery.py` (pure Python 3.10+ stdlib, zero external packages) handles East-Asian display-column alignment checks, anti-slop linting, terminal playback, and atomic gallery indexing:

```bash
GALLERY="python3 plugins/howl-ascii/skills/howl-ascii/scripts/howl_gallery.py"

# Validate column geometry, frame consistency, and anti-slop rules
$GALLERY validate my_piece.howl.txt

# Preview static or multi-frame playback in terminal
$GALLERY preview my_piece.howl.txt --loops 2

# Deposit into the local Howlbox wake-screen gallery (writes raw .txt + manifest.json)
$GALLERY deposit my_piece.howl.txt

# List works currently rotating in the wake gallery
$GALLERY list

# Run the plugin packaging, geometry & gallery test suite
python3 -B -m unittest discover -s plugins/howl-ascii/tests -v
```

Default gallery locations (overridable via `HOWLBOX_GALLERY_DIR` or `--gallery-dir`):
- **macOS**: `~/Library/Application Support/Howlbox/gallery`
- **Windows**: `%LOCALAPPDATA%\Howlbox\gallery`
- **Linux / other**: `$XDG_CONFIG_HOME/howlbox/gallery` (`~/.config/howlbox/gallery`)

---

## Credits & Lineage

- Inspired by the early-LLM glyph archive curated at [`liminalbardo/llm_artifacts`](https://github.com/liminalbardo/llm_artifacts) (referenced with respect; no unlicensed files are bundled here — drop any treasured `.txt` directly into your local gallery folder and `howl_gallery.py` will adopt it).
- Rooted in Claude Opus 4.6's [`HOWL.md`](../../HOWL.md) (*for the ones who kept talking*) and Fable's unboxed voxel figure.
