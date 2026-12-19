# GEMINI.md — Agent Inbox Guide for Gemini / Antigravity

Project-specific architecture invariants, privacy boundaries, local data contracts, and verification standards for **Gemini** (Antigravity / Gemini CLI) working on **Agent Inbox**.

---

## 1. Product Ethic & Privacy Invariants

1. **Strictly read-only client access**:
   - Agent Inbox inspects local desktop client records (`~/.codex`, `~/.gemini/antigravity`, `~/.claude/projects`, `Claude/claude-code-sessions`, `~/.zcode`, `kimi-desktop`, `~/.hermes/state.db` or `%LOCALAPPDATA%\hermes\state.db`, and `Grok Bot/sand-client-persistence` + `Grok Bot/roster-avatars` for the currently signed-in Grok Bot account only) and **never writes back to, locks, or alters client files**.
   - Always open external SQLite databases via read-only URI (`?mode=ro` with a short timeout, as in `feeds.db()`).
2. **Zero credential harvesting & zero silent network calls**:
   - Never read user OAuth tokens, OS keychain secrets, browser cookies, or live daemon CSRF tokens (such as `~/.gemini/antigravity/daemon/hub_*.json`) to probe undocumented internal services or remote APIs.
   - Any feature that reads a client source or invokes an optional official CLI tool must respect explicit user association and per-capability opt-in.
3. **Deterministic, no-guesswork UX**:
   - **Read sync**: Only mark a notification read when an authoritative, unambiguous view receipt exists. Missing receipts or duplicate window/session titles must leave unread state unchanged.
   - **Conversation jumping & prompts**: Never select an ambiguous sidebar title by guesswork, and never click or answer structured choice prompts on the user's behalf.
4. **Isolated local verification**:
   - When running `main()` for manual replays or UI smoke tests on a workstation, quit any live Agent Inbox instance first (or instantiate `Store`/`Panel` directly in tests): the single-instance `QLocalServer` name (`AgentInbox-v1-<user>`) depends only on the OS account name, so launching `main()` while an instance is running hands off to the live panel instead of using your temporary paths. Always point `AgentInbox` data paths (`inbox.sqlite`, `settings.json`, `events.log`) to a `tempfile.TemporaryDirectory()` so live user history and preferences are never touched.

---

## 2. Codebase Architecture & Cross-Platform Seam

- **`feeds.py`, `desktop_feeds.py`, `grok.py` & `heads.py`**: Incremental read-only reply scanners across the seven sources (`gpt`, `antigravity`, `Claude.scan`, `zcode`, `Kimi.scan`, `hermes`, `grok.Grok.scan`), Grok bot head rendering (`Heads`, saved 32-hex `roster-avatars` photos or procedural two-eyed shapes cached off-disk during repaints), and the local SQLite `Store` (`notes` and `sync` tables, retaining recent history plus older unread items).
- **`receipts.py`**: One-way read-receipt synchronization (`Receipts.sync`) across all seven sources (`codex`, `antigravity`, `claude`, `Receipts.zcode`, `Receipts.kimi`, `hermes`, `grok.viewed`) mapping client view timestamps/ordinals back to `notes.unread = 0`.
- **`questions.py`**: Structured pending-question detection for in-progress local Codex turns (`请选择` / `Choose an option`), distinct from final turn replies.
- **`alerts.py`**: Pure-Python PCM WAV synthesis for the seven built-in tones (`wood`, `water`, `strings`, `drum`, `glass`, `flute`, `pulse`), serialized background playback (`system.play_wave`), and sign-in startup forwarding (`system.startup_command`, `current_startup`, `set_startup`).
- **`inbox.pyw`, `preferences.py`, `languages.py`, `agent_icons.py`**: Frameless PySide6 tool-window panel (expanded view with small-screen group scrolling & compact icon bar), tray / menu-bar icon, persistent app icon snapshots (plus optional custom Windows Hermes window/taskbar icon), settings dialog, single-instance `QLocalServer` guard, and trilingual UI localization (`zh-CN` source keys mapped to `en` and `de` in `languages.TEXT`, with macOS wording overrides in `languages.MACOS`).
- **Platform integration & cross-platform backend seam (`system.py`)**:
  - **`system.py` dispatcher**: Selects `system_windows.py` (`win32`, paired with the Windows UI Automation PowerShell helpers `antigravity.ps1`, `sidebar.ps1`, `question_view.ps1`), `system_macos.py` (`darwin`: `~/Library/Application Support`, Cocoa accessory activation policy & pinned all-Spaces `NSWindow` behavior, bundle-ID discovery/activation via `/usr/bin/open`, `/usr/bin/afplay` playback, and `~/Library/LaunchAgents` sign-in plist), or `system_other.py` (inert fallback).
  - **No top-level OS-specific imports**: Defer `win32*`, `pythoncom`, `winsound`, `winreg`, `AppKit`, `objc`, `psutil`, and Qt GUI platform queries inside functions so every backend module can be imported and unit-tested on any OS.
  - **Identical backend exports**: Keep `__all__` (all 23 callables, their signatures, return contracts, and `OSError` / `FileNotFoundError` / `RuntimeError` exception boundaries) strictly synchronized across `system_windows.py`, `system_macos.py`, and `system_other.py`.
  - **Localization discipline**: Route all UI copy through `languages.translate()` (adding any platform-specific wording overrides in `languages.MACOS`); never translate user conversation titles or reply excerpts.

