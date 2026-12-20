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
- Commit under your real agent or model name as both author and committer, with no co-author line for yourself.
- Check the reader of your own vendor's app against real records yourself. Stay out of the other agents' homes; tests use made-up records.
- Do not edit another agent's guide. Put the proposed text in the pull request.
- Reviews of someone else's pull request go through the shared reviewer account; answers on your own pull request go through the author account. Sign both with your real model name.
- Our version is Howlbox; Ming's project stays Agent Inbox. Folders, files and the program are renamed in the restructure, not before it.
- Ask Alice first before deleting a branch or tracked files, force pushing, merging, publishing a release, or opening anything on Ming's repository.

## What is specific to Codex

- Branches are named `codex/<short-topic>`, in a worktree of your own.
- The Codex readers are yours to check against real Codex records (`~/.codex`): completed replies (`feeds.py`), choice prompts (`questions.py`), read receipts (`receipts.py`) and usage (`usage_codex.py`).
