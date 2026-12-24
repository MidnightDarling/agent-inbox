# Security

How to report a security or privacy problem in Howlbox, and what counts as one.

## Which versions get fixes

The latest release. A fix goes to `main` and comes out in the next release; an older release is not patched on its own.

## What counts

Howlbox reads private records on your computer, so a broken promise of [PRIVACY.md](PRIVACY.md) is a security problem here, not an ordinary bug:

- Anything is read from an app you did not connect in the web panel.
- The program uses the network in a way [PRIVACY.md](PRIVACY.md) does not describe. Today that page describes one use: asking GitHub for the number of the newest version.
- Reply text, a login, a token or any other of your data leaves the computer.
- A vendor is asked for usage without your switch for that app being on.
- Another app's files are written to, or its saved login is read.
- The plugin that we offer for Hermes, [`kimi-coding-usage`](integrations/hermes/kimi-coding-usage/README.md), sends the key of a Kimi plan to anybody but Kimi, writes it down or prints it.

So is anything that lets a record, a file or a link the panel handles make it run a program or reach a file it was not meant to.

These are known and written down, not reports: the installers are not signed, and the data folder is not encrypted, so someone who can already open the files of your user account can read it.

## How to report

Use GitHub's private **Report a vulnerability** form, on the **Security** tab of this repository. Do not put the details into a public issue or pull request.

An ordinary bug, or a sentence in the documents that is not true, goes into an issue instead.

Say which version or commit, which system, what you did and what happened. Use made-up records to show it: do not send your database, your transcripts or screenshots of real conversations.

## What to expect

This is a small project, kept by one person with the help of AI agents. There is no bounty and no promised answering time. A confirmed problem is fixed in the next release, named in [CHANGELOG.md](CHANGELOG.md), and credited to you if you want that.