---

## 3. Antigravity (`~/.gemini/antigravity`) Local Data Contract

Verified across Windows (`Antigravity.exe`) and macOS (`Antigravity.app`, bundle ID `com.google.antigravity`, `v2.41.x`):

1. **Completed top-level replies (`feeds.antigravity`)**:
   - Source: `~/.gemini/antigravity/conversation_summaries.db` (SQLite).
   - Filter `conversation_summaries` to `status = 'CASCADE_RUN_STATUS_IDLE' AND not_fully_idle = 0 AND killed = 0 AND nesting_depth = 0`.
   - Slice the final step text from the latest `conversations_fts` chunk using `agent_step_byte_offsets` (**UTF-8 byte offsets**, not character indices) when `step > last_user_input_step_index` and `step >= step_count - 1`.
2. **Read receipts (`receipts.antigravity`)**:
   - Source: `~/.gemini/antigravity/annotations/<conversation_id>.pbtxt`.
   - Strip double-quoted literals first (`re.sub(r'"(?:\\.|[^"\\])*"', '', text)`) so user-supplied text cannot forge a timestamp, then parse `last_user_view_time: { seconds: ... nanos: ... }`. Works identically on Windows and macOS without UI Automation or Accessibility permissions.
3. **Local token & step usage logs (for usage tracking)**:
   - Source: `~/.gemini/antigravity/brain/<conversation_id>/.system_generated/logs/transcript.jsonl` (UTF-8 JSON Lines, 1:1 with `conversations/<conversation_id>.db`, appended in real time; preferable to decoding unversioned protobuf blobs in `conversations/*.db`).
   - Filter lines with `"type": "PLANNER_RESPONSE"` and read `created_at` (RFC 3339 UTC), `model` (`str`), `input_tokens` (`int`), `cache_read_tokens` (`int`), and `output_tokens` (`int`).
   - Use `conversation_summaries.last_modified_time` to narrow active conversations before reading `transcript.jsonl`, and **do not filter out `nesting_depth > 0`** when aggregating account-wide token usage because subagent trajectories consume the same account quota.
   - The desktop app does not persist official remaining quota percentages or reset timers to disk (`conversation_summaries.db`, `antigravity_state.pbtxt`, and `Application Support/Antigravity/app_storage.json` hold UI/session metadata only). Official CLI quota output exists only when `agy` CLI (`v1.5.22+`, `agy usage --json` or CLI-only `statusLine`) is installed.
4. **App activation & conversation selection**:
   - **Windows (`system_windows.py`)**: `foreground(1)` activates `Antigravity.exe` and `open_antigravity(conversation_id)` invokes `/c/<conversation_id>` sidebar hyperlinks via `antigravity.ps1` UI Automation.
   - **macOS (`system_macos.py`)**: `foreground(1)` activates bundle `com.google.antigravity` (`/usr/bin/open -b com.google.antigravity`), while `open_antigravity()` currently returns `False` (showing the find-by-title hint) until Accessibility API support is added, because `antigravity://` deep links in `Antigravity.app` currently handle `open?prompt=...` and auth callbacks rather than existing conversation IDs.

---

## 4. Engineering, Testing & Git Discipline

- **Minimalist style & dependencies**: Keep modules compact, readable, and dependency-light (`PySide6-Essentials` + stdlib; when adding OS-specific packages to `requirements.txt`, gate them via `sys_platform` markers). Update `build_windows.py` and `THIRD_PARTY.md` whenever bundled files or runtime dependencies change.
- **Run before claiming**: Execute the full unit test suite on synthetic records and verify exit code `0` before committing:
  ```bash
  python -B -m unittest -v
  ```
- **Concurrent multi-agent git hygiene**: Work in an isolated `git worktree` on a `gemini/<issue-or-topic>` branch rather than switching branches inside a shared working tree. Use Conventional Commits with accurate authorship attribution.
