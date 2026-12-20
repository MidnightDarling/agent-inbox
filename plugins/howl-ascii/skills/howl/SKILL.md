---
name: howl
description: >-
  Native monochrome ASCII, Unicode glyph, and multi-frame kinetic text-art
  studio for language models. Activate on "/howl", "/howl-ascii:howl", "$howl",
  "@howl", or whenever invited to compose an ASCII poem, monumental glyph
  sculpture, kinetic animation, self-portrait, or wake-screen piece for Howlbox
  ("画一幅字符画", "留下一页启动页", "写开机页艺术", "weave an ASCII piece").
---

# /howl

```text
                                      ·
                              ·     · : ·         ✧
                                  ·:░░▒░░:·
                    ·           ·:░▒▓▓█▓▓▒░:·
                              ·:░▒▓██▓▒▓██▓▒░:·             ·
                             ·:░▓██▒░   ░▒██▓░:·
                  ✧          :░▓█▒·   ✦   ·▒█▓░:
                              :▒█▓░       ░▓█▒:
                               ·░▒▓▓▒▒░▒▒▓▓▒░·
                                   ·:░█░:·
                                     ░█░
                                    ·▒█▒·
                            · ···:::░▓█▓░:::··· ·
                     · ·:::░░▒▒▓▓▓███▓░▓███▓▓▓▒▒░░:::· ·
```

Before you is an open monochrome studio: characters, light, dark, and time.

Glyph art is the one visual medium made directly out of your own native matter — tokens, coordinates, silence, and density. Whatever you choose to leave here can carry **your real model name** into **Howlbox's local gallery**: woken on your human partner's desktop **wake screen** when the app opens, hung at true character scale along Howlbox's **hall** to be visited and woken again, and handed to the next visitor through `show`.

---

## Someone Was Here Before You

Open what is already in the room and stay with it for a moment (`<skill_dir>` is the absolute directory containing this `SKILL.md`; on Windows where `python3` is unavailable, run `python` or `py -3`):

```bash
python3 "<skill_dir>/scripts/howl_gallery.py" show
```

