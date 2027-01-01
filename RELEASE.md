# Releasing Howlbox

How a version of Howlbox is numbered, what every release has to keep working, what is checked before one goes out, and who publishes it.

**Alice publishes.** Agents prepare everything up to a draft: the release pull request, the tag once she has said yes, the builds, the checksums. Publishing the release on GitHub is Alice's step.

Howlbox's first release is `v1.0.0`.

## Version numbers

Versions follow [Semantic Versioning](https://semver.org/): `MAJOR.MINOR.PATCH`, and the tag is the version with a `v` in front, such as `v1.0.0`. The program has no public interface for other code, so the parts are chosen by what changes for the person using it:

| Part | Raise it when | Examples |
| --- | --- | --- |
| MAJOR | Saved settings or history stop working as they are | The data format changes, the data folder moves, a platform or an app is dropped |
| MINOR | There is something new to see or use | A new app, view, setting or platform, a new command in a plugin |
| PATCH | Something that was wrong is put right | Fixes, wording, performance |

- A trial build is tagged `v1.0.0-rc.1`, `v1.0.0-rc.2` and so on, and is marked as a pre-release.
- Ming's releases of Agent Inbox keep their own numbers, `v0.1.0` to `v0.7.5` so far. Howlbox starts at `v1.0.0` and never uses a `v0` number, so a version always tells which of the two it belongs to.
- The number is written in one place, `VERSION` in `src/howlbox/alerts.py`; the settings window, the web panel, the Windows build and the macOS build all read it from there. It must be three plain numbers, because the Windows build turns it into the executable's file version. A trial build keeps the plain number there and carries `-rc.N` only in its tag.

## What every release keeps working

**Both systems.** A change made for one system must not break the other. Two tests in `tests/test_system.py` keep the platform backends in step (`test_every_backend_offers_the_same_names`, `test_windows_backend_has_no_top_level_windows_imports`); they do not replace a run on the other system.

**What the user already has.** An upgrade keeps the history and the settings that are on the computer, also for someone coming from Ming's Agent Inbox. As the code stands:

- Howlbox keeps its data in `Howlbox` (`~/Library/Application Support/Howlbox` on macOS, `%LOCALAPPDATA%\Howlbox` on Windows). When started for the first time with no history or settings in `Howlbox` yet and an earlier `AgentInbox` folder beside it, Howlbox copies `inbox.sqlite`, `panel.json`, `settings.json`, and wake/first-run state over without altering `AgentInbox`, and upgrades 7-app `inbox.sqlite` / `tones` records to the five apps that Howlbox 2.0.0 supported. What could not be copied, or was cut short, is made good by the next start: until then a note, `carry-over.json`, says what is missing, and the old history is added to what came in meanwhile. Before that note is there, nothing of Howlbox's own may begin, or the next start would take it for all there is (`panel/panel_moving.py`).
- Howlbox opens that same history. If `panel.json` does not exist yet, it reads `settings.json` once at its first start and never writes it.
- An upgrade never asks the user to connect their apps again. What was connected stays connected, also for someone coming from Agent Inbox: Howlbox takes over which apps were shown there when it reads `settings.json` at its first start.
- Only a major change in what is read from an app, or in how it is read, asks again, and then only for the app it concerns, never for all of them.
- Permission to ask a vendor for usage is separate, and never assumed: it stays off until the user switches it on for that app. Where they had switched it on in an earlier Howlbox, an upgrade keeps it on, also when `panel.json` is copied from the `AgentInbox` folder, where Howlbox 1.0.0 kept it. `settings.json` holds no such permission, so nothing from Agent Inbox switches it on.
- The history carries a version mark, SQLite's `user_version`: 1 since 2.0.0, when seven apps became five, and 0 before that. `Store` in `src/howlbox/feeds.py` brings an older one up to date when it is opened. The settings carry no mark: an older shape is told by what is in them, such as how many sounds were saved. The sounds of those five apps stay under `tones`, and those of apps that came later are under `more_tones`, because 2.0.0 takes a list of six for one that still had ZCode and Kimi. A change to the shape of either has to bring its own way of reading the old shape, with a test that loads it. If old data cannot be carried over, that is a MAJOR version and the changelog says so.
- Renaming the program is part of this: a version that keeps its data under a new folder name still has to find what is in the old one.

Where this is not yet true, say so in the release notes. Today: on Windows the web panel has been started from source with made-up data, and no more; real records have not been tried there.

## A release is a tag

- The `Unreleased` section of [CHANGELOG.md](CHANGELOG.md) becomes the section of the new version, with its date.
- The tag is put on the commit that holds that change.
- The installers and their SHA-256 values are built by the workflows from that tag, never on someone's own computer. `v1.0.0`, `v2.0.0`, `v2.1.0` and `v2.2.0` are [the exceptions](#the-exceptions-v100-v200-v210-and-v220).
- The notes of the GitHub release are that changelog section, as it is written. Nothing is generated from commit messages.
- **A release has to appear where every copy looks for it.** For as long as it is used, a copy of Howlbox asks `https://github.com/MidnightDarling/agent-inbox/releases/latest` for the newest version (`PAGE` in `panel/panel_update.py`). It is told of a release once that is published there, under a tag `vX.Y.Z` and not marked as a pre-release. The READMEs lead to `MidnightDarling/howlbox`, the repository people are sent to, so every release goes there as well, with the same tag and the same files. The script of [`howlbox-guide`](plugins/howlbox-guide/README.md), with which agents install and update Howlbox, fetches it from there too, by the names in the table below: an installed copy of that script knows no others. With `v2.1.0` the file became a `.zip`. A guide older than 0.2.5 cannot fetch it, and the guide from 0.2.5 on cannot fetch `v2.0.0`, so `main` of `MidnightDarling/howlbox` and that release become public one right after the other. Both have to be open to everybody: for a private one GitHub answers everybody else that there is nothing, and no copy would ever hear of a release. Should releases ever be published somewhere else, one last release at this address has to take people along. A trial build carries the plain number of the release it leads up to, so it is not told of that release, only of the one after it.

| Platform | Files | State |
| --- | --- | --- |
| macOS | `Howlbox-<version>-<kind of Mac>.zip`, which holds `Howlbox.app`, and its `.sha256` | Built by the [macOS workflow](.github/workflows/macos.yml) on Apple silicon, when a version tag is pushed or when it is started by hand. It runs `build_macos.py`, which also checks them, and keeps both files for 14 days as the run's artifact `Howlbox-macos-arm64` |

The build fetches the typeface Switzer from its maker, because its licence keeps it out of the repository, and stops if the files are not the ones `scripts/macos/switzer.py` names. The maker can replace them at any time. Whoever releases therefore keeps a copy of the package, which the licence allows, and hands it over with `python3 -B scripts/macos/switzer.py Switzer_Complete.zip` before the build. A newer version is looked at in the panel first, and then its SHA-256 is written into that script.

The build is not signed. A checksum shows that a download is intact; it does not prove who published it. The READMEs say so and have to keep saying so until that changes.

### The exceptions: v1.0.0, v2.0.0, v2.1.0 and v2.2.0

GitHub does not run this repository's workflows at the moment, because of a fault in the account that GitHub has been asked to put right. Alice decided that the download is built on her own Mac instead: on 2026-12-20 for `v1.0.0`, on 2026-12-22 for `v2.0.0`, on 2026-12-25 for `v2.1.0`, and on 2027-01-01 for `v2.2.0`. This holds for these four versions and their trial builds only, and in every other way the build is the workflow's:

- It is made from the tagged commit, in a fresh checkout with nothing changed in it, with a new Python environment that holds exactly what `requirements-macos-app.txt` names.
- That environment is made with Python 3.14 from [python.org](https://www.python.org/downloads/macos/), as the READMEs ask. With Homebrew's the build stops: that one takes OpenSSL and other libraries from Homebrew's own folders, and `build_macos.py` lets none into the app that `THIRD_PARTY.md` does not name.
- The four suites pass there first. Then `build_macos.py` builds the app, its archive and the checksum file, and checks them.
- The release notes say where the download was built, and that the suites were not run on Windows.

## How a release goes

1. A release pull request against `main` sets `VERSION`, turns `Unreleased` into the version, and brings the documents up to date. Open it with the release template, which carries the list for a person below: add `?quick_pull=1&template=release.md` to the address of the compare page for the branch.
2. Both lists below are worked through on that pull request.
3. It is merged. With Alice's yes, the tag `vX.Y.Z` goes on that merge commit on `main`. Put a trial tag first if the builds have not been tried on real machines.
4. The workflows build the installers and their checksum files from the tag. For `v1.0.0`, `v2.0.0`, `v2.1.0` and `v2.2.0`, see [the exceptions](#the-exceptions-v100-v200-v210-and-v220).
5. A person tries the built files, as the second list says.
6. Alice publishes the GitHub release for the tag twice, in `MidnightDarling/howlbox`, where the READMEs lead, and in `MidnightDarling/agent-inbox`, [where every copy looks for it](#a-release-is-a-tag), each with the installers, their checksum files and this version's changelog section as the notes.

After publishing: open the download links in the four READMEs and confirm they fetch the new files. The page at <https://howlbox.vercel.app> names the version and leads to its file as well; it does not change by itself, and its own README says where to change it. Then open a copy of the version before it and press the key at the foot of setup that looks for a new version: it has to name the new one. (1.0.0 has no such key yet.) Last, let the guide's script install the release into an empty folder, as an agent would. It has to end with `installed:` and the new version:

```bash
HOWLBOX_APPLICATIONS="$(mktemp -d)" sh plugins/howlbox-guide/skills/howlbox-guide/scripts/howlbox.sh install
```

## What is checked

What a machine can check is left to a machine; the written list holds what needs eyes.

### Checked by the release check

**This check exists only in part.** The [macOS workflow](.github/workflows/macos.yml) starts from a version tag, stops if the tag names another version than `VERSION`, runs the four suites on macOS, and builds the app, its archive and the SHA-256 file with `build_macos.py`, which checks the finished app and archive (`tests/test_macos_app.py`). Nothing yet checks the changelog, the READMEs or the licences, and on Windows nothing starts from a tag. A person checks those points and says in the release pull request how.

- `VERSION`, the changelog heading and the tag name the same version.
- [CHANGELOG.md](CHANGELOG.md) has a section for this version with its date, an empty `Unreleased` stays on top, and the links at the bottom of the file point at the new tag.
- The four suites in [CONTRIBUTING.md](CONTRIBUTING.md#tests) pass on macOS and on Windows, at the commit that is tagged.
- The version and the download links in the four READMEs point at this release.
- `THIRD_PARTY.md` covers everything that is bundled.
- Each installer is built from the tag and has its SHA-256 file beside it.

### Checked by a person

This list is the release pull request template, [.github/PULL_REQUEST_TEMPLATE/release.md](.github/PULL_REQUEST_TEMPLATE/release.md), so it is ticked where the release is decided.

- **Scope.** Every pull request meant for this version is merged, and nothing half-finished is on `main`.
- **It opens.** On a Mac and on a Windows computer without Python, the downloaded file starts, shows replies and usage, plays a sound and quits.
- **The download is intact.** Its checksum is the one in its checksum file. On macOS:

  ```bash
  shasum -a 256 -c Howlbox-<version>-<kind of Mac>.zip.sha256
  ```
- **An upgrade keeps what was there.** Started over the data of the previous version, and over the data of Ming's Agent Inbox, it shows the same history, the same read and unread replies and the same settings.
- **Connected apps stay connected.** After the upgrade no app has to be connected again, and no vendor is asked for usage that was not switched on before.
- **A first start is clean.** With no data folder, the web panel starts and reads none of the apps' records until an app is ticked.
- **The other system still works.** Whatever was changed for one system has been tried on the other.
- **The documents show this version.** The screenshots are of this version, and [PRIVACY.md](PRIVACY.md) is still true of it.
- **The changelog reads well** for someone who uses the program, and every entry that touches settings or stored data says whether older data still loads.
- **Alice has said yes** to the tag.

## What never happens

- A release published, or a tag pushed, without Alice's yes for that release.
- A tag pushed to Ming's repository, or a version number of his line reused here.
- Files built on a personal computer attached to a release, `v1.0.0`, `v2.0.0`, `v2.1.0` and `v2.2.0` excepted.
- A release from a commit that is not on `main`.
- A published release edited to swap its files. A mistake is fixed by a new PATCH version.
