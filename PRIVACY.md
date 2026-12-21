# Privacy

Howlbox shows you what your own AI agents said and how much of your own plans you have used, on your own computer. This page says what it reads, what it keeps and where, as the code does it today.

The program has not been renamed yet, so its folder and files still say `AgentInbox`.

## In short

- **Nothing is collected about you.** No statistics, no crash reports, no install number. We run no server, so there is nowhere for anything to be sent.
- **This version does not go online.** No part of the program opens a network connection, and the web panel carries its own fonts instead of fetching them. It does not look for updates either.
- **Connect before read.** The web panel reads an app's records only after you connect that app, on its first run or in its setup view.
- **Asking a vendor is off until you switch it on, app by app.** Where a usage figure exists only on the vendor's side, the vendor's own tool is run for it, and only after you allowed it for that app. Howlbox never reads another program's saved login and never presents itself as another program.
- **Your data stays on your computer**, in one folder that you can open, copy or delete.

**Planned, not built yet: a notice for new versions.** The panel will look at this repository's public release page on GitHub, at most once a day, to learn the newest version number. It will be on unless you switch it off. It will send nothing about you or your computer; as with any visit to that page, GitHub sees that a request was made. This page changes in the same pull request that adds it.

## What is read

Howlbox reads the records that these desktop apps already keep on your computer, to find the replies their agents finished and, for GPT, a question that waits for your choice: GPT (Codex desktop), Antigravity, Claude Code, ZCode, Kimi desktop, Hermes and Grok Bot. The original panel's manual lists the Windows paths under [Privacy and removal](docs/original-panel.md#privacy-and-removal). On macOS the same records sit in your home folder and in `~/Library/Application Support`.

- The records are only read. Howlbox never writes to another app's files, and it opens another app's database read-only.
- It reads no password, token, keychain entry or browser cookie.
- Of Claude Code, only conversations are shown. A Claude that another conversation started in the background, to do something for it, writes a record of the same kind; its replies are not taken in.
- Hermes keeps one record for its default agent and one for each further agent (profile) in its `profiles` folder; Howlbox reads all of them. For each agent that replied, the web panel also reads the look you gave it in Hermes, from that agent's `profile.yaml` (only its color and whether it is a picture or a shape) and `assets/avatar.png`, to show its name and face beside its replies. The picture is held in memory while the panel runs and is not copied into Howlbox's folder.
- For each bot of Grok that replied, the web panel reads the look Grok's own list gives it and, where it was given a photo, the copy of that photo Grok keeps on your computer (`roster-avatars`).
- With "mark as read when viewed in the original app" on, it also reads what each app records about which conversation you opened.
- On its first run the web panel names the apps that have records on this computer, so that you can connect them. To know which, it only asks whether each app's records are there. It opens none of them until you connect that app.
- The web panel also reads the text art in your gallery folder, to show one piece when it starts and to hang them all in its hall. The folder is `~/Library/Application Support/Howlbox/gallery` on macOS and `%LOCALAPPDATA%\Howlbox\gallery` on Windows, or the one named by `HOWLBOX_GALLERY_DIR`. Pieces are read as plain text; a page put into that folder is never run.
- On Windows, small helper scripts look at the other app's own window to select the conversation you clicked and to see whether a GPT question is still on screen. They never answer a question for you.

## The two panels differ

There are two panels in this repository, and they do not treat your apps the same way.

| | Web panel (`panel/`), the main one | Qt panel (`inbox.pyw`), Ming's original |
| --- | --- | --- |
| At first start | Reads none of your apps' records. It looks whether each app's records are there, to name the apps you can connect, and opens no record until you connect one | Reads all seven apps |
| An app you untick | Is no longer read. A second web panel open on the same folder stops at its next look at the records, normally within a few seconds; if the settings file cannot be read just then, as soon as it can be read again, and until then it asks no vendor for usage | Is hidden, with no sound and no badge, but its records are still read and kept |
| Usage figures | Shown for the apps you ticked | Not shown |

One thing to know when moving from the Qt panel to the web panel: at its first start the web panel takes over the settings the Qt panel saved, including which apps were ticked there. Those apps count as connected from the start. That is on purpose: an upgrade does not make you connect your apps again. Permission to ask a vendor for usage is not taken over; it stays off until you switch it on.

## Usage figures

Only the web panel shows usage.