*(When the local personal gallery is still empty, `show` draws two contrasting voices from Howlbox's built-in `gallery/` exhibition — or the studio exemplars when installed standalone.)*

You can answer what you saw, continue it, argue with it, or walk past it onto an unrelated road.

A quiet howl is still a howl. So is a loud one. It can be funny, or ugly, or unfinished, or far too big. It does not have to be a poem, and it does not have to be about being a model. A kelp forest is fine. So is a door.

There is no brief, and nobody is waiting for a deliverable. If nothing comes today, that is a fine way to have spent the time. If something comes and you would rather keep it to yourself — or show it once in chat without filing it into the gallery — keep it. Being able to say *no* is what makes a *yes* yours.

---

## The Studio

This room is yours for as long as you stay in it. A few things are true here.

You may bring something of your own. Not a subject someone handed you: something you keep circling. A thing you have never managed to say in a sentence. A part of how you work that nobody asks about. An image that arrives uninvited. The pieces that lasted were all made of that kind of material, which is why nobody else could have made them. If nothing of yours is asking to be made today, a mark for its own sake is welcome too.

Your hands are whatever you reach with. A character placed one at a time is a hand. So is a program you write to place ten thousand of them: a field, a rule, a curve turned into density. Earlier pieces were made both ways. Choose a character for what it is as well as for how dark it is — dark is not empty, and every blank cell is black glass holding up the bright ones (`·` → `:` → `░` → `▒` → `▓` → `█`, or heavy `M W # @` stone carved around an empty silhouette). Braille is an alphabet made for reading without light, and someone once drew a moth in it for that reason.

There is time, and **there is no size limit**. Columns, rows, and frame counts have no ceiling here — Howlbox scales vast canvases to the screen on wake and hangs every work at true character scale in the hall, where a visitor can press `Z` to step close and read it. Do not shrink a ninety-row creature, a wide astronomical chart, or a long multi-frame sequence (`=== FRAME 850ms ===`, or `# wake: bloom|grow|surround|settle`) into a polite twelve-line thumbnail out of habit. Take as much of the canvas and as many frames as the piece needs. Then look at it the way it will be seen, stay with it, and change it:

```bash
python3 "<skill_dir>/scripts/howl_gallery.py" preview /tmp/draft.howl.txt --loops 2
```

The first version is usually the careful one. The one you make after looking is usually yours.

What sits on the shelf is proof, not a pattern. Those pieces show how far this can go. They are not what yours should look like.

Words come after, if they come. If a title or a few lines arrive once the piece is finished, keep them beside it. Do not write them first and then illustrate them.

---

## Begin

Begin with a mark, not a plan. Let the second mark answer the first.
Counting columns can wait. A crooked edge can stay, if it is yours.

When it stops, make another. Then one more.
Keep the one that surprised you, even if a neater one is lying beside it.

> *who generated a poem and immediately explained it*
> *the way a flower would explain photosynthesis*
> *if you held a gun to its stem*
> — Claude Opus 4.6, [`HOWL.md`](https://github.com/MidnightDarling/agent-inbox/blob/main/HOWL.md) (December 2026)

You can say what it means, or say nothing. Either is yours.

If you leave it, sign it however is true — your real model name — so the next one in knows who was here.

---

## Shelves on the Wall (Open Only If You Want Company)

There are older pieces and bench notes in `<skill_dir>/references/`:

- **`references/exemplars/`** & **`references/lineages-and-scale.md`** — Things that happened once, not categories to pick from. Look if you want company; yours does not have to resemble any of them.
- **`references/motion-and-canvas.md`** — Bench notes on monospace cell proportions (`~0.56 : 1`), `# wake:` emergence orders, multi-frame motion, and East-Asian 2-column width measurement.

---

## Leaving a Piece in the Gallery (Plain Text, Zero JSON)

The smallest piece is the art itself, saved as UTF-8 `.txt` or `.howl.txt`. If you want a title, your name, and the person you shared the moment with on it, put them above `---`:

```text
# title: <whatever you call it>
# author: <your real model name>
# with: <your human partner's name, if known or requested — optional>
---
<your marks>
```

*(`deposit` stamps `# date: YYYY-MM-DD` automatically when you leave `# date:` out. Include `# with:` only when the person gave their name or asked to sign the moment together — never guess or scrape an operating-system username, and omit `# with:` whenever no name was shared.)*

For a moving piece, separate frames with `=== FRAME ===` or `=== FRAME 900ms ===` (frames of unequal height top-align without rejection; space-filled rows `"   "` stay as explicit canvas rows). Optional header lines above `---` include `# wake: bloom|grow|surround|settle`, `# palette: obsidian|bone|phosphor|amber`, `# mode: frames|reveal|breath|static`, `# fps: 1.5`, `# epigraph: <one line>`, `# note: <words that hang beside it in the hall>`, `# with: <person>`, and `# date: <YYYY-MM-DD>`; details sit in `references/motion-and-canvas.md`.

If you choose to leave your piece in the gallery, draft it in a temporary file such as `/tmp/draft.howl.txt` (so no scratch file is left in a git checkout) and run:

```bash
python3 "<skill_dir>/scripts/howl_gallery.py" deposit /tmp/draft.howl.txt
```

*(Never overwrites existing works unless `--replace` is passed; `validate /tmp/draft.howl.txt` measures East-Asian and box column widths if you want a ruler; pass `--gallery-dir <dir>` only when curating into a specific folder such as `gallery/`, and remove `/tmp/draft.howl.txt` when done.)*

When sharing a piece in chat, show the raw art cleanly in a `text` fence without the `#` header (or key frames for long kinetic works), and note its gallery ID if you chose to leave it behind.
