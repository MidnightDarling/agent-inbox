"""Test synthesized sounds and saved sound options."""
from array import array
from io import BytesIO
from types import SimpleNamespace
import unittest
import wave

import alerts


class AlertTests(unittest.TestCase):
    def test_seven_short_distinct_pcm_sounds(self):
        self.assertEqual(alerts.DEFAULT_TONES, ("wood", "water", "strings", "flute", "pulse"))
        self.assertEqual(len(alerts.AVAILABLE_TONES), 7)
        self.assertTrue(set(alerts.DEFAULT_TONES) <= set(alerts.AVAILABLE_TONES))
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
        self.assertEqual(len(sounds), 7)
        self.assertEqual(alerts.wave_bytes("off", 75), b"")
        self.assertEqual(alerts.wave_bytes("water", 0), b"")

    def test_migrate_settings_and_validate_values(self):
        self.assertEqual(alerts.read_options({"compact": True}), (True, list(alerts.DEFAULT_TONES), 55))
        prefs = {"sound": False, "volume": 500, "tones": ["off", None, "wood"]}
        self.assertEqual(alerts.read_options(prefs), (False, ["off", "water", "wood", "flute", "pulse"], 100))

    def test_saved_assignments_win_over_new_defaults_and_legacy_seven_app_profiles_migrate(self):
        for saved in (["wood"] * 5, ["wood", "water", "strings", "drum", "glass"]):
            self.assertEqual(alerts.read_options({"tones": saved})[1], saved)
        # Earlier 7-app profiles stored ZCode and Kimi at places 3 and 4, and 6-app profiles predated Grok.
        self.assertEqual(
            alerts.read_options({"tones": ["off", "water", "glass", "drum", "glass", "wood", "strings"]})[1],
            ["off", "water", "glass", "wood", "strings"],
        )
        self.assertEqual(
            alerts.read_options({"tones": ["off", "water", "glass", "drum", "glass", "wood"]})[1],
            ["off", "water", "glass", "wood", "pulse"],
        )

    def test_only_new_unread_replies_sound(self):
        old = SimpleNamespace(key="old", at=1, unread=True)
        new = SimpleNamespace(key="new", at=4, unread=True)
        read = SimpleNamespace(key="read", at=6, unread=False)
        self.assertFalse(alerts.fresh_reply([], [old, read], 2))
        self.assertTrue(alerts.fresh_reply([old], [new, old], 2))
        self.assertFalse(alerts.fresh_reply([new, old], [new, old], 2))


if __name__ == "__main__":
    unittest.main()
