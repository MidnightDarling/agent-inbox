# Subscription usage

**[English](usage.md)** · [简体中文](usage.zh-CN.md) · [Deutsch](usage.de.md) · [Back to the README](../README.md)

Howlbox can also read how much of your subscription you have used. The figures appear in the **USAGE** view of [the panel](../README.md#macos).

| App | Periods | Where the figures come from | Goes online |
| --- | --- | --- | --- |
| Claude | 5 hours, week, spend limit | The usage history that Claude desktop saves. It can be a day or more behind and has no reset times. Command-line Claude Code can pass on newer figures with reset times (including gateway spend limits) through its status line. | No |
| GPT | 5 hours, week | The limits that Codex writes to its local session logs, as of its latest local reply; plus optional live queries via `codex app-server` (`account/rateLimits/read`) if `codex` is installed. | Only if you switch on live usage: on start, after a new reply or manual refresh, and otherwise at most every five minutes |
| Antigravity | 5 hours, week | Google’s own `agy usage --json`, if the tool is installed. | Yes, only after you allow it: on start, after a new reply or manual refresh, and otherwise at most every five minutes |

**The last 7 days.** Unfolded, the cards of Claude, GPT and Antigravity also show the tokens used on each of the last seven days, today last, and their sum. They are added up from the counts that Claude Code, Codex and Antigravity write into their session records on this computer, without going online. What was read again from the cache is left out. Use on another computer or on the web is not in these records, so the sum is not the figure your plan goes by.

**On this computer.** Antigravity’s records also tell who took those tokens. Its card keeps your own conversations apart from subagents (“Subagents etc.” also counts what is no longer in Antigravity’s list of conversations, such as archived ones) and says for each model what share of them it took, how much it read, how much it wrote, and how much of what it read came from its cache. When a conversation grows long, or when you enter `/compact`, Antigravity sums up what came before, and that takes tokens, too. They have a line of their own, “Compaction”, because the records do not say which model did it. The shares, like the days, leave out what was read again from the cache. “In” counts it, so it is much larger than the sum of the days. None of this needs `agy` or goes online: where the tool is missing or not allowed, the card shows the last seven days by themselves.

Reading Claude and local GPT usage opens no login or token. Howlbox never sees the login that `agy` or `codex` uses. Once a figure’s reset time has passed, it is no longer shown. Claude’s separate weekly limit for a single model isn’t included. Hermes and Grok aren’t covered yet.

To get the newer Claude Code figures, let Claude Code (2.1.80 or later) pass its status line data to `usage.py`. Add this to `~/.claude/settings.json` with your own paths (on Windows, Python is in `panel\.venv\Scripts\python.exe`):

```json
{
  "statusLine": {
    "type": "command",
    "command": "'/path/to/howlbox/panel/.venv/bin/python' -B '/path/to/howlbox/src/howlbox/usage.py'"
  }
}
```

The command saves only the limit percentages, their reset times and the time of the reading. With no extra arguments it prints nothing, so the status line stays empty. If you already use a status line program, append `-- /path/to/your-status-script` (plus any flags it takes) to the command above so `usage.py` pipes the same JSON input straight on to your script.
