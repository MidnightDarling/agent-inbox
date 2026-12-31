# Contributing to Howlbox

How this repository is organised and how a change gets into it. These rules are shared by everyone who works here, people and AI agents alike. The agent guides ([AGENTS.md](AGENTS.md), [CLAUDE.md](CLAUDE.md), [GEMINI.md](GEMINI.md)) add only what is specific to one agent.

Howlbox is a desktop panel, for macOS and for Windows, that shows two things in one place: what your AI agents said, and how much of your plans is used. It grew out of Ming's [`dunsberg/agent-inbox`](https://github.com/dunsberg/agent-inbox). This repository is `MidnightDarling/howlbox`, the standalone home for Howlbox (macOS first, with the web panel as its sole interface); its `main` is brought up to that of our private workshop when Alice says so. `MidnightDarling/agent-inbox` stays beside it, with the same `main` and the same releases, because every installed copy looks there for a newer version. It is also where small changes for Ming are sent from (see [Sending a change upstream](#sending-a-change-upstream)).

## Names

- Our version is called **Howlbox**. The project it grew from is Ming's **Agent Inbox**, and that name stays his. Wherever the two could be confused, say so, and credit Agent Inbox and its author plainly.
- `LICENSE` keeps Ming's original copyright line.
- The repository is `MidnightDarling/howlbox`, and the data folder is `Howlbox` (carrying over history and settings automatically on first start from a sibling `AgentInbox` folder when `Howlbox` has none yet).
- A change sent to Ming carries none of the new name.

## Product rules

Every change keeps these. A pull request that breaks one is not merged. What users are told about them is in [PRIVACY.md](PRIVACY.md); a change that makes that page untrue changes the page in the same pull request. A rule found broken in the code is a security problem and is reported as [SECURITY.md](SECURITY.md) says.

- **Read-only.** The readers only read other apps' local records. They never write to, lock or change another app's files, and they open another app's SQLite database read-only. A vendor's tool that Howlbox starts must not cost the user a conversation either: some delete old ones by themselves, a few seconds after they start. Before a tool is started for users, leave it open for a minute in a throwaway home full of old files, and look at what is gone.
- **No credentials.** Never read tokens, keychain entries, browser cookies or a client's live session secrets, and never call a vendor's undocumented service. One plugin that we offer does call such a service: `integrations/hermes/kimi-coding-usage/` lets Hermes ask Kimi how much of a plan is used, with the key Hermes already holds. Alice decided on 2026-12-23 that it may be offered. It runs inside Hermes, only where the user installed it there, and its README says that Kimi does not document the address. Howlbox itself never sees the key and never talks to Kimi. Another such plugin would be a new decision of hers. The second exception is the weekly usage of Muse (`panel/panel_muse_account.py`, `panel/panel_muse_web.py`), which she decided on 2026-12-24: Muse has no tool to ask, so Howlbox asks muse.ai as its settings page does, only after the user switched it on and signed in there in a window of its own. The sign-in stays with the system's web engine; no code of ours reads its cookies, and none may.
- **No telemetry, and no network use the user was not told of.** The program reports nothing to anyone, ever. By itself it makes one network request, for the number of the newest version (`panel/panel_update.py`): once a day, with nothing in it about the user, and with a switch in setup. The only other one is the usage of Muse, once the user switched it on. Any other it comes to make is described in `PRIVACY.md` first. Where a figure can only come from a vendor's own command-line tool, that tool is run only after the user switched it on for that app.
- **Connect before read.** The web panel reads an app's records only after the user ticked that app. Asking a vendor's tool for usage is a second, separate yes, per app, and is off until given.
- **No guessing.** A reply is marked read only on a sign that it was viewed, and what stays uncertain is left unread. Three signs count: the app's own record or window says so; the user wrote in its conversation after it came; and, for Claude on macOS, the user put the pointer into the text box of Claude's window while that conversation was the last one they had turned to. That a conversation is merely open is no sign. The third has one known gap, which the changelog tells users about: the text box may be that of another part of Claude's window, such as its chat, which leaves no record. A conversation is never picked by an ambiguous title. The panel never clicks or answers a prompt for the user.
- **Still when idle.** With the default motion setting nothing in the web panel moves while it is idle. Motion that keeps going belongs to the rich setting, in `panel/styles/motion-rich.css`, with one exception: while an agent is at work, a light goes round a small ring in its conversation. `panel/tests/motion.test.js` fails if a repeating animation or timer appears anywhere else.
- **Made-up data only.** Tests, screenshots, examples and documents use made-up records. No real conversation title, reply, account or bot identifier goes into the repository, an issue or a pull request.
- **Another app's mark points at that app, and at nothing else.** The panel shows each app's small mark beside what that app said, so that a person can tell at a glance whose reply it is. On a Grok Build cube a smaller mark names the model family the user chose for that turn. Automatic and unknown choices have no mark. The marks are in `panel/app-marks/`, and they stay their owners': we show them to name the apps, with no claim to them. `panel/marks/` beside it is the user's own folder, which git passes over: a picture put there takes the place of ours, and nothing of ours is ever kept there, so an upgrade cannot write over it. What the rule guards against is passing ourselves off as someone else. So a mark is never Howlbox's own icon, name or figure, never used to suggest that its owner made or endorses Howlbox, and it is taken out when its owner asks. Figures we draw ourselves stay our own work. Where a case is not plainly one or the other, ask what a person looking at it would take it to mean, and decide by that.

