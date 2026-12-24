# howlbox-guide

Lets an agent install [Howlbox](../../README.md) on a person's Mac and lead them through the few steps only they can take. Made for people who would rather not open a terminal, and for the agents they ask.

If you are such an agent, [`SKILL.md`](skills/howlbox-guide/SKILL.md) is written for you.

## Use it without installing anything

Send this to an agent that can run commands on your Mac:

```text
Install Howlbox for me. Follow https://github.com/MidnightDarling/howlbox/tree/main/plugins/howlbox-guide and lead me through it one step at a time.
```

## Keep it as a skill

Then "install Howlbox", "Howlbox won't open" or "update Howlbox" is enough.

| Agent | In a terminal |
| --- | --- |
| Claude Code | `claude plugin install howlbox-guide --marketplace MidnightDarling/howlbox` |
| Codex | `codex plugin marketplace add MidnightDarling/howlbox`, then `codex plugin add howlbox-guide@howlbox` |
| Antigravity | `agy plugin install https://github.com/MidnightDarling/howlbox/tree/main/plugins/howlbox-guide` |
| Grok Build | `grok plugin install "MidnightDarling/howlbox#plugins/howlbox-guide"` |
| Hermes | `hermes plugins install MidnightDarling/howlbox/plugins/howlbox-guide`, and yes when it asks whether to enable it |
| Several at once | `npx skills add MidnightDarling/howlbox --skill howlbox-guide -g`, which needs Node.js |

Grok Build also finds the plugins that Claude Code has on the same computer, so there is nothing to install twice. That is Grok Build in the terminal. Its window, the Agents Window, takes a list of plugins like ours only on a Teams or Enterprise plan, where an admin adds the address of this repository under Dashboard, Plugins & MCPs. We have not tried that one.

Once Codex knows our list, the ChatGPT app has it among its plugins as well, under the name Howlbox.

## What it does on your Mac

The work is done by one short script, [`howlbox.sh`](skills/howlbox-guide/scripts/howlbox.sh), with the tools every Mac has. It fetches the newest release from GitHub, compares it with the checksum published beside it, looks at the app's seal, has the app check itself and puts it into Applications. The Howlbox that was there before goes to the Trash, after you said yes and once the new one is known to start.

The checksum shows that the download arrived whole. It does not prove who published it, and Howlbox has no certificate of Apple's. macOS stops a copy that your browser saved until you allow it. It does not stop one that the script fetched, so your agent asks you first.

It never asks for a password, never takes off the mark a browser puts on what it saves, and changes no setting of your Mac or of Howlbox. Which apps Howlbox may read, and whether it starts at login, stays for you to choose.

The packaged app needs a Mac with Apple silicon. For other computers the guide says what there is.

## One folder for every agent

| File | Who reads it |
| --- | --- |
| `plugin.json` | Codex, Hermes, Grok Build and others that follow the open standard [Agent Plugins](https://agent-plugins.org). What ChatGPT and Codex show beside the plugin, its name, its picture and three things to say, is in it under `extensions` |
| `.claude-plugin/plugin.json` | Claude Code |
| `.antigravity-plugin/plugin.json` | Antigravity, which takes the name, the picture and the three things to say from here |
| `skills/howlbox-guide/` | All of them: [Agent Skills](https://agentskills.io) is the one format they share |
| `assets/icon.png` | Whoever shows a picture beside a plugin: the open standard looks for it there |

Our list of plugins, by which an agent finds this one and [`howl`](../howl/README.md), lies in the root of the repository, once for each place an agent looks in:

| File | Who reads it |
| --- | --- |
| [`.claude-plugin/marketplace.json`](../../.claude-plugin/marketplace.json) | Claude Code, Grok Build in the terminal and `npx skills` |
| [`.agents/plugins/marketplace.json`](../../.agents/plugins/marketplace.json) | Codex and the ChatGPT app |
| [`.cursor-plugin/marketplace.json`](../../.cursor-plugin/marketplace.json) | the window of Grok Build, and Cursor |

Antigravity and Hermes have no such list: they take a plugin by its address, as in the table above, or from the shop of their own makers.

The manifests say the same, the lists as well, and a test holds them to it. Raise the version in all three manifests with every change, or an installed copy is not brought up to date.

## Tests

From the root of the repository, with a made-up release and nothing online:

```bash
python3 -B -m unittest discover -s plugins/howlbox-guide/tests
```

The tests of the script take a Mac with Apple silicon; elsewhere they are passed over.
