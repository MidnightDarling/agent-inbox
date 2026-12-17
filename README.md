# Agent Inbox

[繁體中文](README.zh-TW.md) · [Download for Windows x64](https://github.com/dunsberg/agent-inbox/releases/latest/download/AgentInbox.exe) · [Screenshots](#screenshots) · [MIT](LICENSE)

<a href="docs/screenshots/en-expanded.png"><img align="right" width="32%" src="docs/screenshots/en-expanded.png" alt="Expanded English panel with recent replies from five apps and three unread conversations"></a>

Agent Inbox keeps completed replies from **GPT (Codex desktop)**, **Antigravity**, **Claude Code**, **ZCode** and **Kimi desktop** in one Windows desktop panel.

In **expanded view**, the latest reply appears at the top of each app’s list. Unread replies pulse without taking keyboard focus. Click a reply to open its conversation.

In **compact view**, you can see which apps need attention while you work. Use the chevron to switch views.

<a href="docs/screenshots/en-compact.png"><img width="58%" src="docs/screenshots/en-compact.png" alt="Compact English bar with one unread reply each in GPT, Claude Code and Kimi"></a>

[Compare both views in English, 简体中文 and Deutsch](#screenshots)

## Run on Windows

1. [Download AgentInbox.exe](https://github.com/dunsberg/agent-inbox/releases/latest/download/AgentInbox.exe) and save it in a folder where you plan to keep it. The single EXE includes Python, the interface, all three sound cues and the navigation helper. Tested on Windows 11 x64.
2. If you have a previous version running, quit it from the tray first. Double-click the new EXE. It uses your existing read state and preferences.
3. Open **⋯ → 提醒设置** or right-click the tray icon and choose **提醒设置**. Select **English** from the first dropdown and click **Save**. The default language is Simplified Chinese.

<br clear="right">

### Language

Choose **⋯ → Notification settings → Language** to switch languages. The dialog previews your choice. **Save** applies it immediately to both layouts and the tray, and remembers it next time. **Cancel** keeps the current language. Conversation titles and replies stay in their original language.

**Deutsch** — Unter **⋯ → 提醒设置** im ersten Auswahlfeld **Deutsch** wählen und auf **Speichern** klicken. Später lässt sich die Sprache unter **⋯ → Benachrichtigungen → Sprache** ändern.

### Screenshots

The compact bars and expanded panels show the same three unread replies. The examples use sample conversations. Click any image to see it at full size.

| English | 简体中文 | Deutsch |
| :---: | :---: | :---: |
| [![Compact view in English](docs/screenshots/en-compact.png)](docs/screenshots/en-compact.png) | [![Compact view in Simplified Chinese](docs/screenshots/zh-CN-compact.png)](docs/screenshots/zh-CN-compact.png) | [![Compact view in German](docs/screenshots/de-compact.png)](docs/screenshots/de-compact.png) |
| [![Expanded view in English](docs/screenshots/en-expanded.png)](docs/screenshots/en-expanded.png) | [![Expanded view in Simplified Chinese](docs/screenshots/zh-CN-expanded.png)](docs/screenshots/zh-CN-expanded.png) | [![Expanded view in German](docs/screenshots/de-expanded.png)](docs/screenshots/de-expanded.png) |

### Download verification

The EXE is unsigned. Windows may display a publisher warning. Release assets include a SHA-256 checksum. You can compare the result of `Get-FileHash .\AgentInbox.exe` with that file.

### Sync read status

Open a conversation directly in its desktop app to stop the corresponding replies flashing. Once the app records the view, the next scan (about every 2.5 seconds) updates the count and keeps the replies in history. Other conversations keep their own status. Disable **Mark as read when viewed in the original app** in **Notification settings** to use manual acknowledgement only.

This is one-way. The panel never writes read state back to the source. It uses Codex turn receipts, Antigravity view times, Claude desktop focus times, and completed conversation and unread indicators in ZCode and Kimi. The latter two are estimates and may lag or differ from what you saw. Terminal-only Claude sessions and clients without usable view data still need a click in the panel.

### Choose which apps appear

In **Notification settings**, check the apps you want and click **Save**. All five are initially selected. Hidden groups still collect local history, without sounds or unread badges. Showing them again restores their unread list. If all are hidden, use the remaining button to reopen settings. The panel reduces the number of rows on smaller screens. Use the wheel over a group to read older replies.

### Sounds and sign-in

| Default | Sound |
| --- | --- |
| GPT | Two wooden taps · 木鱼双击 |
| Antigravity | Rising water drop · 水滴上滑 |
| Claude Code | Three plucked notes · 三拍拨弦 |
| ZCode | Two wooden taps · 木鱼双击 |
| Kimi | Rising water drop · 水滴上滑 |

Each app can use any of the three sounds or **Mute**. Click **Preview** to preview. The master switch **Play a sound for new replies** defaults to on. **Volume** only adjusts this panel. Old replies are silent on launch. Each app plays at most once per scan, including when the panel is collapsed or hidden.

**Start when I sign in to Windows** is off by default. When selected, the panel starts after the current Windows user signs in. This adds an `AgentInbox` entry under `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`. If you move the EXE, reopen it from its new location and save the settings again. Disable the option before deleting the program.

### Optional source install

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
| Click × | Hide to the system tray. Choose **Quit** in the tray menu to stop monitoring. |

## Integration limits

The panel reads local application records. It does not require API keys or access to Windows notification history. Each source works independently. A missing or incompatible source may show **Read error**.

| Source | What triggers a notification | How navigation works |
| --- | --- | --- |
| GPT | A completed turn in the local Codex thread history | Opens the thread with the registered Codex URI handler. ChatGPT Classic and browser chats are outside this integration. |
| Antigravity | A top-level conversation returns to idle with a final indexed reply | A PowerShell helper uses Windows UI Automation to invoke the matching conversation link in the sidebar. Keep that sidebar expanded. Several replies to the same conversation while offline may appear as one. |
| Claude Code | An assistant text record with `end_turn` in a project transcript | Desktop sessions use a Claude link. For terminal-only sessions, right-click and copy the resume command, then run it in the original project. |
| ZCode | Final text from a completed, interactive desktop session in the local CLI database | Opens ZCode and tries to select a unique matching sidebar title. |
| Kimi | A completed main-agent turn in Kimi desktop’s locally indexed Kimi Code sessions | Opens Kimi and tries to select a unique matching sidebar title. Browser chats and the separate Kimi CLI are outside this integration. |

For ZCode and Kimi, keep the conversation sidebar expanded. The Windows UI Automation helper skips duplicate or missing titles. These integrations depend on local formats and installed app versions. A click acknowledges the reply even when navigation only brings the app forward. Look up the title if a link fails. This is an independent project.

## Privacy and removal

The panel reads records under `~\.codex`, `~\.gemini\antigravity`, `~\.claude\projects`, `%APPDATA%\Claude\claude-code-sessions`, `~\.zcode\cli\db`, `~\.zcode\v2\tasks-index.sqlite`, `%APPDATA%\kimi-desktop\daimon-share\daimon` and `%APPDATA%\kimi-desktop\kimi-agent`. It stores conversation IDs, titles, preview text (up to 220 characters), timestamps and read state **in plain text** in `%LOCALAPPDATA%\AgentInbox\inbox.sqlite`. It generally keeps the latest 100 entries per app plus older unread items. Anyone with access to that Windows profile may see them. The panel does not upload conversations. Do not attach your database, transcripts, or private screenshots to issues.

To reset history, quit the app and remove only `inbox.sqlite`. To uninstall, turn off automatic startup, quit and delete the EXE or the extracted source folder. Settings and history remain in the data folder until removed separately.

## Code signing policy

The current Windows release is unsigned. The SHA-256 file checks integrity and does not authenticate the publisher. [dunsberg](https://github.com/dunsberg) maintains the repository and reviews releases. The [Windows build](.github/workflows/windows.yml) runs on GitHub-hosted Windows runners and produces a downloadable artifact. It does not yet request or apply any certificate. See [privacy and removal](#privacy-and-removal) above.

## Development

Run `python -B -m unittest -v` for synthetic feed, read sync and persistence tests. Run `.\Start.cmd --check` on Windows to check installation and imports without opening the panel. Live database access and app navigation require separate manual checks.

To build the Windows x64 executable, install the pinned dependencies in a clean 64-bit Python environment (tested on CPython 3.14.2), then run

```powershell
python -m pip install pyinstaller==6.22.3
python -B build_windows.py
```

The output is `dist\AgentInbox.exe`. See [third-party notices and library sources](THIRD_PARTY.md).

The source code is under the [MIT License](LICENSE). Dependencies retain their own licenses. Application icons are read from locally installed software at runtime.
