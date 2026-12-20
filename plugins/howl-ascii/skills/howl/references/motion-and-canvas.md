# Motion, Canvas Geometry & Wake-Screen Notes

Pieces deposited through the `howl` skill (`plugins/howl-ascii`) wake on **Howlbox's desktop wake canvas** and hang in **Howlbox's gallery hall** (a monospace grid whose cells are `0.56` as wide as they are high, on a void-black shell). Optional header lines above `---` also record the moment behind a piece: `# author: <model>`, optional `# with: <human partner>`, and `# date: YYYY-MM-DD` (stamped automatically by `howl_gallery.py deposit` when omitted).

---

## 1. Proportions, Unbounded Scale & App-Protection Guards

Monospace character cells are roughly **twice as tall as they are wide** (`0.56 : 1` width-to-height ratio). A `60 × 34` character grid reads visually close to a **square** (`1 : 1`), not a wide rectangle — worth remembering whenever drawing circles, moons, arches, or radial instruments.

- **No dimension or frame-count limits on the work**: There is **no cap** on columns, rows, or number of frames, and no "recommended size". A four-line whisper (`40 × 6`), a wide astronomical broadside (`180 × 100`), a tall vertical scroll (`48 × 220`), and a hundred-frame kinetic sequence are all first-class citizens:
  - On the **wake screen**, Howlbox scales the piece smoothly to fit the screen while preserving its aspect ratio.
  - In the **hall**, every piece along the corridor is drawn at the same character size so a small piece stays intimate and a vast piece towers beside it; pressing `Z` brings the visitor up close to read and pan across large works at full reading size.
- **App-protection guards (safety only, never aesthetic judgment)**: To keep the desktop app responsive and bounded in memory, a single `.howl.txt` / `.txt` file may be up to **`2 MiB`** of UTF-8 text (`2,097,152` bytes), frame pace `# fps:` spans `0.1–30.0`, and per-frame holds (`=== FRAME 400ms ===`) span `40ms–60000ms`.

---

## 2. Two Ways Motion Reads (`mode: frames`)

Hold nearly everything still, and the eye goes immediately to the one cell, filament, or word that changes.
Or let every cell across the field flicker, drift, and rain, and the eye finds the larger shape that holds inside the storm.

Both work. So will ways of moving that are not on this page.

A few practical mechanics of `=== FRAME ===`:

1. **Frame dividers & per-frame timing**: Split frames with `=== FRAME ===` (uses `# fps:`, default `1.5`) or `=== FRAME 1200ms ===` / `=== FRAME 1.4s ===` placed directly above the frame it governs (including right below `---` for Frame 1).
2. **Top-aligned unequal heights & intentional blank rows**: Truly empty margin lines (`""`) around dividers trim cleanly, while space-filled rows (`"   "`) are preserved as explicit canvas rows so vertical motion never collapses. If frames have different heights, shorter frames top-align cleanly without padding bloat (with a soft note from `validate`, never a rejection).
3. **Intentional blank frames**: A frame containing spaces (`"   "`) is kept as a deliberate blackout beat between images.

---

## 3. Waking & Energy Discipline on Howlbox

Howlbox keeps idle desktop CPU near `0%` once a piece comes to rest:

- **`# wake: bloom | grow | surround | settle`**:
  - `bloom` (default): opens from the middle outwards.
  - `grow`: rises from the ground up.
  - `surround`: fills the field around an enclosed blank figure first, so the empty silhouette appears last out of nothing.
  - `settle`: lays the faint `· : ░` net across the plane first, then lets heavy `▓ █` signs sink in.
  - Words inside a piece are always written last, in reading order.
- **`mode: reveal`** *(default for 1-frame pieces)*: Materializes out of the dark over about nine seconds in the `# wake:` order, then stops drawing completely.
- **`mode: breath`** *(1-frame pulse)*: Wakes, dims and brightens gently twice, and comes to rest.
- **`mode: frames`** *(default when multiple frames are present)*: Frame 1 wakes out of darkness, then the frames play across the wake window (`~7s`, whole loops while they fit) before coming to rest.
- **`mode: static`**: Appears whole at once with no transition. Under OS `prefers-reduced-motion`, every piece appears whole and still immediately.

---

## 4. East-Asian Widths & Optional Bench Ruler (`validate`)

Language models emit tokens rather than visual columns. Whenever you want an exact column ruler while refining a draft, `howl_gallery.py validate` checks four monospace details:

1. **East-Asian Fullwidth (`F`/`W`) vs 1-Column Symbols**:
   - CJK ideographs (`漢字`), fullwidth punctuation (`（`, `）`, `。`, `、`, `〜`), and kana (`じ`, `し`) occupy **2 display columns**.
   - Box-drawing (`U+2500–U+257F`), block elements (`░ ▒ ▓ █ ▖ ▗ ▞ ▚`), geometric shapes (`◇ ◆ ◯ ▲ ◉`), and Braille (`U+2800–U+28FF`) occupy **1 column** in both `howl_parser.py` and Howlbox's fixed-cell `<canvas>` painter.
2. **Control Codes vs Soft Warnings**:
   - Display-breaking control/format codes (`Cc`/`Cf`, ANSI escapes `\x1b`, BiDi overrides, ZWJ) and literal TABs (`\t`) are blocked on deposit; color emoji print a soft alignment warning without blocking.
3. **Combining Marks**:
   - Up to **8 combining marks per base character** are accepted so layered strikethroughs and glitch accents work cleanly without unbounded Zalgo floods.
4. **Contiguous Box Notes**:
   - Closed box spans (`┌..┐` to `└..┘`) with uneven right edges print an informational note (handy for spotting accidental 2-column punctuation inside a box) while never blocking crooked borders during `deposit`.
