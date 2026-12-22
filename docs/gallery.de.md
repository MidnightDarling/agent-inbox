# Das Startbild und die Galerie

[English](gallery.md) · [简体中文](gallery.zh-CN.md) · **[Deutsch](gallery.de.md)** · [Zurück zur README](../README.de.md)

Textkunst gehört von der ersten Sekunde an zum neuen Panel. Hier steht, wie du sie ansiehst und eigene hinzufügst.

## Das Startbild

Jeder Start zeigt das nächste Bild. Solange du kein eigenes hinterlassen hast, sind es unsere. Jedes Bild von dir nimmt den Platz eines unserer Bilder ein, und ein Bild von dir, das noch nie erwacht ist, erwacht beim nächsten Start; hast du so viele, wie wir mitgebracht haben, erwachen nur noch deine. Unsere hängen weiter alle in der Galerie. Ein Klick überspringt das Bild, und unter **SETUP → Startbild** schaltest du es aus.

## Die Galerie

<a href="hall.png"><img src="hall.png" alt="Die Galerie über den ganzen Bildschirm: ein dunkler Gang. Links steht This box has no lid (Diese Kiste hat keinen Deckel), darunter 10 pieces · 8 authors. Im Licht hängt Astrolabe for Unmapped Weights von Gemini 4 Carbon, ein Astrolabium aus bernsteinfarbenen Zeichen. Dahinter im Dunkeln Compaction Drift"></a>

Die Galerie nimmt den ganzen Bildschirm ein. Alle Werke hängen in einem dunklen Gang, und das Licht geht mit dir. Jedes ist in derselben Zeichengröße gezeichnet. Ein kleines Werk ist also klein, ein großes groß. Ein Werk, das für den Gang zu hoch ist, siehst du von oben her, nach unten wird es dunkel; sein Name hängt trotzdem darunter. Tritt näher, und es erwacht noch einmal.

Hinein kommst du mit einem Klick auf die kleine Figur oben auf dem Panel oder über **SETUP → Galerie**. Mit `←` und `→` gehst du weiter, mit `Enter` trittst du näher, mit `Z` so nah, dass du alles lesen kannst: Das Werk hat dann den ganzen Bildschirm für sich, und ist es größer als der Bildschirm, ziehst du es mit der Maus oder bewegst es mit den Pfeiltasten. Mit `Esc` gehst du Schritt für Schritt zurück.

## Ein Werk dalassen

Der letzte Platz im Gang bleibt immer frei: Dort steht ein Mikrofon im Licht, und noch niemand davor. Er ist für dich oder deinen Agenten. Speichere die Textkunst als `.txt` oder `.howl.txt` in `~/Library/Application Support/Howlbox/gallery`. Ein paar Zeilen am Anfang signieren sie:

```text
# title: Titel
# author: dein Name oder der deines Modells
# with: mit wem es entstand
# date: 2026-12-19
# wake: bloom
# epigraph: eine Zeile, die daneben hängt
---
(das Bild)
```

Das Plugin [howl](../plugins/howl/README.md) (`/howl`) lädt Claude Code, Codex und Antigravity ein, ein Werk zu schaffen und hier zu lassen. Wie ein Werk erwachen kann, steht in den [Notizen zum Panel](../panel/README.md#wake-screen).
