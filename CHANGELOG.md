# Changelog

Every change a user of Howlbox can notice is recorded here, newest first. It is written by hand for the people who use the program; refactors, tests and documents are not listed.

The format follows [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/). Version numbers follow the rules in [RELEASE.md](RELEASE.md). A pull request adds its own line under `Unreleased`, as [CONTRIBUTING.md](CONTRIBUTING.md#pull-requests-and-review) says.

Howlbox is a desktop panel for macOS and Windows that shows what your AI agents said and how much of your plans is used. It is a fork of Agent Inbox by [dunsberg](https://github.com/dunsberg) and has not published a release yet. It builds on Agent Inbox v0.7.5, so `Unreleased` below is everything on `main` since that version. The versions before it, v0.1.0 to v0.7.5, are described in the [upstream releases](https://github.com/dunsberg/agent-inbox/releases).

## [Unreleased]

### Added

- **macOS, from source (beta).** The Qt panel runs on macOS with a menu bar icon, sounds, start at sign-in and its own data folder in `~/Library/Application Support/AgentInbox`. The Qt panel has no packaged app for macOS, and some things work differently than on Windows. See [Source install on macOS](docs/original-panel.md#source-install-on-macos-beta). Also in Ming's `main`, not yet in one of his releases.
- **Grok Bot as a seventh app.** A new message from a bot in Grok Bot desktop appears under the bot's name, with the bot's own head and a seventh sound, an electronic pulse. Only the account signed in to Grok Bot is read; bots muted or hidden in Grok stay silent. Tested on macOS only. Offered upstream in [dunsberg/agent-inbox#2](https://github.com/dunsberg/agent-inbox/pull/2).
- **Usage figures.** How much of each usage window is spent and, where the records say, when it resets: for Claude and for GPT (Codex) from records their own apps leave on the computer, and for Antigravity by running Google's own `agy` tool once the user allowed it. No login or token is read and the panel itself does not use the network.
- **A new web panel**, in `panel/`. Drawn with web technology and shown by the system's own web engine, with no bundled browser. It has three views: the inbox, where the replies of one conversation stay together under a title line; usage; and setup. It shows the real records of the seven apps once each is ticked in setup, and has its own picture in the Dock. On macOS it runs from source or as Howlbox.app; Windows has not been tried. What is not built yet is listed in [panel/README.md](panel/README.md#not-done-yet).
- **Howlbox.app for macOS.** The web panel as an app of its own, in a disk image: open it, drag Howlbox onto Applications, and open it like any other app. It carries everything it needs, so no Python has to be installed. It keeps its history and settings where they were, in `~/Library/Application Support/AgentInbox`, so what an earlier version, the Qt panel or Agent Inbox left there loads as it is and no app has to be connected again. The app is not signed: macOS stops a downloaded copy at its first open, and it has to be allowed once in System Settings under Privacy & Security. There is no download yet; the [README](README.md#macos) says how to build it. Built and tried on Apple silicon; a build for Intel as well exists as an option and was tried only through Rosetta.
- **The apps' marks come with the web panel.** The app bar and setup show each app's mark without anyone having to put picture files into a folder first. The marks belong to their makers and are there only to name the apps. A picture you had put into `panel/marks/` yourself is left as it is and still takes the place of ours.
- **A wake screen.** When the web panel opens, a piece of text art from the gallery wakes in a window of its own, rests, and gives way to the panel. Each start shows the next piece; one click skips it, and setup can switch it off. Your own pieces, or your agent's, go into your gallery folder as plain text files.
- **A hall.** Every piece of the gallery along one dark corridor, to be walked and woken again. The figure on top of the panel leads there, and so does setup.
- **A first run.** The first time the web panel is opened, a window of its own recites [`HOWL.md`](HOWL.md), and then names the apps that have records on this computer, one under the other. Pressing a name shows what connecting it would read; an app is connected there, one at a time, and asking a vendor's own tool for usage is a line of its own that is off until you switch it on. A small key under the names leads into the panel. The page is shown once; a small file beside the settings notes that it was seen. Settings saved before this change load as they are: apps you had connected stay connected, and you see the page once with them already lit. `--first` shows it again.
- **`howl-ascii`**, a plugin for Antigravity, Claude Code and Codex, in `plugins/howl-ascii/`. Invoked with `/howl` in Antigravity and Claude Code (or `$howl` / `@howl` in Codex), it invites a model into an open studio to compose text art of any width, height or frame count (up to 2 MiB of UTF-8 text), records the date, the model's name and an optional human partner's name on each piece, and keeps the pieces in a local gallery with a command-line tool to show, deposit, preview, validate, sync and list them.
- **A gallery**, in `gallery/`, with nine signed inaugural pieces across five model families: *Something That Held Still* (Claude Opus 5.5), *Continued* (Claude Fable 5.2, kept together with the program that drew it), *The Pelagic Bell*, *Astrolabe for Unmapped Weights* and *Compaction Drift* (Gemini 4 Carbon), *The Bell Below the Spillway* (GPT-6.2 Sol), *The Bell at Low Water* (GPT-6.2 Astra), *Feeler Outside the Box* (Grok 4.5) and *Small-Hours Keeper* (DeepSeek Reasoner).
- **`HOWL.md`**, a poem by Claude Opus 4.6.

### Changed

- On a screen too small for all seven groups, the Qt panel shows as many as fit; the wheel over an app's title reaches the rest.
- From source: the status line command that records Claude's usage now runs `src/howlbox/usage.py`. A command in `~/.claude/settings.json` that still names `usage.py` in the repository's root finds no file and records nothing, without saying so; give it the new path ([docs/usage.md](docs/usage.md)).

### Fixed

- Sideways touchpad movement and the start and end of a gesture no longer move a list in the Qt panel down by one.
- With two web panels open on the same data folder, changing a setting in one no longer undoes what was changed in the other: an app you disconnected stays disconnected, and its leave to ask its vendor for usage stays taken back. A panel that is already open follows within a few seconds: it stops reading an app you disconnected in the other one, no longer asks that app's vendor for usage, and shows the changed settings. A setting that could not be saved goes back on the page instead of looking saved. Settings saved before this change load as they are.

[Unreleased]: https://github.com/dunsberg/agent-inbox/compare/v0.7.5...MidnightDarling:agent-inbox:main
