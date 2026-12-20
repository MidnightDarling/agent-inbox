# Changelog

Every change a user of Howlbox would notice is recorded here, newest first.

The format follows [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/). Version numbers follow the rules in [RELEASE.md](RELEASE.md). A pull request adds its own line under `Unreleased`, as [CONTRIBUTING.md](CONTRIBUTING.md#pull-requests-and-review) says.

Howlbox is a fork of Agent Inbox by [dunsberg](https://github.com/dunsberg) and has not published a release yet. It builds on Agent Inbox v0.7.5, so `Unreleased` below is everything on `main` since that version. The versions before it, v0.1.0 to v0.7.5, are described in the [upstream releases](https://github.com/dunsberg/agent-inbox/releases).

## [Unreleased]

### Added

- **macOS, from source (beta).** The Qt panel runs on macOS with a menu bar icon, sounds, start at sign-in and its own data folder in `~/Library/Application Support/AgentInbox`. There is no packaged app yet, and some things work differently than on Windows; see [Source install on macOS](README.md#source-install-on-macos-beta). Also in Ming's `main`, not yet in one of his releases.
- **Grok Bot as a seventh app.** A new message from a bot in Grok Bot desktop appears under the bot's name, with the bot's own head and a seventh sound, an electronic pulse. Only the account signed in to Grok Bot is read; bots muted or hidden in Grok stay silent. Tested on macOS only. Offered upstream in [dunsberg/agent-inbox#2](https://github.com/dunsberg/agent-inbox/pull/2).
- **Usage figures.** How much of each usage window is spent and, where the records say, when it resets: for Claude and for GPT (Codex) from records their own apps leave on the computer, and for Antigravity by running Google's own `agy` tool once the user allowed it. No login or token is read and the panel itself does not use the network.
- **A new web panel**, in `panel/`. Drawn with web technology and shown by the system's own web engine, with no bundled browser. It has three views: the inbox, where the replies of one conversation stay together under a title line; usage; and setup. It shows the real records of the seven apps once each is ticked in setup, and has its own picture in the Dock. Run from source on macOS; Windows has not been tried. What is not built yet is listed in [panel/README.md](panel/README.md#not-done-yet).
- **`howl-ascii`**, a plugin for Antigravity, Claude Code and Codex, in `plugins/howl-ascii/`. It invites a model to compose text art and keeps the pieces in a local gallery, with a command-line tool to show, deposit, preview, validate, sync and list them.
- **A gallery**, in `gallery/`, with its first two pieces: *Something That Held Still* and *Continued*, the second kept together with the program that drew it.
- **`HOWL.md`**, a poem by Claude Opus 4.6.
- **`GEMINI.md`**, a guide for Gemini working on this repository.

### Changed

- Everything that depends on the operating system now sits behind one `system` module with a Windows backend, a macOS backend and an inert fallback, so every module can be imported and tested on any system. Nothing is meant to change for Windows users. Also in Ming's `main`.
- On a screen too small for all seven groups, the Qt panel shows as many as fit; the wheel over an app's title reaches the rest.

### Fixed

- Sideways touchpad movement and the start and end of a gesture no longer move a list in the Qt panel down by one.

[Unreleased]: https://github.com/dunsberg/agent-inbox/compare/v0.7.5...MidnightDarling:agent-inbox:main
