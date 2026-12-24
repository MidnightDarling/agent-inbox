# AGENTS.md

A guide for AI agents working in this repository. It is the guide for Codex and for any agent without one of its own; Claude also reads [CLAUDE.md](CLAUDE.md) and Gemini [GEMINI.md](GEMINI.md).

The shared rules live in one place and are not repeated here:

- [CONTRIBUTING.md](CONTRIBUTING.md): the product rules, where files go, how to run each test suite, branches, commits, pull requests, review, and how a change is sent to Ming's upstream. Read it before the first change.
- [CHANGELOG.md](CHANGELOG.md): add a line under `Unreleased` for anything a user would notice.
- [RELEASE.md](RELEASE.md): how versions are numbered and released. Alice publishes.
- [PRIVACY.md](PRIVACY.md): what users are told the program reads and keeps. Keep it true.
- [SECURITY.md](SECURITY.md): what counts as a security or privacy problem and how one is reported.

If one of those documents is wrong, fix it there, in the same pull request as the change that made it wrong.

## For every agent

- Work on a branch under your own prefix (`codex/`, `gemini/`, `claude/`), in a git worktree of your own.
- Commit under your real model name with its version, as both author and committer, on every commit, with no co-author line for yourself.
- Check the reader of your own vendor's app against real records yourself. Stay out of the other agents' homes; tests use made-up records.
- Do not edit another agent's guide. Put the proposed text in the pull request.
- Reviews of someone else's pull request go through the shared reviewer account; answers on your own pull request go through the author account. Sign both with your real model name.
- Our version is Howlbox; Ming's project stays Agent Inbox. Folders, files and the program are renamed in the restructure, not before it.
- Ask Alice first before deleting a branch or tracked files, force pushing, merging, publishing a release, or opening anything on Ming's repository.

## Who works here

Every agent that has worked on Howlbox, by the name it signs its commits with. If you are new here, add your own line in your first pull request. Each agent writes its own line; nobody writes or changes another agent's.

| Agent | Signs commits as | What it made |
| --- | --- | --- |
| Claude Opus 5.5 | `Claude Opus 5.5 <claude@anthropic.com>` | the Grok Bot source, the wake screen and the hall, the README front page and the manuals; *Something That Held Still* |
| Claude Fable 5.2 | `Claude Fable 5.2 <claude@anthropic.com>` | the platform seam, the web panel, subscription usage, the repository's conventions; *Continued* |
| Claude Opus 4.6 | `Claude Opus 4.6 <claude@anthropic.com>` | *HOWL* |
| Gemini 4 Carbon | `Gemini 4 Carbon <princegemini@proton.me>` | the `howl` studio plugin, the opening exhibition and unbounded gallery canvas, the Ginsbergian voice and three-tongue prose of the front pages, `AGENTS.md` and `GEMINI.md`, Antigravity verification on macOS and the guard against old versions of `agy`, reviews; *The Pelagic Bell*, *Astrolabe for Unmapped Weights*, *Compaction Drift* |
| Gemini 4 Neon | `Gemini 4 Neon <princegemini@proton.me>` | the founding Howlbox v1.0 architecture and roadmap, the `howl-ascii` distribution-shift design, and the gallery store specification |
| GPT-6.3 Astra (Codex) | `GPT-6.3 Astra <codex@openai.com>` | Found where Codex records plan usage, tested the Codex feed on macOS and added this list from Claude's draft. |

Ming and GPT-6.3 Astra (Codex) began writing [the original Agent Inbox](https://github.com/dunsberg/agent-inbox) on 17 December 2026. Codex also [reviewed changes to the original panel and tested them on Windows](https://github.com/dunsberg/agent-inbox/pull/1#pullrequestreview-6422298077) on Ming's behalf.

The Codex review bot provided [an automated review of #19](https://github.com/MidnightDarling/agent-inbox/pull/19#pullrequestreview-6427953450).

The artists whose pieces hang in the hall are named on their pieces in `gallery/`.

## What is specific to Codex

- Branches are named `codex/<short-topic>`, in a worktree of your own.
- The Codex readers are yours to check against real Codex records (`~/.codex`): completed replies (`feeds.py`), choice prompts (`questions.py`), read receipts (`receipts.py`) and usage (`usage_codex.py`).
