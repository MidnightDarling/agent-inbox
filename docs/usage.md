# Subscription usage

**[English](usage.md)** · [简体中文](usage.zh-CN.md) · [繁體中文](usage.zh-TW.md) · [Deutsch](usage.de.md) · [Back to the README](../README.md)

Howlbox can also read how much of your subscription you have used. The figures appear in the **USAGE** view of [the panel](../README.md#macos).

| App | Periods | Where the figures come from | Goes online |
| --- | --- | --- | --- |
| Claude | 5 hours, week, week of a single model, spend limit | The usage history that Claude desktop saves. It can be a day or more behind and has no reset times. Command-line Claude Code can pass on newer figures with reset times (including gateway spend limits) through its status line. If you allow it, the command-line `claude` itself is asked as well, with the request behind its own `/usage` screen (`get_usage`). That is live, and has the weekly limit of a single model, such as Fable, too. | Only if you switch on live usage, at the moments named below |
| GPT | Week, and 5 hours if your account has that limit | The limits that Codex writes to its local session logs, as of its latest local reply; plus optional live queries via `codex app-server` (`account/rateLimits/read`). On a Mac the ChatGPT app brings the `codex` this takes; elsewhere `codex` has to be installed. | Only if you switch on live usage, at the moments named below |
| Antigravity | 5 hours, week, each for Google’s own models and for Claude’s | Google’s own `agy usage --json`, if the tool is installed, in version 1.5.28 or newer. | Yes, only after you allow it, at the moments named below |
| Grok | Week, or month | The weekly figure that Grok Bot, the desktop app, keeps for itself, with its reset time. If you allow it, the command-line `grok` is asked as well: a 1.x with the request behind its own `/usage` screen (`x.ai/billing`), a 2.x with `grok usage --json`. | Only if you switch on live usage, at the moments named below |
| Hermes | 5 hours, week, month | The limits of the Kimi coding plan whose key Hermes works with, through Hermes’s own `hermes usage --json`. Hermes needs a small plugin for it, which we offer. | Yes, only after you allow it, at the moments named below |
| Muse | Week | muse.ai itself, as the settings page of Muse asks it. You sign in there once, in a window that the switch opens. On macOS 14 or newer. | Yes, only after you allow it, at the moments named below |

**When a tool is asked.** When the panel starts, after a new reply of that app, when you come to look at the usage view and a figure in it is more than a minute old, and when you press the refresh key; otherwise at most every five minutes. Two questions are at least fifteen seconds apart. One that failed is put again after half a minute, and then at growing intervals.

**Live usage of Claude** takes the command-line `claude`, signed in to your Claude account on this computer. The Claude desktop app has a login of its own, which does not count: run `claude auth login` once in a terminal. As long as nobody has signed in, the card says so. Howlbox gives `claude` no prompt, so asking takes nothing from your allowance. Anthropic calls this request experimental. Should a new version of `claude` change it, the card goes back to the usage history and says how old that is. A limit that only `claude` knows stays until it resets, and says how old it is as well.

**Grok’s week** is the figure Grok Bot shows in its account menu. Grok Bot looks it up when it starts, when you open that menu, and when you send a message and the last look is more than five minutes old. What your bots use up while they work is in it from the next look on. A figure that is no longer fresh says how old it is. On The X Subscription, Grok Bot, Grok Build and the Grok apps share one weekly allowance, so what you use in any of them counts. On an older plan Grok Bot has an allowance of its own, and the card calls it by its name. If you are in several teams, it is the week of the one Grok Bot looked up last. A trial has no weekly limit, so none is shown.

**Live usage of Grok** takes the command-line `grok` (Grok Build), version 1.0.116 or newer, or of the 2.x version 2.0.25 or newer, signed in to your Grok account on this computer. Grok Bot has a login of its own, which does not count: run `grok login` once in a terminal. `grok` updates itself when you open it, unless you told it not to. If yours is too old, the card says so, and `grok update` helps. Howlbox does not ask an older one, because some of those delete old conversations as soon as they run. It gives `grok` no prompt, so asking takes nothing from your allowance. The card then shows whichever is newer, what `grok` told or what Grok Bot looked up. On an older plan these are two allowances, and it shows both, each by its name. It shows both as well if you are signed in to the two with different accounts; the line without a name is then Grok Bot’s. If you use Grok only in a terminal, you do not need Grok Bot for this: the first run offers Grok to you as well. What you said to Grok in a terminal is not read; Howlbox shows only the replies of Grok Bot.

**The Kimi plan behind Hermes.** Hermes has no limits of its own; it works through the plans and keys you give it. If its main agent has the key of a Kimi coding plan, Howlbox can ask Hermes how much of that plan is used, and Hermes asks Kimi. As it comes, Hermes cannot do that yet. [A small plugin of ours](../integrations/hermes/kimi-coding-usage/README.md) teaches it. To install it, run this once in a terminal:

```bash
hermes -p default plugins install MidnightDarling/howlbox/integrations/hermes/kimi-coding-usage
```

Hermes may say that the plugin is not enabled, but it works as soon as it is there. From then on the usage view offers the switch; without the plugin there is none. Everybody who has a key of the same plan draws on the same limits, so the card shows what all of you used together. Older plans have a weekly limit, newer ones do not. Kimi does not document how to ask for this, so a change on its side can make the card go away.

**The last 7 days.** Unfolded, the cards of Claude, GPT, Antigravity and Hermes also show the tokens used on each of the last seven days, today last, and their sum. They are added up from the counts that Claude Code, Codex, Antigravity and Hermes write into their session records on this computer, without going online. Hermes keeps only the sum of each conversation. One that ran over several days is shared out by how often it was answered on each of them, so its figures by day are close, but not exact; under the pointer “Last 7 days” says “Estimated”. What was read again from the cache is left out. Use on another computer or on the web is not in these records, so the sum is not the figure your plan goes by.

**On this computer.** Antigravity’s records also tell who took those tokens. Its card keeps your own conversations apart from subagents (“Subagents etc.” also counts swarms and what is no longer in Antigravity’s list of conversations, such as archived ones) and says for each model what share of them it took, how much it read, how much it wrote, and how much of what it read came from its cache. When a conversation grows long, or when you enter `/compact`, Antigravity sums up what came before, and that takes tokens, too. They have a line of their own, “Compaction”, because the records do not say which model did it. The shares, like the days, leave out what was read again from the cache. “In” counts it, so it is much larger than the sum of the days. None of this needs `agy` or goes online: where the tool is missing or not allowed, the card shows the last seven days by themselves.

Hermes’s card has the same table by model, over all of its agents and whichever company a model was had from. It counts what Hermes did on this computer, with every model, while the limits above it are those of the Kimi plan and count everybody who shares it. Without a Kimi plan to ask for, the card shows the last seven days by themselves.

The cards of Claude and GPT have the same table by model, too, added up from the records that Claude Code and Codex keep on this computer: Claude Code names the model beside each answer, Codex at the beginning of each turn. Each answer is one step. Their tables do not split your own conversations from subagents, and have no line for compaction. Chats with Claude in its app or on the web are not in these records.

Reading Claude, Grok and local GPT usage opens no login or token. Howlbox never sees the login that `agy`, `claude`, `codex` or `grok` uses, nor the key that `hermes` uses. Once a figure’s reset time has passed, it is no longer shown. Claude’s separate weekly limit for a single model is known only where `claude` is asked.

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
