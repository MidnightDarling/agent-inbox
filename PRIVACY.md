# Privacy

Howlbox shows you what your own AI agents said and how much of your own plans you have used, on your own computer. This page says what it reads, what it keeps and where, as the code does it today.

## In short

- **Nothing is collected about you.** No statistics, no crash reports, no install number. We run no server, so there is nowhere for anything to be sent.
- **It goes online for one thing: to learn whether a newer version is out.** Once a day it asks GitHub for the number of the newest release, and tells nothing about you. This is on until you switch it off in setup; see [Looking for a newer version](#looking-for-a-newer-version). No other part of the program opens a network connection, and the web panel carries its own fonts instead of fetching them.
- **Connect before read.** The web panel reads an app's records only after you connect that app, on its first run or in its setup view. After an upgrade, what was connected before counts as connected. Coming from Agent Inbox, that is every app its panel showed.
- **Asking a vendor is off until you switch it on, app by app.** Where a usage figure exists only on the vendor's side, the vendor's own tool is run for it, and only after you allowed it for that app. Howlbox never reads another program's saved login and never presents itself as another program.
- **Your data stays on your computer**, in one folder that you can open, copy or delete. After an upgrade the folder of the earlier version lies beside it, until you delete that one yourself; see [Upgrading](#upgrading).

## What is read

Howlbox reads the records that these five desktop apps already keep on your computer, to find the replies their agents finished and, for GPT, a question that waits for your choice: GPT (Codex desktop), Antigravity, Claude Code, Hermes and Grok Bot. On Windows those records sit in your home folder, `%APPDATA%` and `%LOCALAPPDATA%`; on macOS they sit in your home folder and in `~/Library/Application Support`.

- The records are only read. Howlbox never writes to another app's files, and it opens another app's database read-only.
- It reads no password, token, keychain entry or browser cookie.
- Of Claude Code, only conversations are shown. A Claude that another conversation started in the background, to do something for it, writes a record of the same kind; its replies are not taken in.
- Hermes keeps one record for its default agent and one for each further agent (profile) in its `profiles` folder; Howlbox reads all of them. For each agent that replied, the web panel also reads the look you gave it in Hermes, from that agent's `profile.yaml` (only its color and whether it is a picture or a shape) and `assets/avatar.png`, to show its name and face beside its replies. The picture is held in memory while the panel runs and is not copied into Howlbox's folder.
- For each bot of Grok that replied, the web panel reads the look Grok's own list gives it and, where it was given a photo, the copy of that photo Grok keeps on your computer (`roster-avatars`). To find that list it reads which Grok account is signed in. Some of the files beside the list say only in their first line what they are, so it reads that line of each of them, also where another account left the file. The line is a name made of identifiers and holds nothing anyone said. These names are held in memory until Howlbox quits, and written nowhere.
- With "Mark seen replies as read" on, as it is until you switch it off in setup, it also reads what each app records about which conversation you opened. For Claude it also looks for the lines you wrote yourself in a conversation with something unread, and takes only when you wrote them. On macOS, while a reply of Claude is unread, it also looks at the first lines of a conversation that was begun since you last turned to one, whether or not anything in that one is unread, and takes only who began it. It then asks the system every few seconds which app is in front and, while that is Claude, where the pointer is and which shape it has, where the windows on the screen lie and to which program each belongs, and when the keyboard, the mouse or the trackpad was last used. From that it takes only whether the pointer is in the text box of Claude's window, and when you last used the computer while it was. It needs no permission for this, and it is not told what you type, what is on the screen or what a window is called. The answers are held in memory only, at the longest until Howlbox quits, and written nowhere.
- On its first run the web panel names the apps that have records on this computer, so that you can connect them. To know which, it only asks whether each app's records are there. It opens none of them until you connect that app.
- The web panel also reads the text art in your gallery folder, to show one piece when it starts and to hang them all in its hall. The folder is `~/Library/Application Support/Howlbox/gallery` on macOS and `%LOCALAPPDATA%\Howlbox\gallery` on Windows, or the one named by `HOWLBOX_GALLERY_DIR`. Pieces are read as plain text; a page put into that folder is never run.
- On Windows, small helper scripts look at the other app's own window to select the conversation you clicked and to see whether a GPT question is still on screen. They never answer a question for you. With "Mark seen replies as read" on, and while a reply of Claude or a question of GPT is unread, Howlbox also asks Windows every few seconds which window is in front. Where that is Claude's, it reads the window's title, which is the name of the conversation, to know whether you are looking at the one with the reply.

## Upgrading

Agent Inbox and Howlbox 1.0.0 kept their data in a folder called `AgentInbox`. Where one lies beside `Howlbox`, and Howlbox has no history and no settings of its own yet, as at its first start, it copies these files over from there: `inbox.sqlite`, `panel.json`, `settings.json`, `wake-last.txt`, `wake-seen.json`, `first-run-seen.txt` and `claude-usage.json`. From its copy of the history it takes out the replies of ZCode and Kimi, which it no longer reads.

**The old folder is not changed, and it is not removed.** It keeps its copy of your history and settings until you delete it yourself.

Where there is a `settings.json` from Agent Inbox and no `panel.json`, Howlbox goes by that one until you change a setting. The apps Agent Inbox showed then count as connected and are read from the first start on.

Permission to ask a vendor's tool for usage is never assumed. Where you had switched it on for an app in an earlier Howlbox, which kept its `panel.json` in the `AgentInbox` folder too, it stays on for that app; for every other app it stays off until you switch it on. The `settings.json` of Agent Inbox holds no such permission, so nothing is switched on from there.

## Looking for a newer version

Once a day, while it is running, the panel asks GitHub where this address leads: `https://github.com/MidnightDarling/agent-inbox/releases/latest`. It is the public address of Howlbox's newest release, and it leads to a page whose own address ends in the version's number. That number is all the panel takes from it; the page itself is not fetched.

- **What GitHub is told.** Which address is asked for, and that a program called Howlbox asks. The request names neither your version of Howlbox nor your language, holds nothing that would tell you from anybody else, and neither brings a cookie nor keeps one. Because a Mac and a Windows computer each ask in the way of their own system, GitHub could tell those two apart. As with any visit to a page, it also sees the internet address the request comes from, and when.
- **When.** For the first time a day after the first start, so that there is time to switch it off. After an answer the panel lets a day go by before it asks again, however often it is started. Where GitHub could not be reached, it tries again every hour until it has an answer. At the foot of setup you can also look for yourself: that asks at once, though not again within fifteen seconds of an answer.
- **What comes of it.** Where a newer version is out, a small word lights up at the top of the open panel. Nothing is downloaded and nothing is installed. From there you can open the address above in your browser, or skip that version: the word then goes out, and lights up again only for the version after it. At the foot of setup a newer version that is known stays named, and a press there opens the same address.
- **Switching it off.** The switch is in setup, under General. Switched off, the panel never looks by itself, and no word lights up at its top. At the foot of setup you can still look for yourself.

## Usage figures

- **Claude** is read from records on your computer: the usage history Claude desktop keeps and, if you set that up yourself, the limits Claude Code hands to a status line command (`five_hour`, `seven_day` and, behind a gateway with a cap, `spend_limit`). Only the figures and their times are taken. If the command-line `claude` is installed, Howlbox also offers a switch, off until you turn it on (in the usage view and on the first run), to ask it for your plan's limits as they are now, and shows for each limit whichever reading is fresher. Howlbox starts the program as you installed it, in an empty folder and with your own settings for it, except that it runs none of your hooks and MCP servers. It gives it no prompt, and no conversation is recorded. Claude Code also deletes old conversations by itself, once it has run for a few seconds: those older than 30 days, or than the period you set for it. So that none of yours goes because Howlbox asked, Howlbox starts it with a period of ten years; only a period your organization has set goes before that. When it is greeted, the program also names the account it is signed in to; Howlbox looks only at whether there is one, and keeps nothing of it. It never opens the login that `claude` keeps for itself. Of the answer it keeps the limits, their reset times and, for the limit of a single model, that model's name.
- **GPT** is read from the limits Codex writes into its own local session logs without going online. If the `codex` command-line tool is installed, on its own or, on a Mac, as part of the ChatGPT app, Howlbox also offers an opt-in switch (in the usage view and on the first run) to ask `codex app-server` (`account/rateLimits/read`) under Howlbox's own client name and version, and show whichever reading is fresher. Howlbox never opens `~/.codex/auth.json` and never starts a conversation turn.
- **Antigravity** does not keep its limits on your computer. Its own command-line tool, `agy`, can ask Google for them. Howlbox offers a switch for this only if that tool is installed, in the usage view and, on the first run, as a line of its own where Antigravity is connected; the switch is off.
- **When a vendor's tool is asked** (`agy`, `claude`, `codex` or `grok`, once you switch it on for that app): Howlbox runs the tool when the panel starts, after a new reply from that app, when you come to look at the usage view and that app's figure is more than a minute old, or when you press the refresh button on its usage card (never closer than fifteen seconds apart), and otherwise at most once every five minutes. A question that failed is put again after half a minute, and then at doubling intervals up to those five minutes. Each tool goes online with its own login; Howlbox sends nothing itself and does not read that login. What the tool told last is kept in Howlbox's folder (see [What is kept, and where](#what-is-kept-and-where)), so that the next start can show it while the tool is asked again. Unticking an app takes the permission back and deletes that file, and ticking it again asks you again.
- **The last seven days** of Claude, GPT and Antigravity are added up from the token counts that Claude Code, Codex and Antigravity write into their session records on your computer. Of Claude Code's and Codex's, only the counts, their time and the name an answer goes by are taken. Of Antigravity's, which are a log beside each conversation and one for each subagent, only the counts, their time and the model's name are taken; its list of conversations tells which of the logs are of a conversation of yours. To notice when a log was written anew, its number on the disk, its size and when it was last written are held, and the length and a fingerprint of the last line read, not the line. All of this is kept in memory and written nowhere. Nothing goes online for this, and it needs no switch: it is part of reading a connected app.
- **Grok** is read from a record that Grok Bot keeps on your computer beside its list of bots: how much of the week was used when Grok Bot last looked that up, when that was, and when the week resets. From the same record Howlbox takes whether your plan has a weekly limit for Grok Bot, whether it is a trial and whether you have a seat in a team, to know if there is a figure to show. The record is found in the same way as the list of bots, which is described above. No one is asked and nothing goes online for this, and it needs no switch: it is part of reading a connected app. The figure is held in memory and written nowhere. If the command-line `grok` is installed, Howlbox also offers a switch, off until you turn it on (in the usage view and on the first run), to ask it for your plan's allowance as it is now. Howlbox starts the program as you installed it, in an empty folder, and first asks only which version it is. One older than 1.0.116 is asked nothing else, because some of those delete old conversations as soon as they run, nor is another program that happens to have this name. Howlbox gives it no prompt and begins no conversation. It tells `grok` not to update itself meanwhile, and not to clear away the copies of projects it made for conversations. What `grok` does whenever it starts, it does then too: it writes its own log and caches, clears away files of its own from an older version, and drops the answers you gave to its questions for permission in a project once they have not changed for 30 days. Howlbox never sees the login that `grok` keeps for itself. The answer also names your plan and what you spent beyond it; of all that Howlbox keeps only how much of the allowance is used, for which time it is, and when it resets.
- **Hermes** shows no usage.

## What is kept, and where

Everything Howlbox keeps is in one folder:

| System | Folder |
| --- | --- |
| macOS | `~/Library/Application Support/Howlbox` |
| Windows | `%LOCALAPPDATA%\Howlbox` |

After an upgrade the folder `AgentInbox` beside it still holds what the earlier version kept there ([Upgrading](#upgrading)).

| File | What is in it |
| --- | --- |
| `inbox.sqlite` | For each reply: which app, the conversation's identifier and title (for a conversation of Claude without one, the name of its folder), the first 220 characters of the reply, the time, and whether you have read it. A question of GPT that waits for your choice is kept like a reply. The panel drops a read reply once it is older than 30 days and its app has 100 newer ones; with "All" chosen in setup it drops none. Unread ones are kept. The reply that is open in the panel is also held in memory, and written nowhere else, until you shut it, open another or disconnect its app, so that it leads to its conversation after it was dropped. For Hermes, also the name of each agent whose record it has read and, while one cannot be read or is not there, the time from which it has to be read again. An agent's name stays there after its record is gone, until you delete the folder. For each app, when Howlbox first and last looked at its records |
| `panel.json` | Your settings, with the version you chose to skip, if any (as long as there is only a `settings.json` that came from Agent Inbox, Howlbox goes by that one, and it never writes into it) |
| `panel.lock` | Always empty. Held for a moment while the settings, `update.json` or what a vendor's tool told last are written, so that two open panels do not write them at once |
| `panel.log` | Warnings and errors: when, which app, what kind of error. Where the record of one of Hermes's agents could not be read, also that agent's name; where a piece of the gallery could not be shown, the name of its file |
| `update.json` | When to look for a newer version next, and the number of the newest one known |
| `wake-last.txt` | The name of the piece the wake screen showed last |
| `wake-seen.json` | Which of your own gallery pieces the wake screen has shown, each as a fingerprint of the file's content (the art itself is not copied) |
| `first-run-seen.txt` | A note that the first run was seen |
| `claude-usage.json` | Only if you set up the status line command: Claude's usage limits and when they were recorded |
| `antigravity-usage.json`, `claude code-usage.json`, `gpt-usage.json`, `grok-usage.json` | Only while that app may ask its vendor: what the vendor's tool told last, which is how much of each usage window is used, when it resets and when that was told. Deleted when you untick the app |

Your gallery is the folder `gallery` inside it, unless you named another one: the `howl` plugin puts pieces there, and the hall can open it for you, making it first if it is not there.

On macOS the web panel is drawn by the system's own web engine, which makes two folders of its own for whatever program uses it: `~/Library/Caches/io.github.midnightdarling.howlbox` and `~/Library/WebKit/io.github.midnightdarling.howlbox` for Howlbox.app, and the same two under the name `org.python.python` when the panel is run from source. What is in them is the web engine's own housekeeping: the page itself keeps nothing between two starts and fetches nothing.

To start over, quit the program and delete the folder. **Take `gallery` out of it first if you want to keep your pieces.** If a folder `AgentInbox` lies beside it, delete that one as well, unless you still use Agent Inbox: Howlbox would copy it again at its next start. The web panel's `--data=FOLDER` option keeps the history and the settings in a folder you name instead; your gallery and what the status line command records stay where they are.

The app for macOS can check itself (`--self-check`; its build uses that). Shown a data folder, it copies the history, what the database keeps beside it while it is being written, and the two settings files into a temporary folder, looks at the copies and removes them again. It writes nothing into the folder you named, and it tells figures, your settings and which apps are connected, never what a reply says.

## What this does not do

This is your own data on your own computer, and Howlbox treats it that way.

- The folder is not encrypted. Anyone who can open the files of your user account can read it, just as they can read the records the apps themselves keep.
- There is no lock and no hidden mode. Only old replies you have read are dropped, as the table says; everything else stays until you delete it.
- When you run a vendor's tool through the switch above, what that tool sends is between it and its vendor.

When you report or fix a problem, do not attach your database, your transcripts or screenshots of real conversations.

## If this page is wrong

Every sentence here is meant to describe the code as it is. If you find one that does not, that is a bug: please open an issue. If the code breaks one of the promises in [In short](#in-short), report it as [SECURITY.md](SECURITY.md) says instead. The rules contributors follow to keep it true are in [CONTRIBUTING.md](CONTRIBUTING.md#product-rules).
