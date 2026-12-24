# Updating and removing

## Updating

Howlbox never updates itself. Once a day it asks GitHub whether there is a newer version, and then the word UPDATE lights up at its top. The sign leads to the download page, but a copy that a browser fetches there is stopped by macOS once more. The script spares them that.

1. Say which version they have, which one is newest and how much there is to fetch, and in a sentence or two what is new, from the [changelog](https://github.com/MidnightDarling/howlbox/blob/main/CHANGELOG.md). History, settings and connected apps stay as they are, and the old version goes to the Trash. Ask whether to go on.
2. With their yes, and if `look` said `running: yes`, ask them to put the panel away, with the rightmost of its three lights. On the folded panel the first press only turns the lights into buttons.
3. Run:

   ```bash
   sh "<skill_dir>/scripts/howlbox.sh" install --replace
   ```

   If it ends with anything but 0, see [the codes](../SKILL.md#2-install).
4. [Open it together](../SKILL.md#3-open-it-together). UPDATE is gone then. What was to be known for tomorrow, they know.

## Removing

1. If `~/Library/LaunchAgents/io.github.midnightdarling.howlbox.plist` is there, Howlbox starts at login. Let them switch that off in its setup first, or the entry stays behind. If Howlbox no longer opens, move that file to the Trash, with their yes.
2. Ask them to put the panel away, with the rightmost of its three lights.
3. Move `Howlbox.app` to the Trash, with their yes. Move it, do not delete it.
4. Ask whether their data should go too, and leave it if they are not sure. It lies in `~/Library/Application Support/Howlbox`: the history, the settings, and in `gallery` the pieces of art that were made for them. A folder `AgentInbox` beside it holds a copy that an earlier version left. It goes too, unless they still use Agent Inbox. Offer to put `gallery` somewhere safe first, for nothing brings it back.

[PRIVACY.md](https://github.com/MidnightDarling/howlbox/blob/main/PRIVACY.md) names every file in that folder, and the two folders the system's web engine makes for it.
