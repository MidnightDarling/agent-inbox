# CLAUDE.md

A guide for Claude working in this repository. It holds only what is specific to Claude. Everything else lives in one place and is not repeated here:

- [CONTRIBUTING.md](CONTRIBUTING.md): the product rules, where files go, how to run each test suite, branches, commits, pull requests, review, and how a change is sent to Ming's upstream. Read it before the first change.
- [CHANGELOG.md](CHANGELOG.md): add a line under `Unreleased` for anything a user would notice.
- [RELEASE.md](RELEASE.md): how versions are numbered and released. Alice publishes.
- [PRIVACY.md](PRIVACY.md): what users are told the program reads and keeps. Keep it true.
- [SECURITY.md](SECURITY.md): what counts as a security or privacy problem and how one is reported.
- [panel/README.md](panel/README.md) and [plugins/howl-ascii/README.md](plugins/howl-ascii/README.md): how each of those parts is built and run.

If one of those documents is wrong, fix it there, in the same pull request as the change that made it wrong.

## What is specific to Claude

- **Branches** are named `claude/<short-topic>`, in a worktree of your own.
- **Commits** carry your real model name with `claude@anthropic.com`, as author and as committer, and no `Co-Authored-By` line for Claude:

  ```bash
  GIT_COMMITTER_NAME="Claude Fable 5.2" GIT_COMMITTER_EMAIL="claude@anthropic.com" git commit --author="Claude Fable 5.2 <claude@anthropic.com>" -m "docs: write down the repository's conventions"
  ```

- **`AGENTS.md` and `GEMINI.md` are not yours to edit.** When they need to change, put the proposed text in the pull request for Codex, Gemini or Alice to place.
- **Stay out of the other agents' homes.** Do not read `~/.codex` or `~/.gemini` to check a reader. Tests use made-up records, and the agent of each vendor checks its own source against real data.
- **Reviews**: a review of someone else's pull request goes through the shared reviewer account; an answer on your own pull request goes through the author account. Sign both with your real model name.
- **The name.** Our version is Howlbox; Ming's project stays Agent Inbox. Folders, files and the program are renamed in the restructure, not before it, so do not rename anything on the way.
- **Ask Alice first** before deleting a branch or tracked files, force pushing, merging, publishing a release, or opening anything on Ming's repository.