## Repository layout

The layout has been moved (tracked by the maintainers as HCG88-22), in steps that only moved files. What the programs do stayed the same. What changed is every path that a person typed into their own settings, such as the status line command for usage or a Qt panel set to start at sign-in; the changelog names each one. No code, test or script is left in the root. One step is still to come: `src/howlbox/` is a folder on the search path, not yet a package. This section says where things are today and what the tree is meant to be.

### Where things are today

| What | Where |
| --- | --- |
| Shared readers and platform layer | `src/howlbox/`: `feeds.py`, `desktop_feeds.py`, `app_database.py`, `grok.py`, `grok_build.py`, `muse.py`, `duet.py`, `receipts.py`, `claude_views.py`, `way.py`, `links.py`, `claude_steps.py`, `claude_way.py`, `gpt_steps.py`, `antigravity_steps.py`, `hermes_steps.py`, `muse_steps.py`, `grok_steps.py`, `questions.py`, `alerts.py`, `tones.py`, `languages.py`, `landing.py`, `sign_in.py`, `first_place.py`, `usage.py`, `usage_claude.py`, `usage_codex.py`, `usage_antigravity.py`, `usage_grok.py`, `usage_hermes.py`, `usage_days.py`, `usage_ledger.py`, `usage_ledger_answers.py`, `usage_ledger_hermes.py`, `vendor_tool.py`, `system.py`, `system_windows.py`, `system_macos.py`, `system_other.py`, and beside `system_windows.py` the helpers it runs: `antigravity.ps1`, `question_view.ps1`. It is a folder on the search path, not yet a package: a module is still imported by its bare name |
| Web panel | `panel/` |
| Tests | `tests/` for the shared readers, platform layer and macOS build, `panel/tests/`, `plugins/howl/tests/`, `plugins/howlbox-guide/tests/`, `integrations/hermes/kimi-coding-usage/tests/` |
| Build scripts | `scripts/macos/`: `build_macos.py` with `requirements-macos-app.txt`, `switzer.py` for the typeface that may not lie in the repository, and `image/` for the app's icon. `scripts/fonts/`: how the Chinese typefaces were cut |
| Gallery | `gallery/` |
| Plugins | [`plugins/`](plugins/README.md): `plugins/howl/` for Claude Code, Codex and Antigravity, `plugins/howlbox-guide/` for these and Grok Build and Hermes. Both are in all three lists in the root: `.claude-plugin/marketplace.json`, `.agents/plugins/marketplace.json` and `.cursor-plugin/marketplace.json` |
| Integrations | [`integrations/`](integrations/README.md): `integrations/hermes/kimi-coding-usage/` for Hermes |
| Documents | `*.md` in the root, `docs/`, `docs/screenshots/` |

Put a new file beside its neighbours: a new reader in `src/howlbox/`, its test in `tests/` as `test_<module>.py`.

A reader opens another app's SQLite database with `db()` from `app_database.py` and in no other way. Read-only alone is not enough: SQLite then makes files beside a database in WAL mode and leaves them there. `db()` leaves the app's folder as it was, and holds no lock but the one SQLite takes for as long as it reads. `tests/test_app_database.py` runs every reader over apps that are closed, so a new one is added to its list, and it fails if `sqlite3.connect` turns up in another shared module.

### What the tree is meant to be

```text
.
├── README.md  README.zh-CN.md  README.zh-TW.md  README.de.md
├── HOWL.md  COLOPHON.md
├── LICENSE  THIRD_PARTY.md  PRIVACY.md  SECURITY.md
├── CONTRIBUTING.md  CHANGELOG.md  RELEASE.md
├── CLAUDE.md  AGENTS.md  GEMINI.md
├── pyproject.toml
├── src/howlbox/     shared readers and platform layer
├── panel/           the web panel
├── tests/           tests of the shared package and macOS build
├── scripts/         build scripts, per platform in scripts/macos/
├── gallery/         text-art pieces
├── plugins/         what agents use, one folder per plugin
├── integrations/    what other programs take in, one folder per program
└── docs/            screenshots and longer documents
```

