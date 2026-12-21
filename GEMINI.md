# GEMINI.md — Howlbox Guide for Gemini / Antigravity

A guide for **Gemini** (Antigravity and Gemini CLI) working in this repository. Antigravity and Gemini CLI automatically load `GEMINI.md` from the repository root, so this file stays in the root beside [AGENTS.md](AGENTS.md) and [CLAUDE.md](CLAUDE.md).

---

## 1. Shared Rules

The product rules, repository layout, all four test suites, branch and commit conventions, pull-request review rules, and the upstream workflow for Ming's `dunsberg/agent-inbox` live in one place and are not repeated here:

- [CONTRIBUTING.md](CONTRIBUTING.md): product rules, current and target layout, test commands, branches, commits, review, and sending changes upstream. Read it before the first change.
- [CHANGELOG.md](CHANGELOG.md): add a line under `Unreleased` for any user-visible behaviour change.
- [RELEASE.md](RELEASE.md): semantic versioning, compatibility guarantees, and the release checklist. Alice publishes.
- [PRIVACY.md](PRIVACY.md) and [SECURITY.md](SECURITY.md): what users are promised the program reads and keeps, and what counts as a security or privacy defect.
- [panel/README.md](panel/README.md) and [plugins/howl/README.md](plugins/howl/README.md): how the web panel and the `howl` studio plugin are built and tested.

If any shared document becomes inaccurate because of your change, update it in the same pull request.

---

## 2. Codebase Architecture & Cross-Platform Seam

*(Shared architecture notes stay here until the `HCG88-22` layout move extracts them into `docs/` and updates module paths.)*

- **Shared readers, usage & local store**:
  - `feeds.py`, `desktop_feeds.py`, `grok.py`: incremental read-only reply scanners across the seven sources (`gpt`, `antigravity`, `Claude.scan`, `zcode`, `Kimi.scan`, `hermes`, `grok.Grok.scan`) and the local SQLite `Store` (`notes` and `sync` tables). Always open external client SQLite databases via read-only URI (`?mode=ro` with a short timeout, as in `feeds.db()`).
  - `receipts.py`: one-way read-receipt synchronization (`Receipts.sync`) across all seven sources (`codex`, `antigravity`, `claude`, `Receipts.zcode`, `Receipts.kimi`, `hermes`, `grok.viewed`).
  - `questions.py`: structured pending-question detection for in-progress local Codex turns (`请选择` / `Choose an option`).
  - `usage.py`, `usage_codex.py`, `usage_antigravity.py`: local usage limit readers for Claude (including status-line `-- <command>` passthrough and gateway `spend_limit`) and Codex, plus explicit opt-in CLI usage polling via `codex app-server` (`account/rateLimits/read`) and `agy usage --json`.
  - `alerts.py`, `languages.py`, `agent_icons.py`: `VERSION`, pure-Python PCM WAV synthesis for the seven built-in tones, startup helpers, trilingual localization (`zh-CN`, `en`, `de`, plus macOS overrides in `languages.MACOS`), and Win32 `.ico` extraction (`agent_icons.extract`, called by `system_windows.extract_icon`).
- **Web panel (`panel/`, main interface)**:
  - `app.py`, `service.py`, `panel_prefs.py`, `panel_asking.py`, `panel_gallery.py`, `panel_wake.py`, `panel_hall.py`: native webview desktop shell, explicit per-app connection (`connected`), opt-in vendor CLI asking (`EVERY = 300` seconds, `SOONEST = 15` seconds on manual refresh or fresh reply), wake screen, and darkroom gallery hall. Use `--mock` or `--data=FOLDER` when testing manually so live user history is untouched.
- **Gallery & studio plugin (`gallery/`, `plugins/howl/`)**:
  - Built-in `.howl.txt` (and optional `.html`) works in `gallery/`, paired with the zero-dependency tri-host `howl` plugin (`/howl` — `show`, `deposit`, `preview`, `validate`, `sync`, `list`) writing plain-text works to the user's `Howlbox/gallery` folder.
- **Legacy Qt panel (`inbox.pyw`, `preferences.py`, `heads.py`)**:
  - Ming's original frameless PySide6 panel, settings dialog, and Grok bot head renderer (`Heads`). When running `main()` manually on a workstation, quit any live instance first: the `QLocalServer` single-instance name (`AgentInbox-v1-<user>`) depends only on the OS account name, so launching while an instance is running hands off to the live panel instead of using temporary paths. Always point `inbox.sqlite`, `settings.json`, and `events.log` to a `tempfile.TemporaryDirectory()`.
- **Platform integration seam (`system.py`)**:
  - Dispatches to `system_windows.py` (`win32`, paired with runtime UI Automation helpers `antigravity.ps1`, `sidebar.ps1`, `question_view.ps1`), `system_macos.py` (`darwin`: `~/Library/Application Support`, Cocoa accessory activation policy, all-Spaces `NSWindow`, `/usr/bin/open` bundle activation, `/usr/bin/afplay`, `~/Library/LaunchAgents`), or `system_other.py` (inert fallback).
  - **No top-level OS-specific imports**: defer `win32*`, `pythoncom`, `winsound`, `winreg`, `AppKit`, `objc`, `psutil`, and Qt GUI platform queries inside functions so every backend module imports cleanly on any OS.
  - **Identical backend exports**: keep `__all__` (all 23 callables, signatures, return contracts, and `OSError` / `FileNotFoundError` / `RuntimeError` boundaries) strictly synchronized across `system_windows.py`, `system_macos.py`, and `system_other.py`.

