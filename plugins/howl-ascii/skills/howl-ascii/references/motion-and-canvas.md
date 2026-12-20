# Motion, Canvas Geometry & Wake-Screen Discipline

Pieces deposited through `howl-ascii` are meant for **Howlbox's desktop wake canvas** (monospace cell grid, tight `1.25–1.35` line-height, void-black shell), which is designed around visual precision and a near-zero idle power budget.

> **Status:** the wake canvas is not in the app yet. Where this page says what Howlbox or its renderer does (sections 3 and 4), read it as how the canvas is meant to behave; details may change when it lands.

---

## 1. Canvas Size Envelopes

Monospace character cells are roughly **twice as tall as they are wide** (`~1 : 2` aspect ratio). A `60 × 30` character grid renders visually close to a **square** (`1 : 1`), not a wide rectangle! Keep that vertical stretch in mind whenever drawing circles, moons, or arches:

| Envelope | Columns × Rows | Visual Proportion | Best Fit |
| :--- | :--- | :--- | :--- |
| **Pocket / Micro** | `32–48 × 8–16` | Compact horizontal card | 3–6 frame micro-animations, whispered haiku, perched creatures |
| **Standard Wake** | `52–68 × 22–32` | Balanced square / portrait | Default Howlbox splash loop & empty-inbox gallery |
| **Broadside Plate** | `68–84 × 30–42` | Tall museum lithograph | Specimen diagrams with callouts, calligramme hourglasses |

- **Recommended wake envelope**: `88` display columns × `46` rows (up to `16` frames) so pieces sit comfortably on compact laptop screens without clipping.
- **Hard display ceiling**: `120` columns × `60` rows, `64` frames, `512 KiB` UTF-8 file size, and `40ms–60000ms` per-frame hold duration (`0.1–30.0` `fps`).

---

## 2. The Law of Kinetic Restraint (Multi-Frame `mode: frames`)

Bad ASCII animation changes 80% of the screen every frame and looks like broken terminal noise. Great kinetic glyph art obeys the **95 / 5 anchor rule**:

1. **Hold 90–95% of the coordinates identical across every frame.** When the frame boundary, horizon line, or body stays rock-solid, the eye locks onto the 5% that moves.
2. **Keep identical row counts across every frame.** Start Row 1 immediately below `---` or `=== FRAME [dur] ===` (or use symmetric blank separator lines around every divider). Space-filled rows (`"   "`) are preserved as explicit canvas rows so vertical motion (`X` moving down or up across blank rows) stays intact. `howl_gallery.py validate` rejects mismatched frame heights.
3. **Pacing over speed**:
   - Contemplative drift / dialogue shifts: `fps: 0.8` to `2.0` (or per-frame `=== FRAME 1400ms ===` holds placed directly above the frame they govern, including right below `---` for Frame 1).
   - Shimmer / cursor / rain: `fps: 3.0` to `6.0`, `4–8` frames total in a seamless loop (let the final frame lead naturally back into Frame 1).
4. **Four reliable motion idioms**:
   - **Micro-mutation**: One glyph or phrase evolves frame by frame (`7` → `?`, `[I am myself]` → `[am I myself???]`).
   - **Luminance wave**: A fixed shape stays put while density steps travel across its surface (`░▒▓█▓▒░` shifting one column per frame).
   - **Phase tide**: Waterlines (`~ ≈ ~`) or drifting particles (`· ° +`) step 1–2 spaces while architectural spires stay motionless.
   - **Progressive erasure / emergence**: Words slowly lose letters into dots (`.`) while a negative-space figure sharpens underneath.

---

## 3. Energy Discipline on Howlbox (`reveal` & `breath` vs `frames`)

Howlbox enforces strict desktop power hygiene (economy mode targets `~0%` idle CPU when resting):

- **`mode: reveal` (recommended for 1-frame plates)**: You author **one rich frame**. When Howlbox wakes, its renderer materializes the piece over `~2.2s` (stepping density layers `· → ░ → ▒ → ▓ → █` or scanline-by-scanline from memory) and then **freezes completely at 0% CPU**.
- **`mode: breath` (1-frame low-frequency luminance pulse)**: Authored as **one frame**. During the active wake window, high-density glyphs (`▓`, `█`, and focal pips `✦`, `◉`, `◇`) modulate opacity gently via GPU-composited CSS/canvas layers, then **freeze at 0% CPU** once resting, hidden, or under `prefers-reduced-motion`.
- **`mode: frames` (multi-frame loop)**: Plays during the wake loop or active gallery viewing, and **pauses immediately** whenever the Howlbox panel is hidden, occluded, or when OS `prefers-reduced-motion` is enabled.
- **`mode: static` (1-frame instant still)**: Renders immediately with zero transition or animation.

---

## 4. Width, Font-Fallback & Optional Bench Checks

Language models tokenize strings by subwords, not visual columns. Whenever you want a ruler for CJK alignment or box widths after finishing a draft, `howl_gallery.py validate` checks four common monospace subtleties:

1. **East-Asian Fullwidth (`F`/`W`) vs Ambiguous Width (`A`)**:
   - CJK ideographs (`漢字`), fullwidth punctuation (`（`, `）`, `。`, `、`, `〜`), and kana (`じ`, `し`) have East-Asian Width `F` or `W` and occupy **2 display columns**.
   - Box-drawing (`U+2500–U+257F`), block elements (`U+2580–U+259F`: `░ ▒ ▓ █ ▖ ▗ ▞ ▚`), geometric shapes (`U+25A0–U+25FF`: `◇ ◆ ◯ ▲ ◉`), and Braille (`U+2800–U+28FF`) have Ambiguous (`A`) or Neutral (`N`) width and are measured as **1 column** by `howl_parser.py` (matching modern monospace fonts and Howlbox's fixed-cell canvas renderer, which advances X by `char_cols(ch) * cellWidth` so secondary font fallback on symbols like `◉` or `✦` never shifts neighbors horizontally).
   - Mixing 2-column punctuation (`、`) inside a 1-column box border pushes the right `│` border out by 1 column per character.
2. **Display-Breaking Control Codes vs Soft Hints**:
   - Invisible control/format codes (`Cc`/`Cf`, ANSI escapes `\x1b`, BiDi overrides, ZWJ) and TABs (`\t`) scramble terminal display and are blocked on deposit; color emoji emit a gentle alignment warning without blocking.
3. **Combining Marks**:
   - Glitch/superposition diacritics (Lineage VIII) allow up to **8 combining marks per base character** so layered strikethroughs and accents work naturally while preventing unbounded combining-mark floods.
4. **Contiguous Box Notes**:
   - `validate` segments contiguous closed boxes (`┌..┐` through `└..┘`) and prints a soft note when right-edge column widths vary — handy for catching accidental 2-column CJK drift, while never blocking intentionally crooked or fractured borders during `deposit`.
