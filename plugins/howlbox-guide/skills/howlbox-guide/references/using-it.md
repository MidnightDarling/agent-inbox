# Using it

Answer what was asked, in a sentence or two.

## Getting around

- At the top stands HOWL (AGENT up to 2.0.0) and a second word, which turns between three views: **INBOX**, **USAGE** and **SETUP**. A click, the wheel or the arrow keys turn it.
- The three small lights at the right of it grow into buttons under the pointer. From left to right they keep the panel on top of other windows, fold it into one slim row, and put it away. Putting it away ends the program. On the folded panel the first press only turns the lights into buttons.
- A press on a row unfolds what was said. **Open conversation** goes to the app it came from.
- The little figure on the top edge leads to the hall, where the text art hangs. So does **SETUP** under **HALL**.

## Connecting an app

It is done by the user. On the first run they press the app's name. Later it is in **SETUP** under **Agents** (**Apps** up to 2.0.0): one line for each app, with a box to tick, the app's mark and the name of its sound, but not the app's own name. From the top they are Claude, GPT, Antigravity, Grok, Hermes and Muse. Only Claude's line says its name, and it has two boxes, Claude Code and Duet (up to 2.0.0 there is one box for Claude Code, and no Duet or Muse). From version 2.2.0 on, Grok's line has two boxes as well, Grok Bot and Grok Build (Cursor). Build stays off until the user ticks it. GPT is Codex in the ChatGPT desktop app; the first run calls it ChatGPT.

The first run names only apps that have records on this Mac, setup shows all of them. Where it names Claude, it lists both Claude Code and Duet. A grey one has no records here and cannot be ticked, so Duet in the list does not mean that the user has it. The same goes for Grok Bot and Grok Build under Grok. Nothing of an app is read until it is connected, and nothing any more once it is disconnected.

## How much of a plan is used

What an app writes down on this Mac is shown as soon as the app is connected. For figures that are up to date, some cards offer a second switch, which has the vendor's own tool ask. That goes online, with the login the tool already has, and Howlbox never sees it. Muse has no such tool: its switch opens muse.ai in a window, and the user signs in there themself. Never sign in for them or ask for their password. The [usage guide](https://github.com/MidnightDarling/howlbox/blob/main/docs/usage.md) says what each card needs.

## Starting at login

From version 2.1.0 on, **SETUP** has the switch **Start at login**. It is off until the user turns it on.

## The inbox is empty

Howlbox shows what the apps above say on this Mac, and stays empty for somebody who uses none of them here. Of Claude it reads Claude Code and, where it is connected, Duet, not the chats. Begin with what the user's own words leave open, one question at a time:

1. Is the app connected, in **SETUP** under **Agents**? Most lines there [do not name it](#connecting-an-app).
2. Did it say anything in the last 24 hours? The view of all apps shows no more than that. A press on a single app's figure goes further back.
3. Does the list say that nothing is unread? Then **Hide read replies** is on, in **SETUP** under **Inbox**. Switched off, it shows what was read as well.
4. Was it said on this Mac? Howlbox reads what the apps leave on the computer it runs on. What was said on a phone or a website is not there. From a terminal it shows what Claude Code said, but not Hermes or Grok.
5. If all this is so, look into [the log](#the-log).

## It does not open

Nothing appeared, and `look` says `running: no`:

1. If `look` says `marked: yes`, or a notice came up that Apple could not verify the app, go on with [When macOS stops it](when-macos-stops-it.md).
2. Otherwise offer a fresh copy in the place of this one. It checks itself before it gets there, and the script says so if it cannot start on this Mac:

   ```bash
   sh "<skill_dir>/scripts/howlbox.sh" install --replace
   ```

3. If it still does not open, look into [the log](#the-log).

## The log

What went wrong is noted in `~/Library/Application Support/Howlbox/panel.log`: when, with which app and what kind of error, and nothing that was said. With the user's leave, read it. If it does not help, the [issues](https://github.com/MidnightDarling/howlbox/issues) are the place to ask.

## Looking around with made-up data

```bash
open "/Applications/Howlbox.app" --args --mock --language=en
```

`zh-CN`, `zh-TW` and `de` work as well. This reads nothing and saves nothing. An open panel has to be put away first.
