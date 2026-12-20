# Releasing Howlbox

How a version of Howlbox is numbered, what has to be true before it goes out, and who publishes it.

**Alice publishes.** Agents prepare everything up to a draft: the release pull request, the tag once she has said yes, the builds, the checksums. Publishing the release on GitHub is Alice's step.

Howlbox has not published a release yet. Its first one is planned as `v1.0.0`.

## Version numbers

Versions follow [Semantic Versioning](https://semver.org/): `MAJOR.MINOR.PATCH`, and the tag is the version with a `v` in front, such as `v1.0.0`. The program has no public interface for other code, so the parts are chosen by what changes for the person using it:

| Part | Raise it when | Examples |
| --- | --- | --- |
| MAJOR | Saved settings or history stop working as they are | The data format changes, the data folder moves, a platform or an app is dropped |
| MINOR | There is something new to see or use | A new app, view, setting or platform, a new command in a plugin |
| PATCH | Something that was wrong is put right | Fixes, wording, performance |

- A trial build is tagged `v1.0.0-rc.1`, `v1.0.0-rc.2` and so on, and is marked as a pre-release.
- Ming's releases of Agent Inbox keep their own numbers, `v0.1.0` to `v0.7.5` so far. Howlbox starts at `v1.0.0` and never uses a `v0` number, so a version always tells which of the two it belongs to.
- The number is written in one place, `VERSION` in `alerts.py`; the settings window, the web panel and the Windows build all read it from there. It must be three plain numbers, because the Windows build turns it into the executable's file version. A trial build keeps the plain number there and carries `-rc.N` only in its tag.

## A release is a tag

- The `Unreleased` section of [CHANGELOG.md](CHANGELOG.md) becomes the section of the new version, with its date.
- The tag is put on the commit that holds that change.
- The installers and their SHA-256 values are built by the workflows from that tag, never on someone's own computer.
- The notes of the GitHub release are that changelog section, as it is written. Nothing is generated from commit messages.

| Platform | Files | State |
| --- | --- | --- |
| Windows x64 | `AgentInbox.exe` and `AgentInbox.exe.sha256` | Built by the [Windows workflow](.github/workflows/windows.yml), which is started by hand and does not yet start from a tag |
| macOS | A packaged app and its checksum file | Not built yet; packaging and a macOS workflow are planned |

The file names are today's; the program has not been renamed yet. Neither build is signed. A checksum shows that a download is intact; it does not prove who published it. The READMEs say so and have to keep saying so until that changes.

Until the macOS build and workflow exist, steps 2 and 7 to 9 below cannot be completed for macOS, so no release can be published by this checklist yet.

## Checklist

Work through it in order. Steps 1 to 5 are one release pull request against `main`.

1. **Scope.** Every pull request meant for this version is merged. Nothing half-finished is on `main`.
2. **Tests on Windows and on macOS.** All four suites in [CONTRIBUTING.md](CONTRIBUTING.md#tests) pass on both systems. Say in the pull request where each one ran. Today the Windows workflow runs only the root suite, and nothing runs on macOS automatically, so the rest is run by hand.
3. **Version.** `VERSION` holds the new number.
4. **Changelog.** In [CHANGELOG.md](CHANGELOG.md) the heading `## [Unreleased]` gets a new heading `## [X.Y.Z] - YYYY-MM-DD` under it that takes over its entries, so a fresh empty `Unreleased` stays on top. The links at the bottom of the file point at the new tag.
5. **Documents match what ships.** The three READMEs (version, download links, supported systems, screenshots), [PRIVACY.md](PRIVACY.md), `THIRD_PARTY.md` and `licenses/` describe this version and its bundled dependencies.
6. **Tag.** After the release pull request is merged, and with Alice's yes, the tag `vX.Y.Z` goes on that merge commit on `main`. Put a trial tag first if the builds have not been tried on real machines.
7. **Build.** The workflows build the installers and their checksum files from the tag.
8. **Checksums.** Download the files as a user would and compare each one's checksum with its checksum file. On macOS:

   ```bash
   shasum -a 256 AgentInbox.exe
   ```

   The 64 characters it prints have to be the ones in `AgentInbox.exe.sha256`. Compare them this way, not with `shasum -c`: that fails on a checksum file whose line ends the Windows way. For Windows the command is in the README under [Download verification](README.md#download-verification).
9. **Try the real thing.** On one real machine per platform, without Python installed: the downloaded file starts, shows replies, plays a sound, quits, and still opens the history and settings left by the previous version.
10. **Alice publishes.** She publishes the GitHub release for the tag, with the installers, their checksum files and this version's changelog section as the notes.

After publishing: open the download links in the three READMEs and confirm they fetch the new files.

## What never happens

- A release published, or a tag pushed, without Alice's yes for that release.
- A tag pushed to Ming's repository, or a version number of his line reused here.
- Files built on a personal computer attached to a release.
- A release from a commit that is not on `main`.
- A published release edited to swap its files. A mistake is fixed by a new PATCH version.