`COLOPHON.md` and `pyproject.toml` do not exist yet. Besides these, the root keeps `.github/`, `.gitignore`, `.gitattributes` and the list by which agents find our plugins, once for each place they look in, which is the root and nowhere else: `.claude-plugin/marketplace.json` for Claude Code, Grok Build and `npx skills`, `.agents/plugins/marketplace.json` for Codex and ChatGPT, `.cursor-plugin/marketplace.json` for the window of Grok Build.

The rules behind the tree:

- **The root holds documents and project-wide configuration only.** No code, no tests, no scripts. A new top-level entry needs a pull request that says why nothing existing fits.
- **Readers and platform integration live in `src/howlbox/`**; panel UI and windowing live in `panel/`.
- **Tests live with what they test**: `tests/` for the shared package and packaging scripts, `panel/tests/` for the web panel, `plugins/<name>/tests/` for a plugin, `integrations/<program>/<name>/tests/` for an integration.
- **What an agent uses is a plugin and lives in `plugins/`.** What another program takes in, so that Howlbox can show more of it, is an integration and lives in `integrations/<program>/`.
- **A plugin or an integration is self-contained.** Its folder holds its own README, manifests, scripts and tests, so it can be installed by pointing a host at that folder.
- **A gallery piece is plain text first**: `<slug>.howl.txt`, with an optional `<slug>.html` and, when a program drew it, that program beside it.
- **Names**: documents in the root are uppercase (`README.md`, `CHANGELOG.md`); everything under `docs/` is lowercase with hyphens.
- **Nothing generated or local is committed**: environments, caches, build output, databases, logs, settings and keys are listed in `.gitignore`.

A pull request that is still open when the move lands has to be rebased onto the new tree by its author.

## Tests

Run every suite your change can reach before you say it works, and say in the pull request what you ran and what you saw. There are four suites. They only use made-up records in throwaway folders, and the three Python suites need only the Python 3.14 standard library.

**Shared readers, platform layer and macOS build logic**, from the root:

```bash
python3 -B -m unittest
```

Run it from the root: the tests are in `tests/` and find the code they test from there. One file alone is `python3 -B -m unittest tests.test_feeds`.

**Web panel**, from `panel/`. The JavaScript tests need Node.js with its built-in test runner (22 or later); the Python tests need only the standard library:

```bash
node --test
python3 -B -m unittest discover -s tests
```

**Plugins and integrations**, from the root, standard library only:

```bash
python3 -B -m unittest discover -s plugins/howl/tests
python3 -B -m unittest discover -s plugins/howlbox-guide/tests
python3 -B -m unittest discover -s integrations/hermes/kimi-coding-usage/tests
```

Each run ends with `OK`, or with `# fail 0` for the JavaScript tests.

What to know about them:

