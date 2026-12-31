"""Test synthesized sounds and saved sound options."""
from array import array
from io import BytesIO
from math import cos, sin, tau
from threading import Event
from time import sleep
from types import SimpleNamespace
from unittest.mock import patch
import unittest
import wave

import alerts


class AlertTests(unittest.TestCase):
    def test_thirteen_short_distinct_pcm_sounds(self):
        self.assertEqual(alerts.DEFAULT_TONES, ("porch", "cup", "hammer", "pipes", "moth", "toes", "hammer", "moth"))
        self.assertEqual(len(alerts.AVAILABLE_TONES), 13)
        self.assertTrue(set(alerts.DEFAULT_TONES) <= set(alerts.AVAILABLE_TONES))
        sounds = set()
        for tone in alerts.AVAILABLE_TONES:
            data = alerts.wave_bytes(tone, 100)
            sounds.add(data)
            with wave.open(BytesIO(data)) as wav:
                self.assertEqual((wav.getsampwidth(), wav.getnchannels()), (2, 1))
                self.assertLess(wav.getnframes() / wav.getframerate(), 1.7)
                pcm = array("h", wav.readframes(wav.getnframes()))
                self.assertEqual((pcm[0], pcm[-1]), (0, 0))
                self.assertTrue(10000 < max(map(abs, pcm)) < 32767)
        self.assertEqual(len(sounds), 13)
        self.assertEqual(alerts.wave_bytes("off", 75), b"")
        self.assertEqual(alerts.wave_bytes("water", 0), b"")

    def test_migrate_settings_and_validate_values(self):
        self.assertEqual(alerts.read_options({"compact": True}), (True, list(alerts.DEFAULT_TONES), 55))
        prefs = {"sound": False, "volume": 500, "tones": ["off", None, "wood"]}
        self.assertEqual(alerts.read_options(prefs), (False, ["off", "cup", "wood", "pipes", "moth", "toes", "hammer", "moth"], 100))

    def test_saved_assignments_win_over_new_defaults_and_legacy_seven_app_profiles_migrate(self):
        for saved in (["wood"] * 5, ["wood", "water", "strings", "drum", "glass"]):
            self.assertEqual(alerts.read_options({"tones": saved})[1], [*saved, "toes", "hammer", "moth"])
        # Earlier 7-app profiles stored ZCode and Kimi at places 3 and 4, and 6-app profiles predated Grok.
        self.assertEqual(
            alerts.read_options({"tones": ["off", "water", "glass", "drum", "glass", "wood", "strings"]})[1],
            ["off", "water", "glass", "wood", "strings", "toes", "hammer", "moth"],
        )
        self.assertEqual(
            alerts.read_options({"tones": ["off", "water", "glass", "drum", "glass", "wood"]})[1],
            ["off", "water", "glass", "wood", "moth", "toes", "hammer", "moth"],
        )

    def test_the_sound_of_a_later_app_is_saved_beside_the_five_and_never_moves_theirs(self):
        five = ["off", "water", "glass", "drum", "wood"]
        self.assertEqual(alerts.read_options({"tones": five, "more_tones": ["flute"]})[1], [*five, "flute", "hammer", "moth"])
        for odd in (["siren"], [5], [], "drum", None):
            self.assertEqual(alerts.read_options({"tones": five, "more_tones": odd})[1], [*five, "toes", "hammer", "moth"])
        self.assertEqual(alerts.read_options({"tones": ["off"], "more_tones": ["drum"]})[1], ["off", "cup", "hammer", "pipes", "moth", "drum", "hammer", "moth"])

    def test_the_hammer_ends_in_four_ways_and_begins_in_one(self):
        def pcm(take):
            with wave.open(BytesIO(alerts.wave_bytes("hammer", 100, take))) as wav:
                return array("h", wav.readframes(wav.getnframes()))
        takes = [pcm(take) for take in range(4)]
        self.assertEqual(len({take.tobytes() for take in takes}), 4)
        self.assertEqual(pcm(4), takes[0])
        # Until the earliest second note, at .18 s, only the loudness to which each is brought may differ.
        opening = int(.17*alerts.RATE)
        for take in takes[1:]:
            self.assertLess(max(abs(a-b) for a, b in zip(takes[0][:opening], take[:opening])), 1000)
        # A sound with one way to end has the same one at every turn.
        self.assertEqual(alerts.wave_bytes("porch", 55, 3), alerts.wave_bytes("porch", 55))

    def test_the_porch_light_is_two_knocks_and_a_light_that_nobody_knocks(self):
        with wave.open(BytesIO(alerts.wave_bytes("porch", 100))) as wav:
            pcm = array("h", wav.readframes(wav.getnframes()))
        def loudest(start, end):
            return max(map(abs, pcm[int(start*alerts.RATE):int(end*alerts.RATE)]))
        first, second, gap, light = loudest(0, .1), loudest(.25, .35), loudest(.43, .45), loudest(.55, .8)
        self.assertGreater(min(first, second), 3*light)
        self.assertGreater(light, 3*gap)

    def test_the_sounds_that_apps_begin_with_all_go_to_one_note(self):
        def power(pcm, hz):
            turns = [tau*hz*at/alerts.RATE for at in range(0, len(pcm), 8)]
            return sum(v*cos(x) for v, x in zip(pcm[::8], turns))**2 + sum(v*sin(x) for v, x in zip(pcm[::8], turns))**2
        for tone in set(alerts.DEFAULT_TONES):
            with wave.open(BytesIO(alerts.wave_bytes(tone, 100))) as wav:
                landed = array("h", wav.readframes(wav.getnframes()))[int(.7*alerts.RATE):int(1.1*alerts.RATE)]
            # An A, and neither of the notes next to it.
            self.assertGreater(power(landed, 440), 10*max(power(landed, 415.3), power(landed, 466.16)), tone)

    def test_the_warm_water_swells_in_and_never_strikes(self):
        with wave.open(BytesIO(alerts.wave_bytes("cup", 100))) as wav:
            pcm = array("h", wav.readframes(wav.getnframes()))
        step = alerts.RATE//100
        heights = [max(map(abs, pcm[at:at+step])) for at in range(0, len(pcm)-step, step)]
        self.assertLess(max(b-a for a, b in zip(heights, heights[1:])), .5*max(heights))

    def test_the_player_goes_through_the_endings_in_turn_and_counts_each_sound_by_itself(self):
        rung, done = [], Event()

        def ring(data):
            rung.append(data)
            if len(rung) == 7:
                done.set()
        with patch.object(alerts, "play_wave", ring):
            player = alerts.Player(self.fail)
            for tone in ("hammer", "hammer", "water", "hammer", "hammer", "hammer", "water"):
                player.play(tone, 55, preview=True)
            self.assertTrue(done.wait(20))
        hammer = [alerts.wave_bytes("hammer", 55, take) for take in (0, 1, 2, 3, 0)]
        water = alerts.wave_bytes("water", 55)
        self.assertEqual(rung, [*hammer[:2], water, *hammer[2:], water])

    def test_a_sound_that_was_prepared_is_not_worked_out_when_it_rings(self):
        rung, done = [], Event()
        alerts._samples.cache_clear()
        with patch.object(alerts, "play_wave", lambda data: (rung.append(data), done.set())):
            player = alerts.Player(self.fail)
            player.prepare(["hammer", "water", "off"])
            for _ in range(6000):
                if alerts._samples.cache_info().currsize == 5:
                    break
                sleep(.01)
            self.assertEqual(alerts._samples.cache_info().currsize, 5)
            with patch.object(alerts, "voice", side_effect=AssertionError("worked out too late")):
                player.play("hammer", 55)
                self.assertTrue(done.wait(20))
        self.assertEqual(rung, [alerts.wave_bytes("hammer", 55)])

    def test_a_reply_does_not_wait_for_the_sounds_still_being_prepared(self):
        order, begun, go, done = [], Event(), Event(), Event()

        def work(tone, take=0):
            order.append((tone, take))
            begun.set()
            go.wait(20)
            if len(order) == 5:
                done.set()
            return array("d", [0, 1, 0])
        with patch.object(alerts, "_samples", work), patch.object(alerts, "play_wave", lambda data: None):
            player = alerts.Player(self.fail)
            player.prepare(["hammer"])
            self.assertTrue(begun.wait(20))
            player.play("water", 55)
            player.prepare(["hammer"])
            go.set()
            self.assertTrue(done.wait(20))
        self.assertEqual(order, [("hammer", 0), ("water", 0), ("hammer", 1), ("hammer", 2), ("hammer", 3)])

    def held(self, last):
        """A player whose first piece of work is held back until `go`, what it works out in turn, and `done` once that is `last`."""
        order, begun, go, done = [], Event(), Event(), Event()

        def work(tone, take=0):
            order.append((tone, take))
            begun.set()
            go.wait(20)
            if (tone, take) == last:
                done.set()
            return array("d", [0, 1, 0])
        self.enterContext(patch.object(alerts, "_samples", work))
        self.enterContext(patch.object(alerts, "play_wave", lambda data: None))
        return alerts.Player(self.fail), order, begun, go, done

    def test_sounds_chosen_while_others_are_being_prepared_are_worked_out_too(self):
        player, order, begun, go, done = self.held(("water", 0))
        player.prepare(["porch"])
        self.assertTrue(begun.wait(20))
        player.prepare(["cup"])
        player.prepare(["moth", "water"])
        go.set()
        self.assertTrue(done.wait(5))
        self.assertEqual(order, [("porch", 0), ("cup", 0), ("moth", 0), ("water", 0)])

    def test_what_is_being_prepared_takes_no_place_from_the_replies(self):
        player, order, begun, go, done = self.held(("moth", 0))
        player.prepare(["porch"])
        self.assertTrue(begun.wait(20))
        player.prepare(["cup"])
        for tone in ("water", "wood", "glass", "flute", "pulse", "strings", "drum", "moth", "toes"):
            player.play(tone, 55)
        go.set()
        self.assertTrue(done.wait(5))
        # Eight wait at most, as many as there are apps. The ninth is left out.
        self.assertEqual([tone for tone, _ in order][:9], ["porch", "water", "wood", "glass", "flute", "pulse", "strings", "drum", "moth"])
        self.assertNotIn(("toes", 0), order)

    def test_a_sound_that_cannot_be_prepared_does_not_silence_the_panel(self):
        done = Event()

        def work(tone, take=0):
            if tone == "porch":
                raise ValueError("made up")
            return array("d", [0, 1, 0])
        with patch.object(alerts, "_samples", work), patch.object(alerts, "play_wave", lambda data: done.set()), self.assertLogs(level="WARNING"):
            player = alerts.Player(self.fail)
            player.prepare(["porch"])
            sleep(.1)
            player.play("water", 55)
            self.assertTrue(done.wait(5))

    def test_only_new_unread_replies_sound(self):
        old = SimpleNamespace(key="old", at=1, unread=True)
        new = SimpleNamespace(key="new", at=4, unread=True)
        read = SimpleNamespace(key="read", at=6, unread=False)
        self.assertFalse(alerts.fresh_reply([], [old, read], 2))
        self.assertTrue(alerts.fresh_reply([old], [new, old], 2))
        self.assertFalse(alerts.fresh_reply([new, old], [new, old], 2))


if __name__ == "__main__":
    unittest.main()