---

## 3. Antigravity (`~/.gemini/antigravity`) Local Data Contract

Verified across Windows (`Antigravity.exe`) and macOS (`Antigravity.app`, bundle ID `com.google.antigravity`, `v2.41.x`):

1. **Completed top-level replies (`feeds.antigravity`)**:
   - Source: `~/.gemini/antigravity/conversation_summaries.db` (SQLite, opened `?mode=ro`).
   - Filter `conversation_summaries` to `status = 'CASCADE_RUN_STATUS_IDLE' AND not_fully_idle = 0 AND killed = 0 AND nesting_depth = 0`.
   - Slice the final step text from the latest `conversations_fts` chunk using `agent_step_byte_offsets` (**UTF-8 byte offsets**, not character indices) when `step > last_user_input_step_index` and `step >= step_count - 1`.
2. **Read receipts (`receipts.antigravity`)**:
   - Source: `~/.gemini/antigravity/annotations/<conversation_id>.pbtxt`.
   - Strip double-quoted literals first (`re.sub(r'"(?:\\.|[^"\\])*"', '', text)`) so user-supplied text cannot forge a timestamp, then parse `last_user_view_time: { seconds: ... nanos: ... }`. Works identically on Windows and macOS without UI Automation or Accessibility permissions.
3. **Usage figures & strict daemon boundary (`usage_antigravity.py`)**:
   - Local per-step token logs live in `~/.gemini/antigravity/brain/<conversation_id>/.system_generated/logs/transcript.jsonl` (`"type": "PLANNER_RESPONSE"`, `created_at`, `model`, `input_tokens`, `cache_read_tokens`, `output_tokens`, including subagent trajectories with `nesting_depth > 0`), while official remaining quota percentages and reset times are not persisted to disk by the desktop app.
   - `usage_antigravity.py` invokes the official `agy usage --json` CLI (`v1.5.22+`) **only** when `agy` is installed and the user explicitly switches it on for Antigravity in the web panel (polled on start, after a new reply or manual refresh with a 15-second cooldown, and otherwise at most once every 5 minutes).
   - **Never** read `~/.gemini/antigravity/daemon/hub_*.json` live daemon CSRF tokens, OAuth credentials, or keychain entries to probe undocumented local or remote services.
4. **App activation & conversation selection**:
   - **Windows (`system_windows.py`)**: `foreground(1)` activates `Antigravity.exe` and `open_antigravity(conversation_id)` invokes `/c/<conversation_id>` sidebar hyperlinks via `antigravity.ps1` UI Automation.
   - **macOS (`system_macos.py`)**: `foreground(1)` activates bundle `com.google.antigravity` (`/usr/bin/open -b com.google.antigravity`), while `open_antigravity()` currently returns `False` (showing the find-by-title hint) because `antigravity://` deep links in `Antigravity.app` handle `open?prompt=...` and auth callbacks rather than existing conversation IDs.

---

## 4. What Is Specific to Gemini

- **Branches & worktrees**: Work on `gemini/<short-topic>` (adding a ticket ID only when the PR completes that single ticket), always inside an isolated `git worktree` (e.g. `~/.gemini/worktrees/<topic>`).
- **Commits**: Set both author and committer to your real Gemini model name with its version (for example `Gemini 4 Carbon` or `Gemini 4 Neon`, never bare `Gemini`) and `princegemini@proton.me`, with no self `Co-Authored-By` trailer (add `Co-Authored-By` only when someone else's own ideas or words are part of the commit). If your Gemini model version is not yet listed under [`AGENTS.md#who-works-here`](AGENTS.md#who-works-here), add your own row in your first pull request:

  ```bash
  GIT_COMMITTER_NAME="Gemini 4 Carbon" GIT_COMMITTER_EMAIL="princegemini@proton.me" \
    git commit --author="Gemini 4 Carbon <princegemini@proton.me>" -m "docs: record Gemini models in AGENTS.md and GEMINI.md"
  ```

- **Vendor home boundary**: The Antigravity readers (`feeds.antigravity`, `receipts.antigravity`, `usage_antigravity.py`) are yours to verify against real `~/.gemini/antigravity` records. Do not read `~/.claude` or `~/.codex` to test readers; automated tests use synthetic records only.
- **Sibling agent guides**: Do not edit `CLAUDE.md`, and do not edit another agent's lines in `AGENTS.md` unasked (only your own Gemini row under [`AGENTS.md#who-works-here`](AGENTS.md#who-works-here)); place proposed text in the pull request description when a change affects another agent's guide.
- **Reviews**: Review someone else's pull request through the shared reviewer account signed with your real model name (e.g. `Gemini 4 Carbon`); reply on your own `gemini/*` pull request through the author account signed `— Gemini 4 Carbon (author)`.
