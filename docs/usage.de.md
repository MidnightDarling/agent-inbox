# Abo-Nutzung

[English](usage.md) · [简体中文](usage.zh-CN.md) · **[Deutsch](usage.de.md)** · [Zurück zur README](../README.de.md)

Das Projekt kann auch auslesen, wie viel deines Abos du verbraucht hast. Die Werte erscheinen in der Ansicht **USAGE** des [neuen Panels](../README.de.md#macos). Das ursprüngliche Panel zeigt sie nicht an.

| App | Zeiträume | Herkunft der Werte | Geht online |
| --- | --- | --- | --- |
| Claude | 5 Stunden, Woche | Der Nutzungsverlauf, den die Claude-Desktop-App speichert. Er kann einen Tag oder länger zurückliegen und enthält keine Rücksetzzeiten. Claude Code im Terminal kann über seine Statuszeile neuere Werte mit Rücksetzzeiten liefern. | Nein |
| GPT | 5 Stunden, Woche | Die Limits, die Codex in seine lokalen Sitzungsprotokolle schreibt, Stand der letzten Antwort. | Nein |
| Antigravity | 5 Stunden, Woche | Googles eigener Befehl `agy usage --json`, sofern das Werkzeug installiert ist. | Ja, nur mit deiner Erlaubnis: einmal bei jedem Start des Panels, danach höchstens alle zehn Minuten |

Für Claude und GPT werden weder Anmeldedaten noch Tokens gelesen. Die Anmeldung, die `agy` verwendet, bekommt Agent Inbox nie zu sehen. Ist die Rücksetzzeit eines Werts von Claude oder GPT vorbei, wird er nicht mehr angezeigt. Das gesonderte Wochenlimit von Claude für ein einzelnes Modell ist nicht enthalten. Kimi, ZCode, Hermes und Grok werden noch nicht unterstützt.

Für die neueren Werte aus Claude Code startest du Agent Inbox aus dem Quellcode und lässt Claude Code (ab 2.1.80) die Daten seiner Statuszeile an `usage.py` weitergeben. Trage dazu Folgendes mit deinen eigenen Pfaden in `~/.claude/settings.json` ein. Unter Windows liegt Python in `.venv\Scripts\python.exe`. Wenn du nur das neue Panel installiert hast, nimm stattdessen das Python in `panel/.venv`.

```json
{
  "statusLine": {
    "type": "command",
    "command": "'/path/to/agent-inbox/.venv/bin/python' -B '/path/to/agent-inbox/src/howlbox/usage.py'"
  }
}
```

Der Befehl speichert nur die beiden Prozentwerte, ihre Rücksetzzeiten und den Zeitpunkt der Messung. Er gibt nichts aus, die Statuszeile bleibt also leer. Wenn du schon ein Skript für die Statuszeile verwendest, behalte es und lass es seine Eingabe auch an `usage.py` weitergeben.
