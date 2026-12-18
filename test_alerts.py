"""Test synthesized sounds and sign-in options without changing Windows."""
from array import array
from io import BytesIO
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import MagicMock, patch
import wave

import alerts


class AlertTests(unittest.TestCase):
    def test_six_short_distinct_pcm_sounds(self):
        self.assertEqual(alerts.DEFAULT_TONES, ("wood", "water", "strings", "drum", "glass", "flute"))
        self.assertCountEqual(alerts.DEFAULT_TONES, alerts.AVAILABLE_TONES)
        sounds = set()
        for tone in alerts.AVAILABLE_TONES:
            data = alerts.wave_bytes(tone, 100)
            sounds.add(data)
            with wave.open(BytesIO(data)) as wav:
                self.assertEqual((wav.getsampwidth(), wav.getnchannels()), (2, 1))
                self.assertLess(wav.getnframes() / wav.getframerate(), 1)
                pcm = array("h", wav.readframes(wav.getnframes()))
                self.assertEqual((pcm[0], pcm[-1]), (0, 0))
                self.assertTrue(10000 < max(map(abs, pcm)) < 32767)
        self.assertEqual(len(sounds), 6)
        self.assertEqual(alerts.wave_bytes("off", 75), b"")
        self.assertEqual(alerts.wave_bytes("water", 0), b"")

    def test_migrate_settings_and_validate_values(self):
        self.assertEqual(alerts.read_options({"compact": True}), (True, list(alerts.DEFAULT_TONES), 55))
        prefs = {"sound": False, "volume": 500, "tones": ["off", None, "wood"]}
        self.assertEqual(alerts.read_options(prefs), (False, ["off", "water", "wood", "drum", "glass", "flute"], 100))

    def test_saved_assignments_win_over_new_defaults(self):
        for saved in (["wood"]*5, ["wood", "water", "strings", "wood", "water"],
                      ["glass", "off", "drum", "strings", "water"]):
            self.assertEqual(alerts.read_options({"tones": saved})[1], saved+["flute"])

    def test_only_new_unread_replies_sound(self):
        old = SimpleNamespace(key="old", at=1, unread=True)
        new = SimpleNamespace(key="new", at=4, unread=True)
        read = SimpleNamespace(key="read", at=6, unread=False)
        self.assertFalse(alerts.fresh_reply([], [old, read], 2))
        self.assertTrue(alerts.fresh_reply([old], [new, old], 2))
        self.assertFalse(alerts.fresh_reply([new, old], [new, old], 2))

    def test_sign_in_uses_installed_exe_and_only_our_value(self):
        registry = MagicMock()
        exe = r"C:\Example Folder\AgentInbox.exe"
        with patch.dict(sys.modules, {"winreg": registry}), patch.object(sys, "frozen", True, create=True), \
                patch.object(sys, "executable", exe):
            alerts.set_startup(True)
            key = registry.CreateKeyEx.return_value.__enter__.return_value
            registry.CreateKeyEx.assert_called_once_with(registry.HKEY_CURRENT_USER, alerts.START_KEY,
                                                         0, registry.KEY_SET_VALUE)
            registry.SetValueEx.assert_called_once_with(key, "AgentInbox", 0, registry.REG_SZ, f'"{exe}"')
            alerts.set_startup(False)
            registry.DeleteValue.assert_called_once_with(key, "AgentInbox")


if __name__ == "__main__":
    unittest.main()
