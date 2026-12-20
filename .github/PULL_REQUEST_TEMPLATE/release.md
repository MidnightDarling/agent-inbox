<!--
For the pull request that turns "Unreleased" into a version. RELEASE.md explains every line.
Title: "chore: release vX.Y.Z".
-->

## Version

vX.Y.Z

<!-- Why this number: what in this version makes it a MAJOR, MINOR or PATCH step. -->

## Checked by the release check

<!-- Until the release check exists, say here how each point in RELEASE.md under "Checked by the release check" was checked, and where each test suite ran. -->

- [ ] `VERSION`, the changelog heading and the tag name the same version
- [ ] `CHANGELOG.md` has this version's section with its date, and an empty `Unreleased` on top
- [ ] The four suites pass on macOS: <!-- where, and what you saw -->
- [ ] The four suites pass on Windows: <!-- where, and what you saw -->
- [ ] The version and the download links in the three READMEs point at this release
- [ ] `THIRD_PARTY.md` and `licenses/` cover everything that is bundled
- [ ] Each installer is built from the tag and has its SHA-256 file beside it

## Checked by a person

- [ ] **Scope.** Every pull request meant for this version is merged; nothing half-finished is on `main`
- [ ] **It opens on a Mac** without Python: starts, shows replies and usage, plays a sound, quits
- [ ] **It opens on Windows** without Python: starts, shows replies and usage, plays a sound, quits
- [ ] **The downloads are intact**: each file's checksum is the one in its checksum file
- [ ] **An upgrade keeps what was there**: over the previous version's data it shows the same history, read state and settings
- [ ] **So does a move from Agent Inbox**: over the data of Ming's Agent Inbox it shows the same history, read state and settings
- [ ] **Connected apps stay connected**: after the upgrade no app has to be connected again, and no vendor is asked for usage that was not switched on before
- [ ] **A first start is clean**: with no data folder the web panel starts and reads none of the apps' records until an app is ticked
- [ ] **The other system still works**: whatever was changed for one system has been tried on the other
- [ ] **The screenshots** are of this version
- [ ] **`PRIVACY.md`** is still true of this version
- [ ] **The changelog reads well** for someone who uses the program, and every entry that touches settings or stored data says whether older data still loads

## Not checked

<!-- What could not be run or seen, and why. -->

## Publishing

- [ ] Alice has said yes to the tag
- [ ] Alice publishes the release, with this version's changelog section as its notes

<!-- If an agent prepared this, end with its real model name. -->
