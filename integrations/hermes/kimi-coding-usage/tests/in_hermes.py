"""The plugin inside a real Hermes, in a throwaway home, with a made-up key and made-up answers. Nothing goes online.

The usual test run passes this file over, for it takes a Hermes on the computer. Start it by hand, with the Python that
Hermes itself runs on and with -B, so that nothing is written beside Hermes's code:

    ~/.hermes/installs/<...>/environments/<...>/venv/bin/python -B tests/in_hermes.py

HERMES_SOURCE names the code of another Hermes than the one in ~/.hermes/hermes-agent.
"""
import contextlib
import dataclasses
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import site
import sys
import tempfile
import time
import unittest
from unittest import mock

PLUGIN = Path(__file__).resolve().parents[1]
# Where `hermes plugins install` puts it, by the name in its manifest.
INSTALLED = Path("plugins", "kimi-coding-usage")
HOME = Path(tempfile.mkdtemp(prefix="kimi-usage-"))
KEY, STALE = "sk-kimi-made-up", "sk-kimi-long-gone"
(HOME / ".env").write_text(f"KIMI_API_KEY={KEY}\n", "utf8")
# Beside the key in its settings Hermes was once given another one, which Kimi knows no longer. Hermes takes that one first,
# and is told to take turns.
STORE = HOME / "auth.json"
STORE.write_text(json.dumps({"version": 1, "providers": {}, "credential_pool": {"kimi-coding": [
    {"id": "old", "label": "old", "auth_type": "api_key", "priority": 0, "source": "manual", "access_token": STALE}]}}), "utf8")
SETTINGS = "credential_pool_strategies:\n  kimi-coding: round_robin\n"
(HOME / "config.yaml").write_text(SETTINGS, "utf8")
os.environ["HERMES_HOME"] = str(HOME)
for name in ("KIMI_API_KEY", "KIMI_CODING_API_KEY", "KIMI_BASE_URL"):
    os.environ.pop(name, None)

# Started the usual way, Hermes would first install a whole environment for a home it does not know. So this goes past
# its start and borrows the packages of the Hermes that is there: the newest environment, or HERMES_PACKAGES.
REAL = Path.home() / ".hermes"
PACKAGES = os.environ.get("HERMES_PACKAGES") or max(REAL.glob("installs/*/environments/*/venv/lib/python3.*/site-packages"), key=lambda path: path.stat().st_mtime)
site.addsitedir(str(PACKAGES))
sys.path.insert(0, os.environ.get("HERMES_SOURCE") or str(REAL / "hermes-agent"))
import httpx  # noqa: E402
from hermes_cli.env_loader import load_hermes_dotenv  # noqa: E402

load_hermes_dotenv(hermes_home=HOME)

import providers  # noqa: E402
from agent import account_usage  # noqa: E402
from hermes_cli import auth  # noqa: E402
from hermes_cli.runtime_provider import resolve_runtime_provider  # noqa: E402

ANSWER = {"limits": [{"window": {"duration": 300, "timeUnit": "TIME_UNIT_MINUTE"}, "detail": {"limit": "100", "used": "7", "remaining": "93", "resetTime": "2027-01-15T08:00:00Z"}}],
          "usage": {"limit": "100", "used": "10", "remaining": "90", "resetTime": "2027-01-16T08:00:00Z"},
          "usages": {"limit_month_total": {"used_ratio": 0.4, "reset_time": "2027-01-28T00:00:00Z"}}}


def known():
    """All that Hermes goes by when it talks with Kimi."""
    profile = providers.get_provider_profile("kimi-coding")
    # Two keys take turns here, so two chats are begun.
    turns = sorted(({name: value if isinstance(value, str) else type(value).__name__ for name, value in resolve_runtime_provider(requested="kimi-coding").items()} for _ in range(2)), key=str)
    fields = {name: value for name, value in vars(profile).items() if name != "default_headers"}
    return (repr(sorted(fields.items(), key=lambda item: item[0])), dict(profile.default_headers), repr(auth.PROVIDER_REGISTRY["kimi-coding"]),
            turns, profile.build_api_kwargs_extras(reasoning_config={"effort": "high"}, model="k3"),
            providers.get_provider_profile("kimi") is profile, sorted(found.name for found in providers.list_providers()))


BEFORE = known()
WITHOUT = account_usage.fetch_account_usage("kimi-coding")
shutil.copytree(PLUGIN, HOME / INSTALLED, ignore=shutil.ignore_patterns("__pycache__", "._*"))
providers.refresh_bound_home()


