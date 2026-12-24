# When macOS stops it

macOS says that Apple could not verify Howlbox, and offers only **Done** and **Move to Trash**. It says so of every app without a certificate of Apple's that a browser, a mail or a chat app saved, whether the app is good or bad.

## A fresh copy

The script fetches the release itself, compares it with its checksum and puts it in the place of the stopped copy. macOS does not ask about a copy that came this way, so the question whether the user trusts Howlbox has to be put to them here. Tell them, in one message:

1. To press **Done** for now.
2. If they asked to have the block taken away: [why not](#what-never-to-do-about-it).
3. That a fresh copy can be had from the release, how much there is to fetch, as `look` told, and that the stopped one goes to the Trash.
4. That Howlbox is open source, that its code lies on [GitHub](https://github.com/MidnightDarling/howlbox) for everybody to read, and that neither Apple nor anybody else has vouched for the finished app. Do they trust it, and shall the copy be fetched?

With their yes:

```bash
sh "<skill_dir>/scripts/howlbox.sh" install --replace
```

Then [open it together](../SKILL.md#3-open-it-together). If they would rather not, offer to move Howlbox to the Trash. The file the stopped copy came in may still lie in Downloads or in the chat: unless it was from a release, tell them to throw it away too.

## The copy they have

Only where a fresh one does not help: GitHub cannot be reached, the user wants to keep the copy they have, or an agent fetched it with this very script and macOS stopped it all the same.

Ask first where it came from. Howlbox is released at [MidnightDarling/howlbox](https://github.com/MidnightDarling/howlbox/releases) and at [MidnightDarling/agent-inbox](https://github.com/MidnightDarling/agent-inbox/releases), where its own UPDATE sign leads. If it came from anywhere else, advise against opening it.

1. Open the page of System Settings for them, or let them go there: **Privacy & Security**, then down to **Security**.

   ```bash
   open "x-apple.systempreferences:com.apple.settings.PrivacySecurity.extension?Security"
   ```

2. There it says that Howlbox was blocked, with the button **Open Anyway** beside it. The user presses it, confirms once more and types the password of their Mac. All three are theirs to do.
3. From then on it opens like any other app.

The button is there for about an hour after the app was stopped. If it is missing, let them open Howlbox once more and come back. If it stays missing, the Mac may belong to a company or a school. Then whoever looks after it decides, and a fresh copy is no way round that. These are the steps [Apple describes](https://support.apple.com/guide/mac-help/open-a-mac-app-from-an-unknown-developer-mh40616/mac).

## What never to do about it

- Do not take the mark off the file (`xattr -d com.apple.quarantine`). A copy nobody knows the origin of would pass unasked. The fresh one passes unasked too, but it is known to come from the release.
- Do not switch the check off for the whole Mac (`spctl --master-disable`). It would stay off for every app they ever download.

## What macOS says

| English | 中文 | Deutsch |
| --- | --- | --- |
| Done | 完成 | Fertig |
| Move to Trash | 移到废纸篓 | In den Papierkorb legen |
| Privacy & Security | 隐私与安全性 | Datenschutz & Sicherheit |
| Security | 安全性 | Sicherheit |
| Open Anyway | 仍要打开 | Dennoch öffnen |
