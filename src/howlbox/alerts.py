"""Original notification sounds. Playback comes from the system backend."""
from array import array
from collections import deque
from functools import lru_cache
from io import BytesIO
from threading import Condition, Thread
import logging
import wave

from system import play_wave
from tones import takes, voice

VERSION = "2.2.0"
TONE_NAMES = {
    "wood": "木鱼双击", "water": "水滴上滑", "strings": "三拍拨弦",
    "drum": "低音鼓点", "glass": "玻璃风铃", "flute": "双音短笛",
    "pulse": "电子脉冲", "porch": "门廊灯", "hammer": "琴槌", "cup": "温水",
    "moth": "飞蛾", "toes": "踮脚", "pipes": "三支木笛", "off": "静音",
}
AVAILABLE_TONES = tuple(key for key in TONE_NAMES if key != "off")
# Match the app order in feeds.NAMES. Saved choices take precedence.
DEFAULT_TONES = ("porch", "cup", "hammer", "pipes", "moth", "toes", "hammer", "moth")
# So many sounds are saved under "tones", and those of later apps under "more_tones". A longer list there is one of an
# earlier version that had ZCode and Kimi, and every Howlbox up to 2.0.0 reads it so.
FIRST_TONES = 5
TONE_LEVELS = {  # Duration in seconds and peak level at full volume.
    "wood": (.39, .86), "water": (.49, .53), "strings": (.78, .65),
    "drum": (.47, .89), "glass": (.82, .53), "flute": (.52, .48),
    "pulse": (.46, .50), "porch": (1.5, .72), "hammer": (1.35, .55), "cup": (1.5, .41),
    "moth": (1.4, .38), "toes": (1.3, .43), "pipes": (1.6, .52),
}
RATE = 32000


def read_options(prefs):
    stored = prefs.get("tones")
    if not isinstance(stored, list):
        stored = []
    elif len(stored) in (6, 7):
        # Earlier profiles saved tones with ZCode and Kimi at places 3 and 4.
        stored = stored[:3] + stored[5:7]
    stored = stored[:FIRST_TONES] + list(DEFAULT_TONES[len(stored):FIRST_TONES])
    more = prefs.get("more_tones")
    stored += more if isinstance(more, list) else []
    stored += DEFAULT_TONES[len(stored):]
    tones = [t if isinstance(t, str) and t in TONE_NAMES else d
             for t, d in zip(stored, DEFAULT_TONES)]
    volume = prefs.get("volume", 55)
    if type(volume) is not int:
        volume = 55
    return bool(prefs.get("sound", True)), tones, max(1, min(volume, 100))


@lru_cache(maxsize=sum(map(takes, AVAILABLE_TONES)))
def _samples(tone, take=0):
    duration, level = TONE_LEVELS[tone]
    count = int(RATE*duration)
    raw = [voice(tone, i/RATE, take) * min(1, (count-i-1)/(RATE*.035)) for i in range(count)]
    peak = max(map(abs, raw))
    gain = level * 32767 / peak
    return array("d", (v*gain for v in raw))


def wave_bytes(tone, volume, turn=0):
    """The sound as a WAV file. `turn` says how often it has been rung before, for one that is not always the same."""
    if tone not in AVAILABLE_TONES or volume <= 0:
        return b""
    scale = min(volume, 100)/100
    frames = array("h", (round(x*scale) for x in _samples(tone, turn % takes(tone))))
    stream = BytesIO()
    with wave.open(stream, "wb") as wav:
        wav.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        wav.writeframes(frames.tobytes())
    return stream.getvalue()


def fresh_reply(before, after, started):
    known = {n.key for n in before}
    return any(n.unread and n.at >= started and n.key not in known for n in after)


class Player:
    """Rings one sound after another on a thread of its own, and works sounds out ahead while nothing waits to be rung."""

    def __init__(self, report):
        self.report = report
        self.generation = 0
        self.turns = {}
        self.prepared = frozenset()
        # What waits to be rung, and which sounds are to be worked out ahead. Both are touched only while `news` is held.
        self.jobs, self.ahead, self.news = deque(), deque(), Condition()
        Thread(target=self._run, daemon=True).start()

    def play(self, tone, volume, preview=False):
        with self.news:
            if tone in AVAILABLE_TONES and (preview or len(self.jobs) < len(DEFAULT_TONES)):
                self.jobs.append((self.generation, tone, volume))
                self.news.notify()

    def prepare(self, tones):
        """Work out these sounds before they are needed: on a busy computer that can take seconds, and a reply should not wait."""
        with self.news:
            new = set(tones) & set(AVAILABLE_TONES) - self.prepared
            self.prepared |= new
            self.ahead.extend((tone, take) for tone in sorted(new) for take in range(takes(tone)))
            self.news.notify()

    def cancel(self):
        self.generation += 1

    def _next(self):
        """What to do next and with what. A reply always goes before a sound that is only being prepared."""
        with self.news:
            self.news.wait_for(lambda: self.jobs or self.ahead)
            return (self._ring, self.jobs.popleft()) if self.jobs else (self._work_ahead, self.ahead.popleft())

    def _run(self):
        while True:
            act, what = self._next()
            act(*what)

    def _work_ahead(self, tone, take):
        try:
            _samples(tone, take)
        except Exception as error:
            # The thread must live on: it is the one that rings.
            logging.warning("The sound %s could not be prepared: %s", tone, type(error).__name__)

    def _ring(self, generation, tone, volume):
        if generation != self.generation:
            return
        try:
            turn = self.turns.get(tone, 0)
            data = wave_bytes(tone, volume, turn)
            self.turns = {**self.turns, tone: turn + 1}
            if data:
                play_wave(data)
        except (RuntimeError, OSError):
            logging.warning("No playback device or audio unavailable")
            self.report("无法播放提示音，请检查音频输出设备")
