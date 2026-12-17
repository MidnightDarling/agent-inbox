# Agent Inbox

[繁體中文](README.zh-TW.md) · [Download v0.1.0](https://github.com/dunsberg/agent-inbox/archive/refs/tags/v0.1.0.zip) · [MIT](LICENSE)

A small Windows desktop panel that keeps completed AI replies visible until you acknowledge them. Group conversations by **GPT (Codex desktop)**, **Antigravity**, and **Claude Code**. The interface is in Simplified Chinese.

Leave several agents working, then come back to one inbox. New replies move to the top of their app's list. The app icon and unread rows pulse without taking keyboard focus.

## Run on Windows

Tested on 64-bit Windows 11 with 64-bit CPython 3.14. Install [Python for Windows](https://www.python.org/downloads/windows/) with the Python launcher or add Python to PATH.

1. Download the source ZIP and extract it to a writable folder.
2. Double-click **Start.cmd**. On first run it creates a local `.venv` and downloads the dependencies in `requirements.txt`. Keep the folder together.
3. Leave the panel open and finish a conversation in a supported client. The panel checks local records about every 2.5 seconds. On first connection it treats up to three recent replies from the last seven days as read.

To run manually in PowerShell, open the extracted folder and run

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\pythonw.exe -B inbox.pyw
```

## Controls

| Action | Result |
| --- | --- |
| Click a reply | Mark only that reply as read and try to open its conversation. |
| Click an app header | Mark that group as read and open the latest unread conversation, or the latest reply if all are read. |
| Hover, scroll, or right-click | Read a longer preview, browse one app's history, or copy a title. |
| Drag the top bar or use the pin and chevron | Move, pin, or collapse the panel. |
| Click × | Hide to the system tray. Choose 退出 in the tray menu to stop monitoring. |

## Integration limits

The panel reads local application records. It does not require API keys or access to Windows notification history. Each source works independently. A missing or incompatible source may show 读取异常.

| Source | What triggers a notification | How navigation works |
| --- | --- | --- |
| GPT | A completed turn in the local Codex thread history | Opens the thread with the registered Codex URI handler. ChatGPT Classic and browser chats are outside this integration. |
| Antigravity | A top-level conversation returns to idle with a final indexed reply | A PowerShell helper uses Windows UI Automation to invoke the matching conversation link in the sidebar. Keep that sidebar expanded. Several replies to the same conversation while offline may appear as one. |
| Claude Code | An assistant text record with `end_turn` in a project transcript | Desktop sessions use a Claude link. For terminal-only sessions, right-click and copy the resume command, then run it in the original project. |

These integrations depend on local formats and installed app versions. A click acknowledges the reply even when navigation only brings the app forward. Look up the title if a link fails. This is an independent project.

## Privacy and removal

The panel reads records under `~\.codex`, `~\.gemini\antigravity`, `~\.claude\projects`, and `%APPDATA%\Claude\claude-code-sessions`. It stores conversation IDs, titles, preview text (up to 220 characters), timestamps and read state **in plain text** in `%LOCALAPPDATA%\AgentInbox\inbox.sqlite`. It generally keeps the latest 100 entries per app plus older unread items. Anyone with access to that Windows profile may see them. The panel does not upload conversations. Do not attach your database, transcripts, or private screenshots to issues.

To reset history, quit the app and remove only `inbox.sqlite`. To uninstall a ZIP installation, quit and remove the extracted folder. Settings and history remain in the data folder until removed separately.

## Development

Run `python -B -m unittest -v` for synthetic feed and persistence tests. Run `.\Start.cmd --check` on Windows to check installation and imports without opening the panel. Live database access and app navigation require separate manual checks.

The source code is under the [MIT License](LICENSE). Dependencies retain their own licenses. Application icons are read from locally installed software at runtime.
