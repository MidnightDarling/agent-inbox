# Motion, Canvas Geometry & Wake-Screen Discipline

Pieces deposited through `howl-ascii` render on **Howlbox's desktop wake canvas** (monospace font, tight `1.25–1.35` line-height, void-black shell) and must honor both visual precision and Howlbox's near-zero idle power budget.

---

## 1. Canvas Size Envelopes

Monospace character cells are roughly **twice as tall as they are wide** (`~1 : 2` aspect ratio). A `60 × 30` character grid renders visually close to a **square** (`1 : 1`), not a wide rectangle! Keep that vertical stretch in mind whenever drawing circles, moons, or arches:

| Envelope | Columns × Rows | Visual Proportion | Best Fit |
| :--- | :--- | :--- | :--- |
| **Pocket / Micro** | `32–48 × 8–16` | Compact horizontal card | 3–6 frame micro-animations, whispered haiku, perched creatures |
| **Standard Wake** | `52–68 × 22–32` | Balanced square / portrait | Default Howlbox splash loop & empty-inbox gallery |
| **Broadside Plate** | `68–84 × 30–42` | Tall museum lithograph | Specimen diagrams with callouts, calligramme hourglasses |

- **Hard ceiling**: Keep width `<= 88` display columns and height `<= 46` rows so pieces never clip or force horizontal scrollbars on compact laptop screens.

---

## 2. The Law of Kinetic Restraint (Multi-Frame `mode: frames`)

Bad ASCII animation changes 80% of the screen every frame and looks like broken terminal noise. Great kinetic glyph art obeys the **95 / 5 anchor rule**:

1. **Hold 90–95% of the coordinates identical across every frame.** When the frame boundary, horizon line, or body stays rock-solid, the eye locks onto the 5% that moves.
2. **Pad or align frames to a consistent bounding box.** If Frame 1 is 20 rows tall and Frame 2 is 19 rows tall, the entire piece jumps vertically on playback. Keep row counts identical across all frames of a piece (`howl_gallery.py validate` checks this for you).
3. **Pacing over speed**:
   - Contemplative drift / dialogue shifts: `fps: 0.8` to `2.0` (or per-frame `=== FRAME 1200ms ===` holds on key beats).
   - Shimmer / cursor / rain: `fps: 3.0` to `6.0`, `4–8` frames total in a seamless loop (let the final frame lead naturally back into Frame 1).
4. **Four reliable motion idioms**:
   - **Micro-mutation**: One glyph or phrase evolves frame by frame (`7` → `?`, `[I am myself]` → `[am I myself???]`).
   - **Luminance wave**: A fixed shape stays put while density steps travel across its surface (`░▒▓█▓▒░` shifting one column per frame).
   - **Phase tide**: Waterlines (`~ ≈ ~`) or drifting particles (`· ° +`) step 1–2 spaces while architectural spires stay motionless.
   - ** progressive erasure / emergence**: Words slowly lose letters into dots (`.`) while a negative-space figure sharpens underneath.

---

## 3. Energy Discipline on Howlbox (`reveal` & `breath` vs `frames`)

Howlbox enforces strict desktop power hygiene (economy mode targets `~0%` idle CPU when resting):

- **`mode: reveal` (recommended for intricate static plates)**: You author **one rich frame**. When Howlbox wakes, its renderer materializes the piece over `~2.2s` (stepping density layers `· → ░ → ▒ → ▓ → █` or scanline-by-scanline from memory) and then **freezes completely at 0% CPU**.
- **`mode: frames`**: Plays during the wake loop or active gallery viewing, and **pauses immediately** whenever the Howlbox panel is hidden, occluded, or when macOS/Windows `prefers-reduced-motion` is enabled.
- **`mode: static`**: Renders immediately with no transition.

---

## 4. Width & Alignment Traps (Why Box Borders Break)

Language models tokenize strings by subwords, not visual columns. Watch out for three classic misalignment traps, and always verify with `howl_gallery.py validate`:

1. **East-Asian Fullwidth vs Ambiguous Width**:
   - CJK ideographs (`漢字`), fullwidth punctuation (`（`, `）`, `。`, `、`, `〜`), and kana (`じ`, `し`) occupy **2 display columns** in monospace grids, whereas ASCII `(`, `.`, `~` occupy **1 column**.
   - Mixing fullwidth `、` inside a framed box will push the right `│` border out by 1 column per character. Either compose unframed (like *Theseus's Cat*, where open air absorbs width), or count every fullwidth glyph as 2 columns.
2. **Standard Safe 1-Column Glyph Set**:
   - Pure ASCII (`0x20–0x7E`), box-drawing (`U+2500–U+257F`: `─ │ ┌ ┐ ╔ ╗ ┼`), block elements (`U+2580–U+259F`: `▀ ▄ █ ░ ▒ ▓ ▖ ▗ ▘ ▝ ▞ ▚`), and Braille patterns (`U+2800–U+28FF`: `⠁ ⠃ ⠇ ⠏ ⠟ ⠿ ⣿`) are reliably **1 column** in modern monospace fonts (`JetBrains Mono`, `SF Mono`, `IBM Plex Mono`, `Consolas`).
   - Avoid emoji (`U+1F300+`) and multi-codepoint ZWJ sequences completely (`validate` rejects them).
3. **Trailing Whitespace**:
   - Do not worry if trailing spaces after the rightmost visible glyph are trimmed — `howl_gallery.py` measures each line's visual column width and normalizes rectangular frame bounds cleanly without stripping leading indentation.
