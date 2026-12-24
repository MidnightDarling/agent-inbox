# Kimi coding plan usage for Hermes

As it comes, [Hermes](https://github.com/NousResearch/hermes-agent) cannot tell how much of a Kimi coding plan is used. This plugin teaches it: the five hours, the week (older plans have one) and the month, each with its reset time. Howlbox then shows them on Hermes’s usage card. In Hermes itself they show in `/usage` in a chat that runs on Kimi, in `hermes usage --provider kimi-coding`, and where a model is picked.

## Install

Hermes fetches it and puts it in place with one command:

```bash
hermes -p default plugins install MidnightDarling/howlbox/integrations/hermes/kimi-coding-usage
```

`-p default` names Hermes’s main agent, the one Howlbox asks. Hermes warns that the plugin is not from its own catalog, and looks its files through before it installs them. It may also ask whether to enable the plugin, or say that it is not enabled. This one works as soon as it is there, whatever you answer.

After that, the usage view of Howlbox offers the switch for Kimi on Hermes’s card. It is off until you turn it on.

The plugin needs the key of a Kimi coding plan in that agent, as `KIMI_API_KEY` or added with `hermes auth`. Such a key starts with `sk-kimi-`. It was tried inside Hermes 0.23.2 and 1.0.2, on a Mac.

To bring it up to date:

```bash
hermes -p default plugins update kimi-coding-usage
```

One that came from its old address (`…/plugins/kimi-coding-usage`) goes on working, but finds no update there. Run the install command again with `--force` at its end.

To take it out:

```bash
hermes -p default plugins remove kimi-coding-usage
```

## What it does with your key

- The key goes to Kimi (`https://api.kimi.com/coding/v1/usages`) and to nobody else. The plugin does not write it down or print it.
- Only keys of a plan are used. One that Hermes keeps for another address, such as the gateway of a company, stays where it is. Where Kimi is switched off in Hermes (`providers.kimi-coding.enabled: false`), nothing is asked.
- No prompt is sent, so asking takes nothing from the plan.
- Where Hermes holds several keys, they are tried in turn until Kimi knows one, and the limits of that one are told. Which of them Hermes takes for a chat is not touched.
- Everything else about Kimi in Hermes stays as it is. The plugin takes the provider that Hermes brings, whatever its version, and adds one question to it.
- When to ask is up to Hermes: it does when you do, and by itself where it shows limits, such as while a model is being picked. Howlbox has Hermes ask at the moments its [usage guide](../../../docs/usage.md) names, and says until when it waits (`HOWLBOX_WAITS_UNTIL`); after that the plugin asks Kimi nothing.

## What can go wrong

Kimi does not describe this address in its documents; its own command-line tool uses it. If Kimi changes it, the figures are gone until this plugin is mended, and chats go on as before.

With `plugins.isolation: host` Hermes runs plugins in a program of their own. A provider does not come through that whole, so there the plugin stays out: chats with Kimi go on as before, and there are no figures.

Once Hermes can ask by itself ([pull request 98320](https://github.com/NousResearch/hermes-agent/pull/98320) there), nobody needs this plugin any more.

## Tests

With made-up answers and nothing online, from the root of the repository:

```bash
python3 -B -m unittest discover -s integrations/hermes/kimi-coding-usage/tests
```

`tests/in_hermes.py` runs the plugin inside a Hermes that is on the computer, in a throwaway home and with a made-up key. Its first lines say how to start it.
