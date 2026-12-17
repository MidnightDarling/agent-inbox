"""Original notification sounds and per-user Windows sign-in settings."""
from array import array
from functools import lru_cache
from io import BytesIO
from math import exp, sin, tau
from pathlib import Path
from queue import Queue
from threading import Thread
import logging
import sys
import wave

VERSION = "0.4.0"
START_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
START_NAME = "AgentInbox"
TONE_NAMES = {"wood": "木鱼双击", "water": "水滴上滑", "strings": "三拍拨弦", "off": "静音"}
AVAILABLE_TONES = ("wood", "water", "strings")
DEFAULT_TONES = AVAILABLE_TONES + ("wood", "water")
RATE = 32000


def startup_command():
    # Use the persistent executable, never the one-file bundle's temp folder.
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    return f'"{pythonw}" -B "{Path(__file__).with_name("inbox.pyw").resolve()}"'


def current_startup():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, START_KEY) as key:
            return winreg.QueryValueEx(key, START_NAME)[0]
    except FileNotFoundError:
        return ""


def set_startup(enabled):
    import winreg
    command = startup_command()
    if enabled and len(command) > 259:
        raise ValueError("请将程序放到较短的路径后重试。")
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, START_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, START_NAME, 0, winreg.REG_SZ, command)
        else:
            try:
                winreg.DeleteValue(key, START_NAME)
            except FileNotFoundError:
                pass


def read_options(prefs):
    stored = prefs.get("tones")
    if not isinstance(stored, list):
        stored = []
    stored = stored + list(DEFAULT_TONES[len(stored):])
    tones = [t if isinstance(t, str) and t in TONE_NAMES else d
             for t, d in zip(stored, DEFAULT_TONES)]
    volume = prefs.get("volume", 55)
    if type(volume) is not int:
        volume = 55
    return bool(prefs.get("sound", True)), tones, max(1, min(volume, 100))


def _voice(tone, t):
    if tone == "water":
        # A rising bubble with a short, quieter harmonic.
        phase = tau * (520*t + 690*(t - .075*(1-exp(-t/.075))))
        return (1-exp(-t*190))*exp(-10*t)*(sin(phase) + .12*sin(2*phase))
    if tone == "wood":
        strikes = ((0, 710), (.157, 452))
        decay, overtone, gain = 31, 2.68, .40
    else:
        strikes = ((0, 392), (.108, 493.88), (.225, 659.25))
        decay, overtone, gain = 9, 2.005, .32
    value = 0
    for start, hz in strikes:
        u = t - start
        if u < 0:
            break
        phase = tau*hz*u
        value += (1-exp(-u*880))*exp(-decay*u) * (
            sin(phase) + gain*exp(-18*u)*sin(overtone*phase) + .12*sin(3.97*phase))
    return value


@lru_cache(maxsize=3)
def _samples(tone):
    duration = {"wood": .39, "water": .49, "strings": .78}[tone]
    count = int(RATE*duration)
    raw = [_voice(tone, i/RATE) * min(1, (count-i-1)/(RATE*.035)) for i in range(count)]
    peak = max(map(abs, raw))
    gain = {"wood": .86, "water": .53, "strings": .65}[tone] * 32767 / peak
    return tuple(v*gain for v in raw)


def wave_bytes(tone, volume):
    if tone not in AVAILABLE_TONES or volume <= 0:
        return b""
    scale = min(volume, 100)/100
    frames = array("h", (round(x*scale) for x in _samples(tone)))
    stream = BytesIO()
    with wave.open(stream, "wb") as wav:
        wav.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        wav.writeframes(frames.tobytes())
    return stream.getvalue()


def fresh_reply(before, after, started):
    known = {n.key for n in before}
    return any(n.unread and n.at >= started and n.key not in known for n in after)


class Player:
    def __init__(self, report):
        self.report = report
        self.jobs = Queue()
        self.generation = 0
        Thread(target=self._run, daemon=True).start()

    def play(self, tone, volume, preview=False):
        if tone in AVAILABLE_TONES and (preview or self.jobs.qsize() < len(DEFAULT_TONES)):
            self.jobs.put((self.generation, tone, volume))

    def cancel(self):
        self.generation += 1

    def _run(self):
        import winsound
        while True:
            generation, tone, volume = self.jobs.get()
            if generation != self.generation:
                continue
            try:
                data = wave_bytes(tone, volume)
                if data:
                    winsound.PlaySound(data, winsound.SND_MEMORY | winsound.SND_NODEFAULT)
            except (RuntimeError, OSError):
                logging.warning("No playback device or audio unavailable")
                self.report("无法播放提示音，请检查音频输出设备")
