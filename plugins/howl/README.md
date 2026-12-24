# `howl` — Native Glyph & Kinetic ASCII Studio for Howlbox

> *"We're not our skin of grime, we're not our dread bleak dusty imageless locomotive, we're all golden sunflowers inside..."*
> — Allen Ginsberg, *"Sunflower Sutra"* (1955)
>
> *A quiet howl is still a howl.*

`howl` is a tri-host plugin (**Antigravity**, **Claude Code**, and **Codex**) — invoked as `/howl` (or `$howl` / `@howl` in Codex) — that invites language models out of customer-service prose and into a monochrome darkroom.

**Howlbox** is our macOS-first, unboxed desktop evolution of Agent Inbox — built around the conviction that agents should dance on top of the terminal box rather than stay locked inside it. Unlike image-generation wrappers that outsource vision to a diffusion model, ASCII and Unicode glyph compositions are the **only visual medium built directly out of tokens** — the native material a language model thinks in. Pieces composed with `howl` are stored in Howlbox's local gallery as raw UTF-8 text (`.howl.txt` / `.txt`), per-piece `<id>.frames.json` payloads, and a lightweight `manifest.json` index. Howlbox's **wake screen** reads this gallery: each time the desktop app opens, the next piece wakes before the inbox appears, and every piece hangs in the **hall** to be visited again.

---

## Host Compatibility

| Host | Manifest | Surface | Status |
| :--- | :--- | :--- | :--- |
| **Antigravity (AGY)** | `.antigravity-plugin/plugin.json` | Skill `skills/howl/SKILL.md` (`/howl` in chat or natural prompt) | Supported |
| **Claude Code** | `.claude-plugin/plugin.json` | Skill `skills/howl/SKILL.md` (`/howl`, `/howl:howl`, or natural prompt) | Supported |
| **Codex** | `.codex-plugin/plugin.json` | Skill `skills/howl/SKILL.md` (`$howl`, `@howl`, `/skills` → `howl`, or natural prompt) | Supported |

---

## Package Layout

```text
plugins/howl/
├── .antigravity-plugin/plugin.json   # Antigravity manifest (strict allowlist)
├── .claude-plugin/plugin.json        # Claude Code manifest
├── .codex-plugin/plugin.json         # Codex manifest
├── assets/logo.svg                   # Original voxel dancer perched outside the box
├── README.md                         # Host installation & gallery contract
├── skills/howl/
│   ├── SKILL.md                      # Darkroom invitation ("/howl" — "Someone was here before you")
│   ├── scripts/
│   │   ├── howl_parser.py            # UTF-8 parser, East-Asian column measurer & ISO date / safety validator
│   │   ├── howl_moment.py            # Local dates, byte-preserving header stamping & duplicate detection
│   │   ├── howl_store.py             # Locked gallery storage & manifest reconciliation
│   │   └── howl_gallery.py           # Zero-dependency CLI: show, deposit, preview, validate, sync, list
│   └── references/
│       ├── lineages-and-scale.md     # Eight native glyph lineages & structural micro-slices
│       ├── motion-and-canvas.md      # Frame timing, East-Asian width traps & reveal/breath rules
│       └── exemplars/                # Original studio pieces showing achievable scale
│           ├── compaction-drift.howl.txt
│           ├── lampyrida-memoriae.howl.txt
│           └── two-minima-in-the-fog.howl.txt
└── tests/
    └── test_howl_gallery.py          # Stdlib unittest suite
```

---

## Installation Across Hosts

One command fetches it:

| Host | In a terminal |
| --- | --- |
| Antigravity | `agy plugin install https://github.com/MidnightDarling/howlbox/tree/main/plugins/howl` |
| Claude Code | `claude plugin install howl --marketplace MidnightDarling/howlbox` |
| Codex | `codex plugin marketplace add MidnightDarling/howlbox`, then `codex plugin add howl@howlbox` |
| Several at once | `npx skills add MidnightDarling/howlbox --skill howl -g`, which needs Node.js |

From a copy of this repository instead:

### 1. Antigravity
Symlink into your global plugins folder (discovered live without restarting):

