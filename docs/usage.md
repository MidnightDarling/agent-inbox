# Subscription usage

**[English](usage.md)** · [简体中文](usage.zh-CN.md) · [Deutsch](usage.de.md) · [Back to the README](../README.md)

Howlbox can also read how much of your subscription you have used. The figures appear in the **USAGE** view of [the panel](../README.md#macos).

| App | Periods | Where the figures come from | Goes online |
| --- | --- | --- | --- |
| Claude | 5 hours, week, week of a single model, spend limit | The usage history that Claude desktop saves. It can be a day or more behind and has no reset times. Command-line Claude Code can pass on newer figures with reset times (including gateway spend limits) through its status line. If you allow it, the command-line `claude` itself is asked as well, with the request behind its own `/usage` screen (`get_usage`). That is live, and has the weekly limit of a single model, such as Fable, too. | Only if you switch on live usage, at the moments named below |
| GPT | 5 hours, week | The limits that Codex writes to its local session logs, as of its latest local reply; plus optional live queries via `codex app-server` (`account/rateLimits/read`). On a Mac the ChatGPT app brings the `codex` this takes; elsewhere `codex` has to be installed. | Only if you switch on live usage, at the moments named below |
| Antigravity | 5 hours, week | Google’s own `agy usage --json`, if the tool is installed. | Yes, only after you allow it, at the moments named below |
| Hermes | 5 hours, week, month | The limits of the Kimi coding plan whose key Hermes works with, through Hermes’s own `hermes usage --json`. Hermes needs a small plugin for it, which we offer. | Yes, only after you allow it, at the moments named below |

**When a tool is asked.** When the panel starts, after a new reply of that app, when you come to look at the usage view and a figure in it is more than a minute old, and when you press the refresh key; otherwise at most every five minutes. Two questions are at least fifteen seconds apart. One that failed is put again after half a minute, and then at growing intervals.

**Live usage of Claude** takes the command-line `claude`, signed in to your Claude account on this computer. The Claude desktop app has a login of its own, which does not count: run `claude auth login` once in a terminal. As long as nobody has signed in, the card says so. Howlbox gives `claude` no prompt, so asking takes nothing from your allowance. Anthropic calls this request experimental. Should a new version of `claude` change it, the card goes back to the usage history and says how old that is. A limit that only `claude` knows stays until it resets, and says how old it is as well.

**The Kimi plan behind Hermes.** Hermes has no limits of its own; it works through the plans and keys you give it. If its main agent has the key of a Kimi coding plan, Howlbox can ask Hermes how much of that plan is used, and Hermes asks Kimi. As it comes, Hermes cannot do that yet. [A small plugin of ours](../plugins/kimi-coding-usage/README.md) teaches it. To install it, run this once in a terminal:

```bash
hermes -p default plugins install MidnightDarling/agent-inbox/plugins/kimi-coding-usage
```

Hermes may say that the plugin is not enabled, but it works as soon as it is there. From then on the usage view offers the switch; without the plugin there is none. Everybody who has a key of the same plan draws on the same limits, so the card shows what all of you used together. Older plans have a weekly limit, newer ones do not. Kimi does not document how to ask for this, so a change on its side can make the card go away.

**The last 7 days.** Unfolded, the cards of Claude, GPT, Antigravity and Hermes also show the tokens used on each of the last seven days, today last, and their sum. They are added up from the counts that Claude Code, Codex, Antigravity and Hermes write into their session records on this computer, without going online. Hermes keeps only the sum of each conversation. One that ran over several days is shared out by how often it was answered on each of them, so its figures by day are close, but not exact; the card says so under the pointer. What was read again from the cache is left out. Use on another computer or on the web is not in these records, so the sum is not the figure your plan goes by.

**On this computer.** Antigravity’s records also tell who took those tokens. Its card keeps your own conversations apart from subagents (“Subagents etc.” also counts what is no longer in Antigravity’s list of conversations, such as archived ones) and says for each model what share of them it took, how much it read, how much it wrote, and how much of what it read came from its cache. When a conversation grows long, or when you enter `/compact`, Antigravity sums up what came before, and that takes tokens, too. They have a line of their own, “Compaction”, because the records do not say which model did it. The shares, like the days, leave out what was read again from the cache. “In” counts it, so it is much larger than the sum of the days. None of this needs `agy` or goes online: where the tool is missing or not allowed, the card shows the last seven days by themselves.

Hermes’s card has the same table by model, over all of its agents and whichever company a model was had from. It counts what Hermes did on this computer, with every model, while the limits above it are those of the Kimi plan and count everybody who shares it. Without a Kimi plan to ask for, the card shows the last seven days by themselves.

Reading Claude and local GPT usage opens no login or token. Howlbox never sees the login that `agy`, `claude` or `codex` uses, nor the key that `hermes` uses. Once a figure’s reset time has passed, it is no longer shown. Claude’s separate weekly limit for a single model is known only where `claude` is asked. Grok isn’t covered yet.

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