@contextlib.contextmanager
def kimi(status=200, answer=ANSWER):
    """Kimi, played by this test, which knows one key. Gives the questions that arrived."""
    asked = []

    def play(request):
        asked.append(request)
        known = request.headers["authorization"] == f"Bearer {KEY}"
        return httpx.Response(status, json=answer) if known else httpx.Response(401, json={"error": {"message": "invalid"}})
    real = httpx.Client
    with mock.patch.object(httpx, "Client", lambda **options: real(transport=httpx.MockTransport(play), **options)):
        yield asked


class InHermes(unittest.TestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(HOME, ignore_errors=True)

    def test_without_the_plugin_hermes_cannot_tell(self):
        self.assertIsNone(WITHOUT)

    def test_hermes_finds_nothing_against_installing_it(self):
        from tools.plugin_guard import scan_plugin, should_allow_plugin_install
        found = scan_plugin(HOME / INSTALLED, source="MidnightDarling/howlbox/integrations/hermes/kimi-coding-usage")
        self.assertIs(should_allow_plugin_install(found)[0], True, found)

    def test_it_is_installed_under_the_name_howlbox_looks_for(self):
        from hermes_cli.plugins_cmd import _read_manifest, _resolve_git_url
        self.assertEqual(_read_manifest(PLUGIN)["name"], INSTALLED.name)
        self.assertEqual(_resolve_git_url("MidnightDarling/howlbox/integrations/hermes/kimi-coding-usage"),
                         ("https://github.com/MidnightDarling/howlbox.git", "integrations/hermes/kimi-coding-usage"))

    def test_the_plugin_is_loaded_and_changes_nothing_else_about_kimi(self):
        self.assertEqual(providers.plugin_load_error(INSTALLED.name), "")
        self.assertEqual(type(providers.get_provider_profile("kimi-coding")).__name__, "KimiWithUsage")
        for name, before, after in zip(("fields", "headers", "registry", "runtime", "request", "alias", "providers"), BEFORE, known()):
            with self.subTest(name):
                self.assertEqual(before, after)

    def test_the_limits_are_asked_of_kimi_alone_with_the_key_hermes_holds(self):
        with kimi() as asked:
            snapshot = account_usage.fetch_account_usage("kimi-coding")
        self.assertEqual([(window.label, round(window.used_percent)) for window in snapshot.windows], [("Current 5h", 7), ("Current week", 10), ("Current month", 40)])
        self.assertEqual([request.headers["authorization"] for request in asked], [f"Bearer {STALE}", f"Bearer {KEY}"], "a key that Kimi knows no longer is passed over")
        self.assertEqual({(request.method, str(request.url)) for request in asked}, {("GET", "https://api.kimi.com/coding/v1/usages")})
        request = asked[-1]
        self.assertIn("hermes", request.headers["user-agent"].lower())
        self.assertEqual(request.content, b"")
        self.assertNotIn(KEY, repr(snapshot))

    def test_asking_changes_neither_the_keys_nor_whose_turn_it_is(self):
        with kimi():
            account_usage.fetch_account_usage("kimi-coding")
            before = STORE.read_bytes()
            for _ in range(3):
                self.assertIsNotNone(account_usage.fetch_account_usage("kimi-coding"))
        self.assertEqual(STORE.read_bytes(), before)

    def test_a_key_that_is_named_is_asked_for_alone(self):
        for key, found in ((KEY, True), (STALE, False)):
            with self.subTest(key=key), kimi() as asked:
                self.assertEqual(account_usage.fetch_account_usage("kimi-coding", api_key=key) is not None, found)
                self.assertEqual([request.headers["authorization"] for request in asked], [f"Bearer {key}"])

    def test_a_plan_that_is_used_up_is_still_told(self):
        from agent.credential_pool import STATUS_EXHAUSTED, load_pool
        used_up = [dataclasses.replace(entry, last_status=STATUS_EXHAUSTED, last_status_at=time.time(), last_error_code=403) for entry in load_pool("kimi-coding").entries()]
        with mock.patch("agent.credential_pool.CredentialPool.entries", return_value=used_up), mock.patch("agent.credential_pool.CredentialPool.peek", return_value=None), kimi():
            self.assertIsNotNone(account_usage.fetch_account_usage("kimi-coding"))

    def test_the_command_prints_one_document(self):
        from hermes_cli.subcommands.usage import cmd_usage
        out = io.StringIO()
        with kimi(), contextlib.redirect_stdout(out):
            code = cmd_usage(mock.Mock(provider="kimi-coding", json=True))
        document = json.loads(out.getvalue())
        self.assertEqual((code, document["provider"], [window["label"] for window in document["windows"]]), (0, "kimi-coding", ["Current 5h", "Current week", "Current month"]))
        self.assertNotIn(KEY, out.getvalue())

    def test_kimi_is_left_alone_once_it_is_switched_off_in_hermes(self):
        settings = HOME / "config.yaml"
        for off, questions in (("false", 0), ("'no'", 0), ("true", 1)):
            settings.write_text(f"{SETTINGS}providers:\n  kimi-coding:\n    enabled: {off}\n", "utf8")
            try:
                with self.subTest(enabled=off), kimi() as asked:
                    self.assertEqual(account_usage.fetch_account_usage("kimi-coding", api_key=KEY) is not None, bool(questions))
                    self.assertEqual(account_usage.fetch_account_usage("kimi-coding") is not None, bool(questions))
                    self.assertEqual(len(asked) > 0, bool(questions))
            finally:
                settings.write_text(SETTINGS, "utf8")

    def test_a_key_that_hermes_keeps_for_another_address_is_not_sent_to_kimi(self):
        from agent.credential_pool import load_pool
        held = load_pool("kimi-coding").entries()
        for address, sent in (("https://gateway.example/v1", False), ("https://api.kimi.com.example/coding", False), ("gateway.example/api.kimi.com", False),
                              ("https://api.moonshot.ai/v1", True), ("https://api.kimi.com/coding/v1", True), ("", True), (None, True)):
            rows = [dataclasses.replace(entry, base_url=address) for entry in held]
            with self.subTest(address=address, key="held"), mock.patch("agent.credential_pool.CredentialPool.entries", return_value=rows), \
                    mock.patch("agent.credential_pool.CredentialPool.peek", return_value=rows[0]), kimi() as asked:
                self.assertEqual(account_usage.fetch_account_usage("kimi-coding") is not None, sent)
                self.assertEqual(len(asked), 2 * sent)
            with self.subTest(address=address, key="given"), kimi() as asked:
                self.assertEqual(account_usage.fetch_account_usage("kimi-coding", api_key=KEY, base_url=address) is not None, sent)
                self.assertEqual(len(asked), sent)

    def test_where_hermes_runs_plugins_apart_it_keeps_its_own_provider(self):
        from hermes_cli.plugin_isolation import HOST_PROCESS_ENV
        for mark, times in (("1", 0), ("", 1)):
            with self.subTest(mark=mark), mock.patch.dict(os.environ, {HOST_PROCESS_ENV: mark}), mock.patch.object(providers, "register_provider") as registered:
                spec = importlib.util.spec_from_file_location("loaded_once_more", PLUGIN / "__init__.py", submodule_search_locations=[str(PLUGIN)])
                with mock.patch.dict(sys.modules, {"loaded_once_more": importlib.util.module_from_spec(spec)}):
                    spec.loader.exec_module(sys.modules["loaded_once_more"])
                self.assertEqual(registered.call_count, times)

    def test_a_key_without_a_plan_is_not_sent_anywhere(self):
        with kimi() as asked:
            self.assertIsNone(account_usage.fetch_account_usage("kimi-coding", api_key="sk-paid-by-use", base_url="https://api.moonshot.ai/v1"))
        self.assertEqual(asked, [])

    def test_a_refusal_and_an_empty_answer_are_no_figures(self):
        for status, answer in ((401, {"error": {}}), (403, ANSWER), (500, {}), (200, {}), (200, [])):
            with self.subTest(status=status, answer=answer), kimi(status, answer):
                self.assertIsNone(account_usage.fetch_account_usage("kimi-coding"))

    def test_nothing_is_asked_once_nobody_waits_for_the_answer_any_more(self):
        for until, questions in ((time.time() - 1, 0), (time.time() + 60, 2), ("", 2), ("soon", 2)):
            with self.subTest(until=until), mock.patch.dict(os.environ, {"HOWLBOX_WAITS_UNTIL": str(until)}), kimi() as asked:
                self.assertEqual(account_usage.fetch_account_usage("kimi-coding") is not None, bool(questions))
                self.assertEqual(len(asked), questions)
                # A gateway that was started by that command was not told to hurry.
                with mock.patch.object(sys, "argv", ["hermes", "gateway", "run"]):
                    self.assertIsNotNone(account_usage.fetch_account_usage("kimi-coding"))

    def test_a_redirect_does_not_carry_the_key_away(self):
        def play(request):
            hosts.append(request.url.host)
            return httpx.Response(302, headers={"location": "https://elsewhere.example/"})
        hosts, real = [], httpx.Client
        with mock.patch.object(httpx, "Client", lambda **options: real(transport=httpx.MockTransport(play), **options)):
            self.assertIsNone(account_usage.fetch_account_usage("kimi-coding"))
        self.assertEqual(hosts, ["api.kimi.com"])


if __name__ == "__main__":
    sys.exit(not unittest.main(exit=False).result.wasSuccessful())
