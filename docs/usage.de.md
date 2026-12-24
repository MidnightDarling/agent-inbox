# Abo-Nutzung

[English](usage.md) · [简体中文](usage.zh-CN.md) · **[Deutsch](usage.de.md)** · [Zurück zur README](../README.de.md)

Howlbox kann auch auslesen, wie viel deines Abos du verbraucht hast. Die Werte erscheinen in der Ansicht **USAGE** des [Panels](../README.de.md#macos).

| App | Zeiträume | Herkunft der Werte | Geht online |
| --- | --- | --- | --- |
| Claude | 5 Stunden, Woche, Woche eines einzelnen Modells, Ausgabenlimit | Der Nutzungsverlauf, den die Claude-Desktop-App speichert. Er kann einen Tag oder länger zurückliegen und enthält keine Rücksetzzeiten. Claude Code im Terminal kann über seine Statuszeile neuere Werte mit Rücksetzzeiten (einschließlich Gateway-Ausgabenlimits) liefern. Wenn du es erlaubst, wird auch das Kommandozeilenprogramm `claude` selbst gefragt, mit der Anfrage hinter seiner eigenen Ansicht `/usage` (`get_usage`). Das liefert den aktuellen Stand und auch das Wochenlimit eines einzelnen Modells wie Fable. | Nur nach Freigabe der Live-Abfrage, zu den unten genannten Zeitpunkten |
| GPT | Woche, dazu 5 Stunden, wenn dein Konto dieses Limit hat | Die Limits, die Codex in seine lokalen Sitzungsprotokolle schreibt (Stand der letzten lokalen Antwort), sowie optional Live-Abfragen über `codex app-server` (`account/rateLimits/read`). Auf dem Mac bringt die ChatGPT-App das nötige `codex` mit, sonst muss `codex` installiert sein. | Nur nach Freigabe der Live-Abfrage, zu den unten genannten Zeitpunkten |
| Antigravity | 5 Stunden, Woche, jeweils für Googles eigene Modelle und für die von Claude | Googles eigener Befehl `agy usage --json`, sofern das Werkzeug ab Version 1.5.28 installiert ist. | Ja, nur mit deiner Erlaubnis, zu den unten genannten Zeitpunkten |
| Grok | Woche oder Monat | Der Wochenwert, den die Desktop-App Grok Bot für sich selbst festhält, mit seiner Rücksetzzeit. Wenn du es erlaubst, wird auch das Kommandozeilenprogramm `grok` gefragt: eine Version 1.x mit der Anfrage hinter ihrer eigenen Ansicht `/usage` (`x.ai/billing`), eine 2.x mit `grok usage --json`. | Nur nach Freigabe der Live-Abfrage, zu den unten genannten Zeitpunkten |
| Hermes | 5 Stunden, Woche, Monat | Die Limits des Kimi-Coding-Plans, mit dessen Schlüssel Hermes arbeitet, über Hermes’ eigenen Befehl `hermes usage --json`. Hermes braucht dafür ein kleines Plugin, das wir anbieten. | Ja, nur mit deiner Erlaubnis, zu den unten genannten Zeitpunkten |

**Wann gefragt wird.** Beim Start des Panels, nach einer neuen Antwort der jeweiligen App, wenn du dir die Nutzungsansicht ansiehst und ein Wert darin älter als eine Minute ist, und wenn du auf Aktualisieren drückst; sonst höchstens alle fünf Minuten. Zwischen zwei Abfragen liegen mindestens fünfzehn Sekunden. Eine fehlgeschlagene Abfrage wird nach einer halben Minute wiederholt, danach in wachsenden Abständen.

**Die Live-Nutzung von Claude** braucht das Kommandozeilenprogramm `claude`, das auf diesem Computer bei deinem Claude-Konto angemeldet ist. Die Claude-Desktop-App hat ihre eigene Anmeldung, die hier nicht zählt: Führe einmal `claude auth login` im Terminal aus. Solange niemand angemeldet ist, steht das auf der Karte. Howlbox gibt `claude` keinen Prompt, die Abfrage verbraucht also nichts von deinem Kontingent. Anthropic nennt diese Anfrage experimentell. Sollte eine neue Version von `claude` sie ändern, zeigt die Karte wieder den Nutzungsverlauf und sagt, wie alt er ist. Ein Limit, das nur `claude` kennt, bleibt bis zu seiner Rücksetzung stehen und nennt ebenfalls sein Alter.

**Die Woche von Grok** ist der Wert, den Grok Bot in seinem Kontomenü zeigt. Grok Bot fragt ihn ab, wenn es startet, wenn du dieses Menü öffnest und wenn du eine Nachricht schickst und die letzte Abfrage mehr als fünf Minuten zurückliegt. Was deine Bots verbrauchen, während sie arbeiten, ist ab der nächsten Abfrage enthalten. Ein Wert, der nicht mehr frisch ist, nennt sein Alter. Bei The X Subscription teilen sich Grok Bot, Grok Build und die Grok-Apps ein gemeinsames Wochenkontingent, es zählt also, was du in einem von ihnen verbrauchst. Bei einem älteren Abo hat Grok Bot ein eigenes Kontingent, und die Karte nennt es beim Namen. Bist du in mehreren Teams, ist es die Woche des Teams, das Grok Bot zuletzt abgefragt hat. Ein Probeabo hat kein Wochenlimit, deshalb wird keines angezeigt.

**Die Live-Nutzung von Grok** braucht das Kommandozeilenprogramm `grok` (Grok Build) ab Version 1.0.116, bei den 2.x ab 2.0.25, das auf diesem Computer bei deinem Grok-Konto angemeldet ist. Grok Bot hat seine eigene Anmeldung, die hier nicht zählt: Führe einmal `grok login` im Terminal aus. `grok` aktualisiert sich selbst, wenn du es öffnest, es sei denn, du hast das abgeschaltet. Ist deines zu alt, steht das auf der Karte, und `grok update` hilft. Ein älteres fragt Howlbox nicht, denn manche davon löschen alte Unterhaltungen, sobald sie laufen. Howlbox gibt `grok` keinen Prompt, die Abfrage verbraucht also nichts von deinem Kontingent. Die Karte zeigt dann den neueren Wert: was `grok` gesagt oder was Grok Bot abgefragt hat. Bei einem älteren Abo sind das zwei Kontingente, und sie zeigt beide, jedes mit seinem Namen. Beide zeigt sie auch, wenn du bei den beiden mit verschiedenen Konten angemeldet bist; die Zeile ohne Namen ist dann die von Grok Bot. Wer Grok nur im Terminal nutzt, braucht dafür kein Grok Bot: Auch dann wird Grok beim ersten Start angeboten. Was du Grok im Terminal gesagt hast, wird nicht gelesen; Howlbox zeigt nur die Antworten von Grok Bot.

**Der Kimi-Plan hinter Hermes.** Hermes hat keine eigenen Limits; es arbeitet mit den Plänen und Schlüsseln, die du ihm gibst. Hat sein Hauptagent den Schlüssel eines Kimi-Coding-Plans, kann Howlbox Hermes fragen, wie viel davon verbraucht ist, und Hermes fragt Kimi. Von Haus aus kann Hermes das noch nicht. [Ein kleines Plugin von uns](../integrations/hermes/kimi-coding-usage/README.md) (Englisch) bringt es ihm bei. Führe dafür einmal diesen Befehl im Terminal aus:

```bash
hermes -p default plugins install MidnightDarling/howlbox/integrations/hermes/kimi-coding-usage
```

Hermes meldet vielleicht, das Plugin sei nicht aktiviert, es wirkt aber, sobald es da ist. Danach erscheint in der Nutzungsansicht der Schalter; ohne das Plugin gibt es ihn nicht. Alle, die einen Schlüssel desselben Plans haben, teilen sich dessen Limits. Die Karte zeigt also, was ihr zusammen verbraucht habt. Ältere Pläne haben ein Wochenlimit, neuere nicht. Wie man danach fragt, dokumentiert Kimi nicht; ändert sich dort etwas, kann die Karte verschwinden.

**Die letzten 7 Tage.** Aufgeklappt zeigen die Karten von Claude, GPT, Antigravity und Hermes auch die Token, die an jedem der letzten sieben Tage verbraucht wurden (heute ganz rechts), und ihre Summe. Sie werden aus den Zahlen zusammengezählt, die Claude Code, Codex, Antigravity und Hermes in ihre Sitzungsaufzeichnungen auf diesem Computer schreiben, ohne online zu gehen. Hermes hält nur die Summe jeder Unterhaltung fest. Ging eine über mehrere Tage, wird sie nach der Zahl der Antworten auf die Tage verteilt; die Werte pro Tag sind bei Hermes also ungefähr, nicht genau. Unter dem Mauszeiger sagt die Karte das auch. Was erneut aus dem Cache gelesen wurde, zählt nicht mit. Nutzung auf einem anderen Computer oder im Web steht nicht in diesen Aufzeichnungen; die Summe ist also nicht der Wert, nach dem dein Abo rechnet.

**Auf diesem Computer.** Die Aufzeichnungen von Antigravity sagen auch, wer diese Token verbraucht hat. Die Karte trennt deine eigenen Unterhaltungen von Subagenten („Subagenten u. a.“ zählt auch mit, was nicht mehr in der Unterhaltungsliste von Antigravity steht, etwa Archiviertes) und nennt für jedes Modell seinen Anteil, wie viel es gelesen und geschrieben hat und wie viel des Gelesenen aus seinem Cache kam. Wird eine Unterhaltung lang oder gibst du `/compact` ein, fasst Antigravity das Bisherige zusammen, und auch das kostet Token. Sie stehen in einer eigenen Zeile, „Komprimierung“, weil die Aufzeichnungen nicht sagen, welches Modell es war. Die Anteile lassen wie die Tage weg, was erneut aus dem Cache gelesen wurde. „Ein“ enthält es und ist deshalb viel größer als die Summe der Tage. Dafür braucht es weder `agy` noch eine Verbindung: Fehlt das Werkzeug oder ist es nicht freigegeben, zeigt die Karte die letzten sieben Tage für sich.

Die Karte von Hermes hat dieselbe Tabelle nach Modellen, über alle seine Agenten zusammen und gleich, von welchem Anbieter ein Modell kam. Sie zählt, was Hermes auf diesem Computer verbraucht hat, mit jedem Modell. Die Limits darüber gehören dagegen zum Kimi-Plan und zählen alle mit, die ihn teilen. Gibt es keinen Kimi-Plan, nach dem gefragt werden kann, zeigt die Karte die letzten sieben Tage für sich.

Für Claude, Grok und die lokale GPT-Nutzung werden weder Anmeldedaten noch Tokens gelesen. Die Anmeldung, die `agy`, `claude`, `codex` oder `grok` verwendet, bekommt Howlbox nie zu sehen, ebenso wenig den Schlüssel, den `hermes` verwendet. Ist die Rücksetzzeit eines Werts vorbei, wird er nicht mehr angezeigt. Das gesonderte Wochenlimit von Claude für ein einzelnes Modell ist nur bekannt, wenn `claude` gefragt wird.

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