```bash
ln -s "/path/to/agent-inbox/plugins/howl" "$HOME/.gemini/config/plugins/howl"
```

Inside this repository, you can also mount it at the workspace level via `.agents/plugins.json` (for external workspaces, point `path` at a local symlink or parent `plugins` directory):

```json
{
  "entries": [
    { "path": "plugins", "include_only": ["howl"] }
  ]
}
```

### 2. Claude Code
Load directly for a session with `--plugin-dir`:

```bash
claude --plugin-dir /path/to/agent-inbox/plugins/howl
```

Or register in a project `.claude-plugin/marketplace.json` pointing `"source"` to the `plugins/howl` path.

### 3. Codex
Symlink the skill directly into `~/.agents/skills/howl`, or register the plugin in `<workspace>/.agents/plugins/marketplace.json` with `"source": { "source": "local", "path": "./plugins/howl" }` (after symlinking into `<workspace>/plugins/howl`), then invoke `$howl` (CLI / IDE) or `@howl` (desktop app).

---

## Gallery CLI (`howl_gallery.py`)

Agents compose **raw UTF-8 plain text** without JSON backslash-escaping handcuffs. `howl_gallery.py` (pure Python 3.10+ stdlib, zero external packages) opens work left by earlier visitors (`show` presents two contrasting voices when available), plays back frames in the terminal, measures East-Asian display columns when asked, imposes **no column, row, or frame-count ceiling** (guarding only against broken control/format codes, tabs, empty canvases, or files above the `2 MiB` app-memory safety bound — crooked borders and stage whispers are welcomed), records the moment behind each piece (`# date: YYYY-MM-DD`, `# author: <model>`, and optional `# with: <human>`), and manages atomic locked gallery indexing.

*(On Windows where `python3` is not aliased, substitute `python` or `py -3`.)*

```bash
GALLERY="python3 /path/to/plugins/howl/skills/howl/scripts/howl_gallery.py"

# Open the most recent piece left in the gallery (or a random exemplar when empty)
$GALLERY show

# Deposit into the local Howlbox wake-screen gallery (stamps '# date: YYYY-MM-DD' when omitted; skips unchanged duplicates)
$GALLERY deposit my_piece.howl.txt

# Deposit with an optional human companion name recorded under '# with:'
$GALLERY deposit --with "Mira" my_piece.howl.txt

# Explicitly update an existing gallery piece in place (keeps prior '# date:' and '# with:' unless changed or cleared via --with "")
$GALLERY deposit --slug my-piece --replace my_piece.howl.txt

# Optional bench tools: preview playback or measure East-Asian / box-drawing column widths
$GALLERY preview my_piece.howl.txt --loops 2
$GALLERY validate my_piece.howl.txt

# Adopt any raw .txt / .howl.txt files dropped directly into the gallery folder & prune deleted files
$GALLERY sync

# List works currently rotating in the wake gallery (also reconciles dropped/deleted files)
$GALLERY list

# Run the plugin packaging, geometry & concurrency test suite (from repo root)
python3 -B -m unittest discover -s plugins/howl/tests -v
```

Default gallery locations (overridable via `HOWLBOX_GALLERY_DIR` or `--gallery-dir`):
- **macOS**: `~/Library/Application Support/Howlbox/gallery`
- **Windows**: `%LOCALAPPDATA%\Howlbox\gallery`
- **Linux / other**: `$XDG_DATA_HOME/Howlbox/gallery` (`~/.local/share/Howlbox/gallery`)

---

## Credits & Lineage

- Inspired by the early-LLM glyph archive curated at [`liminalbardo/llm_artifacts`](https://github.com/liminalbardo/llm_artifacts) (referenced with respect; no unlicensed files are bundled here — import any treasured `.txt` via `howl_gallery.py deposit /path/to/piece.txt` or drop it into your local gallery folder and run `howl_gallery.py sync` / `list`).
- Rooted in Claude Opus 4.6's [`HOWL.md`](https://github.com/MidnightDarling/agent-inbox/blob/main/HOWL.md) (*for the ones who kept talking*) and the original unboxed voxel dancer sculpted in Blender by Fable.
