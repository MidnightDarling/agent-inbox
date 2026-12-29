---
name: howlbox-guide
description: This skill should be used when the user asks to "install Howlbox", "set up Howlbox", "update Howlbox" or "uninstall Howlbox", says that Howlbox "won't open" or "shows nothing" or that "Apple could not verify" it, asks how to connect an app to it or what it reads, sends nothing but a link to its repository, or says 装 Howlbox, Howlbox 打不开, 更新 Howlbox, 卸载 Howlbox, Howlbox 怎么用, Howlbox installieren, Howlbox lässt sich nicht öffnen. It puts the Howlbox desktop panel on the user's Mac and leads them through the steps only they can take. Not for work on Howlbox's own code. Making art for its gallery belongs to the howl skill.
license: MIT
compatibility: The packaged app needs a Mac with Apple silicon. Needs a shell and access to github.com.
---

# Howlbox guide

Howlbox is a small desktop panel that shows what the user's AI agents have said and how much of their plans is used. Many who ask for it have never opened a terminal.

## How to lead

- Speak the user's language, in everyday words. Say the next step and none of those after it, then ask what they see and go on from their answer.
- Call a button by what is written on it. These pages name the buttons in English, but the panel may speak another language: see [What the buttons say](#what-the-buttons-say). Where the user speaks another language than the panel, add what the word means.
- Never hand over commands to type that can be run here.
- Leave to the user what is theirs to decide: whether they trust the app, typing a password, pressing **Open Anyway**, which apps Howlbox may read, and every switch in its setup, such as starting at login. Lead them to the place and say what it does, but neither press for them nor write into Howlbox's settings. Howlbox promises to read nothing until its user connects it, and a guide that connects for them breaks that promise.

## 1. Look

Installing, updating and opening Howlbox on a Mac begin here. On Windows or Linux go to [Other computers](references/other-computers.md), and for anything else, such as removing it or an empty inbox, to [When they ask for more](#when-they-ask-for-more).

```bash
sh "<skill_dir>/scripts/howlbox.sh" look
```

`<skill_dir>` is the folder this file lies in. If this file was read on the web, fetch [the script](https://raw.githubusercontent.com/MidnightDarling/howlbox/main/plugins/howlbox-guide/skills/howlbox-guide/scripts/howlbox.sh) into a new folder made with `mktemp -d`, and read it before running it.

`look` changes nothing. It goes online, and so does `install`, which also writes into the Applications folder. Where commands run in a sandbox, ask for leave to run these two outside it.

Go by the first row that fits:

| It says | Go on with |
| --- | --- |
| An Intel Mac | [Other computers](references/other-computers.md) |
| `newest release: could not be asked` and `installed: no` | GitHub cannot be reached from here. Say so, and stop |
| `installed: no`, also when the user has only opened the copy in Downloads | [Install](#2-install) |
| An installed version newer than `newest release` | It was never released. Ask where it came from. If they neither built it nor were given it to try, advise against opening it. With their yes, move it to the Trash and [install](#2-install) the release |
| `marked: yes`, and the user cannot open it | [When macOS stops it](references/when-macos-stops-it.md) |
| An installed version older than `newest release`, or `unknown` | [Updating](references/updating-and-removing.md#updating) |
| Anything else | [Open it together](#3-open-it-together) |

## 2. Install

Say what comes, in a few plain words, and ask whether to go on:

- Which version, and how much there is to fetch, as `look` said. It comes from its releases on GitHub and goes into the Applications folder.
- Howlbox is open source, at [github.com/MidnightDarling/howlbox](https://github.com/MidnightDarling/howlbox). Neither Apple nor anybody else has vouched for the finished app. Ask whether they trust it: macOS puts that question when a browser saved the app, but not when this script fetched it.

With their yes:

```bash
sh "<skill_dir>/scripts/howlbox.sh" install
```

On a slow network it can take minutes. Give the command that time, or run it in the background: where the connection breaks off it goes on by itself, but once stopped it begins again.

It compares the download with the checksum published beside it, looks at the app's seal, has the app check itself, and only then puts it in place. No password is needed. Checksum and seal show that the app arrived whole. They do not show who made it or whether it can be trusted, so do not say that it was verified or found safe.

The script ends with 0 when Howlbox is in its place. With any other code, what was there before is still there:

| Exit code | What to do |
| --- | --- |
| 3 | The app does not run on this computer: [Other computers](references/other-computers.md) |
| 4 | An older version is there: [Updating](references/updating-and-removing.md#updating) |
| 5 | Howlbox is running. Ask the user to put its panel away, and run the script again |
| 6 | It could not be fetched. Try once more, then say that GitHub cannot be reached from here |
| 7 | What came is not what was released. Do not install it another way. Tell the user, and point them to the [issues](https://github.com/MidnightDarling/howlbox/issues) |
| 8 | It does not start on this Mac, or could not be put in place. What the script said tells what to do |
| 9 | The Howlbox that is there calls itself newer than any release: see the table under [Look](#1-look) |

## 3. Open it together

If `look` said `opened before: no`, say only this much first: a dark window will recite a poem, *HOWL*, without a sound and for almost two minutes, and Howlbox has not read anything yet. Otherwise say that a piece of text art wakes first, and that a click goes past it.

```bash
open "/Applications/Howlbox.app"
```

Use the folder the script named, if it was another one. Ask what they see, and go on from there:

| They see | Tell them |
| --- | --- |
| The poem | It goes on by itself. <kbd>Esc</kbd>, or **Skip** at the bottom right, goes past it |
| Names of apps, one under the other, perhaps with a sheet open beside the first | These apps have records on this Mac. A press on a name shows, line by line, what Howlbox would read of it, and **Connect** connects it. Which ones, if any, is up to them |
| **LISTEN**, spelled in dots under the names | It leads into the panel, but can be pressed only once an app is connected. With none connected, **Skip** at the bottom right leads there (up to 2.0.0 it says **Not now**) |
| **LISTEN** and no names | None of the apps Howlbox reads has records on this Mac. **LISTEN** leads into the panel all the same |
| A panel at the top right of the screen, headed HOWL INBOX or HOWL SETUP (AGENT, not HOWL, up to 2.0.0) | This is Howlbox, and they are done. It begins with SETUP as long as no app is connected |
| A notice from macOS | [When macOS stops it](references/when-macos-stops-it.md) |
| Nothing | Run `look` again. With `running: yes`, the window may be on another screen or desktop. With `running: no`, see [It does not open](references/using-it.md#it-does-not-open) |

Finish with what they need tomorrow: Howlbox is in Applications, and the rightmost of the three small lights at the top of the panel puts it away, which also ends it. If the panel does not speak the user's language but could, say so: clicks on the second word at its top turn it to **SETUP**, and **Language** is there, from 2.1.0 on under **Look**. Offer the rest without reading it out.

## What the buttons say

Howlbox speaks English, Simplified and Traditional Chinese, and German. Until the user chooses one in its setup:

- From version 2.1.0 on it speaks the first of the Mac's languages that is among these, and English if none is.
- Before 2.1.0 it always spoke English, and knew no Traditional Chinese. After an update, whoever changed anything in setup then keeps the language they had.

| English | 简体中文 | 繁體中文 | Deutsch |
| --- | --- | --- | --- |
| Connect | 连接 | 連接 | Verbinden |
| Open conversation | 打开对话 | 打開對話 | Unterhaltung öffnen |
| Language | 语言 | 語言 | Sprache |
| Look | 外观 | 外觀 | Aussehen |
| Start at login | 登录后自动启动 | 登入後自動啟動 | Bei der Anmeldung starten |
| Agents | Agent | Agent | Agents |

What is spelled in dots, such as **LISTEN**, **INBOX** and **SETUP**, is the same in all of them. So is **Skip**, at the bottom right of the first run.

## When they ask for more

- [Using it](references/using-it.md): the panel's views, connecting more apps, usage, starting at login, an empty inbox, and an app that does not open.
- [When macOS stops it](references/when-macos-stops-it.md): the notice that Apple could not verify the app, and what never to do about it.
- [Updating and removing](references/updating-and-removing.md): what is kept, and where their data lies.
- [Other computers](references/other-computers.md): Intel Macs, Windows and Linux.

What Howlbox reads, keeps and sends is written down in [PRIVACY.md](https://github.com/MidnightDarling/howlbox/blob/main/PRIVACY.md). What these pages leave open, answer from there, not from memory.