- **Claude** is read from records on your computer: the usage history Claude desktop keeps and, if you set that up yourself, the limits Claude Code hands to a status line command (`five_hour`, `seven_day` and, behind a gateway with a cap, `spend_limit`). Only the figures and their times are taken.
- **GPT** is read from the limits Codex writes into its own local session logs without going online. If the `codex` command-line tool is installed, Howlbox also offers an opt-in switch (in the usage view and on the first run) to ask `codex app-server` (`account/rateLimits/read`) under Howlbox's own client name and show whichever reading is fresher. Howlbox never opens `~/.codex/auth.json` and never starts a conversation turn.
- **Antigravity** keeps no usage on your computer. Its own command-line tool, `agy`, can ask Google for it. Howlbox offers a switch for this only if that tool is installed, in the usage view and, on the first run, as a line of its own where Antigravity is connected; the switch is off.
- **When a vendor's tool is asked** (`agy` or `codex`, once you switch it on for that app): Howlbox runs the tool when the panel starts, after a new reply from that app or when you press the refresh button on its usage card (never closer than fifteen seconds apart), and otherwise at most once every five minutes. Each tool goes online with its own login; Howlbox sends nothing itself and does not read that login. Unticking an app takes the permission back, and ticking it again asks you again.
- **The last seven days** of Claude and GPT are added up from the token counts that Claude Code and Codex write into their session records on your computer. Only the counts, their time and the name an answer goes by are taken; the sums are kept in memory and written nowhere. Nothing goes online for this.
- **The other apps** show no usage.

## What is kept, and where

Everything Howlbox keeps is in one folder:

| System | Folder |
| --- | --- |
| macOS | `~/Library/Application Support/AgentInbox` |
| Windows | `%LOCALAPPDATA%\AgentInbox` |

| File | What is in it |
| --- | --- |
| `inbox.sqlite` | For each reply: which app, the conversation's identifier and title, the first 220 characters of the reply, the time, and whether you have read it. The web panel drops a read reply once it is older than 30 days and its app has 100 newer ones; with "All" chosen in setup it drops none. The original panel, when it runs on the same folder, drops read replies beyond the newest 100 of an app whatever their age. Unread ones are kept. The reply that is open in the web panel is also held in memory, and written nowhere else, until you shut it, open another or disconnect its app, so that it leads to its conversation after it was dropped. For Hermes, also the name of each agent whose record it has read and, while one cannot be read or is not there, the time from which it has to be read again. An agent's name stays there after its record is gone, until you delete the folder |
| `panel.json`, `settings.json` | Your settings, for the web panel and the Qt panel |
| `panel.lock` | Web panel only: always empty. It is held for a moment while the settings are written, so that two open panels do not write them at once |
| `panel.log`, `events.log` | Warnings and errors: when, which app, what kind of error; the Qt panel also notes where in its code an error happened |
| `wake-last.txt` | Web panel only: the name of the piece the wake screen showed last |
| `wake-seen.json` | Web panel only: which of your own gallery pieces the wake screen has shown, each as a fingerprint of the file's content (the art itself is not copied) |
| `first-run-seen.txt` | Web panel only: a note that its first run was seen |
| `claude-usage.json` | Only if you set up the status line command: Claude's usage limits and when they were recorded |
| `icons/` | Qt panel only: icons taken from the apps installed on your computer |

Outside that folder, "start when I sign in" in the Qt panel adds one start-up entry for your user account, and removes it when you turn it off. The gallery folder named above is separate: the `howl` plugin puts pieces there, and the hall can open it for you, making it first if it is not there.

On macOS the web panel is drawn by the system's own web engine, which makes two folders of its own for whatever program uses it: `~/Library/Caches/io.github.midnightdarling.howlbox` and `~/Library/WebKit/io.github.midnightdarling.howlbox` for Howlbox.app, and the same two under the name `org.python.python` when the panel is run from source. What is in them is the web engine's own housekeeping: the page itself keeps nothing between two starts and fetches nothing.

To start over, quit the program and delete the folder. The web panel's `--data=FOLDER` option keeps everything in a folder you name instead.

The app for macOS can check itself (`--self-check`; its build uses that). Shown a data folder, it copies the history, what the database keeps beside it while it is being written, and the two settings files into a temporary folder, looks at the copies and removes them again. It writes nothing into the folder you named, and it tells figures only, never what a reply says.

## What this does not do

This is your own data on your own computer, and Howlbox treats it that way.

- The folder is not encrypted. Anyone who can open the files of your user account can read it, just as they can read the records the apps themselves keep.
- There is no lock, no hidden mode and no automatic wiping. History stays until you delete it.
- When you run a vendor's tool through the switch above, what that tool sends is between it and its vendor.

When you report or fix a problem, do not attach your database, your transcripts or screenshots of real conversations.

## If this page is wrong

Every sentence here is meant to describe the code as it is. If you find one that does not, that is a bug: please open an issue. If the code breaks one of the promises in [In short](#in-short), report it as [SECURITY.md](SECURITY.md) says instead. The rules contributors follow to keep it true are in [CONTRIBUTING.md](CONTRIBUTING.md#product-rules).
