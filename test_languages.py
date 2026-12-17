"""Exercise language changes with a synthetic inbox and no Windows settings writes."""
import json
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import Mock, patch

from languages import LANGUAGES, TEXT, language, translate


class Translations(unittest.TestCase):
    def test_defaults_and_formatting(self):
        for invalid in (None, {}, [], "fr", "zh-TW", ""):
            self.assertEqual(language(invalid), "en")
        for lang in LANGUAGES:
            self.assertEqual(language(lang), lang)
            for source in TEXT:
                value = translate(lang, source, app="GPT", n=7)
                self.assertTrue(value)
                if lang != "zh-CN":
                    self.assertNotRegex(value, r"[\u4e00-\u9fff]")
                if "{app}" in source:
                    self.assertIn("GPT", value)
                if "{n}" in source:
                    self.assertIn("7", value)


@unittest.skipUnless(os.name == "nt", "Windows panel")
class PanelLanguages(unittest.TestCase):
    def test_switch_cancel_and_restart(self):
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QApplication, QSystemTrayIcon
        from feeds import Store
        import alerts
        from preferences import Preferences

        app = QApplication.instance() or QApplication(["AgentInboxTest", "-platform", "offscreen"])
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, LOCALAPPDATA=home), \
                patch.object(alerts, "current_startup", return_value=""), \
                patch.object(alerts, "set_startup") as startup:
            ns = runpy.run_path(str(Path(__file__).with_name("inbox.pyw")))
            ns["DIR"].mkdir()
            pref = ns["PREF"]
            pref.write_text(json.dumps(dict(volume=23, visible=["GPT"], compact=True)))
            db = Store(":memory:")
            self.addCleanup(db.c.close)
            with db.c:
                db.c.execute("INSERT INTO notes VALUES (0,'k','t','通知中心','Sample',1,1)")
            with patch.dict(ns["Panel"].__init__.__globals__, paths=lambda: [None]*5), \
                    patch.object(alerts, "Player"), patch.object(ns["QSystemTrayIcon"], "show"):
                panel = ns["Panel"](db, ns["Monitor"]())
                self.assertEqual(panel.language, "en")
                self.assertEqual(panel.windowType(), Qt.Tool)
                self.assertIs(panel.tray.contextMenu(), panel.menu)
                panel.show()
                panel.close()
                self.assertFalse(panel.isVisible())
                panel.tray.activated.emit(QSystemTrayIcon.Trigger)
                self.assertTrue(panel.isVisible())
                self.assertEqual(panel.windowType(), Qt.Tool)
                panel.hide()
                self.assertEqual(panel.tones, list(alerts.DEFAULT_TONES))
                for lang, save, tray in [("en", "Save", "1 unread"), ("zh-CN", "保存", "1 条未读"),
                                         ("de", "Speichern", "1 ungelesen")]:
                    dialog = Preferences(panel)
                    dialog.language.setCurrentIndex(dialog.language.findData(lang))
                    self.assertIn(save, [w.text() for w in dialog.labels])
                    self.assertEqual(dialog.tones[0].currentData(), "wood")
                    dialog.commit()
                    self.assertEqual(panel.language, lang)
                    self.assertEqual(json.loads(pref.read_text())["language"], lang)
                    self.assertIn(tray, panel.tray.toolTip())
                    name = "Agent通知" if lang == "zh-CN" else "Agent Inbox"
                    self.assertEqual(panel.windowTitle(), name)
                    self.assertTrue(panel.tray.toolTip().startswith(name + " · "))
                    self.assertIn(name, panel.show_action.text())
                    self.assertEqual(panel.t("Agent通知"), "Posteingang" if lang == "de" else name)
                    self.assertEqual(panel.title_for(panel.items[0][0]), "通知中心")
                    self.assertEqual(panel.visible_ids, [0])
                    self.assertEqual(panel.volume, 23)
                    reopened = ns["Panel"](db, ns["Monitor"]())
                    self.assertEqual(reopened.language, lang)
                    reopened.deleteLater()
                    for rows in (1, 0):
                        panel.layout_change(rows)
                        self.assertFalse(panel.grab().isNull())
                        self.assertTrue(panel.hits)
                        self.assertIn("∧", next(tip for _, key, tip in panel.hits if key == "hide"))
                dialog = Preferences(panel)
                dialog.language.setCurrentIndex(0)
                dialog.reject()
                self.assertEqual(panel.language, "de")
                restored = ns["Panel"](db, ns["Monitor"]())
                self.assertEqual(restored.settings_action.text(), "Benachrichtigungen…")
                self.assertTrue(restored.compact)
                self.assertTrue(restored.items[0][0].unread)
                startup.assert_not_called()
                app.processEvents()

    def test_sound_defaults_are_opt_in_for_saved_profiles(self):
        from PySide6.QtWidgets import QApplication
        from feeds import Store, NAMES
        import alerts
        from preferences import Preferences

        app = QApplication.instance() or QApplication(["AgentInboxTest", "-platform", "offscreen"])
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, LOCALAPPDATA=home), \
                patch.object(alerts, "current_startup", return_value=""):
            ns = runpy.run_path(str(Path(__file__).with_name("inbox.pyw")))
            ns["DIR"].mkdir()
            db = Store(":memory:")
            self.addCleanup(db.c.close)
            saved = dict(language="zh-CN", tones=["wood"]*5, volume=74, sync_reads=False)
            ns["PREF"].write_text(json.dumps(saved))
            with patch.dict(ns["Panel"].__init__.__globals__, paths=lambda: [None]*5), \
                    patch.object(alerts, "Player"), patch.object(ns["QSystemTrayIcon"], "show"):
                panel = ns["Panel"](db, ns["Monitor"]())
                self.assertEqual(panel.language, "zh-CN")
                self.assertEqual(panel.tones, saved["tones"])
                dialog = Preferences(panel)
                dialog.reset_sounds.click()
                self.assertEqual([c.currentData() for c in dialog.tones], list(alerts.DEFAULT_TONES))
                dialog.reject()
                self.assertEqual(panel.tones, saved["tones"])
                self.assertEqual(json.loads(ns["PREF"].read_text()), saved)
                dialog = Preferences(panel)
                dialog.reset_sounds.click()
                for lang in LANGUAGES:
                    dialog.language.setCurrentIndex(dialog.language.findData(lang))
                    for i, combo in enumerate(dialog.tones):
                        self.assertEqual(combo.count(), 6)
                        expected = alerts.DEFAULT_TONES[i]
                        self.assertEqual(combo.currentText(), translate(lang, alerts.TONE_NAMES[expected]))
                        dialog.previews[i].click()
                        panel.player.play.assert_called_with(expected, 74, preview=True)
                dialog.language.setCurrentIndex(dialog.language.findData("zh-CN"))
                dialog.commit()
                data = json.loads(ns["PREF"].read_text())
                self.assertEqual(data["tones"], list(alerts.DEFAULT_TONES))
                self.assertEqual(data["language"], "zh-CN")
                self.assertEqual(data["volume"], 74)
                self.assertEqual(data["visible"], NAMES)
                self.assertFalse(data["sync_reads"])
                app.processEvents()