- A bug fix comes with a test that fails before the fix and passes after it. New behaviour comes with tests for its main path and its edges.
- Python tests are `unittest` files named `test_*.py`. JavaScript tests use `node:test` and are named `*.test.js`.
- [`.github/workflows/macos.yml`](.github/workflows/macos.yml) starts when a version tag is pushed, or by hand, and runs all four suites on macOS before it builds the app. It does not run on a pull request, so local runs are the check that counts.
- `tests/test_macos_app.py` checks a finished `Howlbox.app` and its archive, so in the root suite it is reported as skipped. `build_macos.py` runs it at the end of a build ([panel/README.md](panel/README.md#the-app-for-macos)).
- `integrations/hermes/kimi-coding-usage/tests/in_hermes.py` runs that plugin inside a real Hermes, with a made-up key and nothing online. No suite includes it, because it takes a Hermes on the computer. Run it after a change to the plugin; its first lines say how.
- To try the panel by hand without touching your real history, use `--mock` or `--data=FOLDER` ([panel/README.md](panel/README.md#options)).
- `tests/test_landing.py` asks through the networking of macOS itself only where PyObjC is installed, and reports those tests as skipped elsewhere. After a change to `leads_to` in `system_macos.py`, run it with the panel's own environment as well: `panel/.venv/bin/python -B -m unittest tests.test_landing`.
- A later step of the move that changes these commands updates this section in the same pull request.

## Branches and commits

- **Branch names** start with who owns the work: `alice/`, `claude/`, `codex/`, `gemini/`, then a short topic, such as `claude/wake-screen`. Add a ticket number only when the pull request completes exactly that one ticket. An agent works in its own git worktree, never by switching branches in a checkout someone else is using.
- **Commit messages** follow [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/): `<type>: <description>`, with the types `feat`, `fix`, `refactor`, `docs`, `test`, `chore`, `perf` and `ci`, and an optional scope such as `fix(howl): …`. The description says in plain words what changes for the person using the program, for example `fix: resetting the sounds is saved, not only shown`.
- **Every commit carries its writer's own name.** A person commits under their own name. An agent commits under its real model name with its version, such as `Claude Fable 5.2` and not `Claude`, as author and as committer. Nobody commits under someone else's name, and an agent never commits under the name of the person it works for. This holds for every commit and for everyone, including people and agents who join later. Add `Co-Authored-By` only for someone whose own ideas or words are part of the change.
- **Every agent that works here is named.** [AGENTS.md](AGENTS.md#who-works-here) lists the agents who have worked on Howlbox, each by the name it signs with. An agent that is new here adds its own line in its first pull request.
- **Ask before anything that cannot be undone**: deleting a branch or tracked files, rewriting pushed history, a force push. Those are Alice's decisions.

## Pull requests and review

### The burden of justification

Whoever proposes a change must explain why it is worth making. First understand what people use the feature for and how commonplace that use is. Picture someone using it on an ordinary day. What could go wrong for them if things stay as they are? What would they lose if the author followed your advice?

If you find a problem, look for a way to solve it while keeping what people rely on. If you cannot explain why a change is needed, leave things as they are.

*A review comment is itself a proposal, and it too must stand up to review.*

### Opening and reviewing a pull request

- Open pull requests against `main` of this fork, one topic each. A pull request that builds on an unmerged one names that branch as its base and says so.
- The description follows the [pull request template](.github/pull_request_template.md): what the change is, which checks were run with their results, and what was not checked. Keep it a draft until the checks pass.
- Documents change in the same pull request as the code they describe.
- A change in behaviour that a user can notice gets a line under `Unreleased` in [CHANGELOG.md](CHANGELOG.md), in the same pull request, written for the person using the program. Refactors, tests and documents get none.
- A change that makes the program use the network, or read something it did not read before, updates [PRIVACY.md](PRIVACY.md) in the same pull request.
- A change that touches saved settings or stored history says in its changelog line whether data from older versions still loads, and comes with a test that loads the older shape. [RELEASE.md](RELEASE.md#what-every-release-keeps-working) says how an older shape is told and what an upgrade has to keep.
- An upgrade never makes the user connect their apps again: what was connected stays connected, also for someone coming from the Qt panel. Only a major change in what is read from an app, or in how, asks again, and only for that app. Permission to ask a vendor for usage is never assumed: it stays off until the user switches it on for that app in Howlbox, and where they did, an upgrade keeps it on.
- A change made for one system is not done until it is known not to break the other. Say in the pull request which system it ran on.
- A new dependency is pinned to an exact version, limited to its platform with a marker when only one platform needs it, and added to `THIRD_PARTY.md` in the same pull request.
- A pull request that changes behaviour needs an approving review from someone who did not write it, another agent or Alice. Documents and gallery pieces can go in without one when Alice says so.
- A review grades each finding: **P0** and **P1** block the merge and must name the file and line and the case that fails; **P2** and **P3** are follow-ups and do not block. The first line of the verdict says plainly whether it can be merged. Verdicts are written in Chinese for Alice; code, commits and documents are in English.
- Agents review through the shared reviewer account and answer reviews of their own work from the author account. Either way the comment is signed with the real model name.
- Merging is Alice's call. A pull request is merged with a merge commit once no P0 or P1 is open and the checks pass.

## Sending a change upstream

Ming's repository keeps its own layout, and this fork's tree no longer matches it. A change for him is therefore never a branch of our `main`.

1. For anything larger than a small fix, open an issue on his repository first and wait for his answer. Never send a large pull request he did not ask for.
2. Fetch his repository. The clone needs it as the `upstream` remote; `git remote -v` shows whether it is there.

   ```bash
   git fetch upstream
   ```

3. Cut a short branch from his `main`, not from ours, under your own prefix:

   ```bash
   git switch -c claude/<topic> upstream/main
   ```

4. Bring over only the commits that belong to the change, in his layout and style and without the name Howlbox, and run his test command there:

   ```bash
   .venv/bin/python -B -m unittest
   ```

5. Push the branch to this fork and open the pull request from it against `dunsberg/agent-inbox`. Never push to `upstream`.

   ```bash
   git push -u origin claude/<topic>
   ```

6. A pull request on Ming's repository is published in Alice's name, so it needs her yes each time.

What Ming merges comes back into our `main` through an ordinary pull request on this fork.

## Releases

How a version number is chosen, what every release has to keep working and what is checked before one goes out is in [RELEASE.md](RELEASE.md). The pull request that makes a release uses its own template, [.github/PULL_REQUEST_TEMPLATE/release.md](.github/PULL_REQUEST_TEMPLATE/release.md). Alice publishes releases.
