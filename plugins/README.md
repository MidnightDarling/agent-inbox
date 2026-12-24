# Plugins

What other programs can take from Howlbox. Every plugin has a folder of its own here, with its page, its manifests and its tests. Nothing runs from this folder, and Howlbox itself works without any of it: the program a plugin is made for fetches it from here and keeps its own copy.

There are two kinds, and they are not used in the same way.

## For agents

These give an agent something new to do. Once one is installed, you ask for it in a chat, by its name or in your own words.

| Plugin | What the agent does with it | Made for |
| --- | --- | --- |
| [`howl`](howl/README.md) | Composes in characters and hangs the piece in Howlbox’s hall | Claude Code, Codex, Antigravity |
| [`howlbox-guide`](howlbox-guide/README.md) | Installs Howlbox on a Mac and leads you through the steps only you can take | Claude Code, Codex, Antigravity, Grok Build, Hermes |

## For Hermes itself

This one is a part for the program, not a skill for the agents in it. There is nothing in it to call in a chat, and Claude Code, Codex and the others cannot use it.

| Plugin | What it adds | Made for |
| --- | --- | --- |
| [`kimi-coding-usage`](kimi-coding-usage/README.md) | Lets Hermes tell how much of a Kimi coding plan is used, so that Howlbox can show it | Hermes only |

## How to tell them apart

A plugin for agents has a `skills/` folder and a `plugin.json`, and it is listed in [`.claude-plugin/marketplace.json`](../.claude-plugin/marketplace.json), where the agents’ programs look for it. The part for Hermes has a `plugin.yaml` and Python code instead. It is left out of that list on purpose, because the programs that read the list could not run it.

How each one is installed is on its own page. What a change to a plugin has to keep is in [CONTRIBUTING.md](../CONTRIBUTING.md).
