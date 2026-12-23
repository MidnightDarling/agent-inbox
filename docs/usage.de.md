# Abo-Nutzung

[English](usage.md) · [简体中文](usage.zh-CN.md) · **[Deutsch](usage.de.md)** · [Zurück zur README](../README.de.md)

Howlbox kann auch auslesen, wie viel deines Abos du verbraucht hast. Die Werte erscheinen in der Ansicht **USAGE** des [Panels](../README.de.md#macos).

| App | Zeiträume | Herkunft der Werte | Geht online |
| --- | --- | --- | --- |
| Claude | 5 Stunden, Woche, Ausgabenlimit | Der Nutzungsverlauf, den die Claude-Desktop-App speichert. Er kann einen Tag oder länger zurückliegen und enthält keine Rücksetzzeiten. Claude Code im Terminal kann über seine Statuszeile neuere Werte mit Rücksetzzeiten (einschließlich Gateway-Ausgabenlimits) liefern. | Nein |
| GPT | 5 Stunden, Woche | Die Limits, die Codex in seine lokalen Sitzungsprotokolle schreibt (Stand der letzten lokalen Antwort), sowie optional Live-Abfragen über `codex app-server` (`account/rateLimits/read`), sofern `codex` installiert ist. | Nur nach Freigabe der Live-Abfrage: beim Start, nach einer neuen Antwort oder beim Aktualisieren, sonst höchstens alle fünf Minuten |
| Antigravity | 5 Stunden, Woche | Googles eigener Befehl `agy usage --json`, sofern das Werkzeug installiert ist. | Ja, nur mit deiner Erlaubnis: beim Start, nach einer neuen Antwort oder beim Aktualisieren, sonst höchstens alle fünf Minuten |

**Die letzten 7 Tage.** Aufgeklappt zeigen die Karten von Claude, GPT und Antigravity auch die Token, die an jedem der letzten sieben Tage verbraucht wurden (heute ganz rechts), und ihre Summe. Sie werden aus den Zahlen zusammengezählt, die Claude Code, Codex und Antigravity in ihre Sitzungsaufzeichnungen auf diesem Computer schreiben, ohne online zu gehen. Was erneut aus dem Cache gelesen wurde, zählt nicht mit. Nutzung auf einem anderen Computer oder im Web steht nicht in diesen Aufzeichnungen; die Summe ist also nicht der Wert, nach dem dein Abo rechnet.

**Auf diesem Computer.** Die Aufzeichnungen von Antigravity sagen auch, wer diese Token verbraucht hat. Die Karte trennt deine eigenen Unterhaltungen von Subagenten („Subagenten u. a.“ zählt auch mit, was nicht mehr in der Unterhaltungsliste von Antigravity steht, etwa Archiviertes) und nennt für jedes Modell seinen Anteil, wie viel es gelesen und geschrieben hat und wie viel des Gelesenen aus seinem Cache kam. Wird eine Unterhaltung lang oder gibst du `/compact` ein, fasst Antigravity das Bisherige zusammen, und auch das kostet Token. Sie stehen in einer eigenen Zeile, „Komprimierung“, weil die Aufzeichnungen nicht sagen, welches Modell es war. Die Anteile lassen wie die Tage weg, was erneut aus dem Cache gelesen wurde. „Ein“ enthält es und ist deshalb viel größer als die Summe der Tage. Dafür braucht es weder `agy` noch eine Verbindung: Fehlt das Werkzeug oder ist es nicht freigegeben, zeigt die Karte die letzten sieben Tage für sich.

Für Claude und die lokale GPT-Nutzung werden weder Anmeldedaten noch Tokens gelesen. Die Anmeldung, die `agy` oder `codex` verwendet, bekommt Howlbox nie zu sehen. Ist die Rücksetzzeit eines Werts vorbei, wird er nicht mehr angezeigt. Das gesonderte Wochenlimit von Claude für ein einzelnes Modell ist nicht enthalten. Hermes und Grok werden noch nicht unterstützt.

Für die neueren Werte aus Claude Code lässt du Claude Code (ab 2.1.80) die Daten seiner Statuszeile an `usage.py` weitergeben. Trage dazu Folgendes mit deinen eigenen Pfaden in `~/.claude/settings.json` ein (unter Windows liegt Python in `panel\.venv\Scripts\python.exe`):

```json
{
  "statusLine": {
    "type": "command",
    "command": "'/path/to/howlbox/panel/.venv/bin/python' -B '/path/to/howlbox/src/howlbox/usage.py'"
  }
}
```

Der Befehl speichert nur die Prozentwerte, ihre Rücksetzzeiten und den Zeitpunkt der Messung. Ohne weitere Argumente gibt er nichts aus, die Statuszeile bleibt also leer. Wenn du schon ein Programm für die Statuszeile verwendest, hänge `-- /path/to/your-status-script` (samt dessen Optionen) an den obigen Befehl an, damit `usage.py` dieselbe JSON-Eingabe direkt an dein Skript weiterreicht.
