"""Reminder preferences shared by the panel and the tray."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QGridLayout, QHBoxLayout, QLabel,
    QPushButton, QSlider, QVBoxLayout, QWidget,
)

import alerts
from feeds import NAMES
import system
from languages import LANGUAGES, translate


class Preferences(QDialog):
    def __init__(self, panel):
        super().__init__(panel)
        self.panel = panel
        self.labels = {}
        self.error_message = ""
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setMinimumWidth(470)
        self.setStyleSheet("""
            QDialog { background:#141d2b; }
            QLabel, QCheckBox, QPushButton, QComboBox {
                color:#eef3fc; font:13px 'UI_FONT';
            }
            QCheckBox { spacing:9px; font-weight:600; }
            QCheckBox::indicator { width:17px; height:17px; }
            QLabel#sub { color:#a9b8cc; font-size:12px; }
            QLabel#warning { color:#ffb398; font-size:12px; }
            QPushButton, QComboBox { border-radius:6px; padding:6px 11px;
                background:#25344a; border:1px solid #3a4d67; }
            QPushButton:hover, QComboBox:hover { background:#344960; }
            QComboBox QAbstractItemView { color:#f0f3fb; background:#25344a;
                selection-background-color:#385473; }
            QPushButton#ok { color:#102531; background:#64dfc0; font-weight:600; }
            QPushButton#ok:hover { background:#8aebd4; }
            QPushButton:disabled, QComboBox:disabled, QLabel:disabled { color:#8090a7; }
            QSlider::groove:horizontal { height:5px; background:#36465c; border-radius:2px; }
            QSlider::sub-page:horizontal { background:#62dabb; border-radius:2px; }
            QSlider::handle:horizontal { width:14px; margin:-5px 0; border-radius:7px; background:#dbfff6; }
        """.replace("UI_FONT", system.ui_font()))
        outer = QVBoxLayout(self)
        outer.setContentsMargins(22, 14, 22, 16)
        outer.setSpacing(9)
        language_row = QHBoxLayout()
        language_row.addWidget(self.localized(QLabel, "语言"))
        language_row.addStretch()
        self.language = QComboBox()
        self.language.setMinimumWidth(176)
        for code, name in LANGUAGES.items():
            self.language.addItem(name, code)
        self.language.setCurrentIndex(self.language.findData(panel.language))
        language_row.addWidget(self.language)
        outer.addLayout(language_row)
        self.startup = self.localized(QCheckBox, "登录 Windows 后自动启动")
        outer.addWidget(self.startup)
        hint = self.localized(QLabel, "仅对当前账户生效。移动程序后请重新设置。")
        hint.setObjectName("sub")
        hint.setWordWrap(True)
        try:
            command = alerts.current_startup()
            self.startup.setChecked(bool(command))
            if command and command.casefold() != alerts.startup_command().casefold():
                self.labels[hint] = "已设为从其他位置启动，保存后将改用此版本。"
        except OSError:
            self.startup.setEnabled(False)
            self.labels[hint] = "无法读取当前账户的启动项。"
        outer.addWidget(hint)
        divider = QWidget()
        divider.setFixedHeight(1)
        divider.setStyleSheet("background:#354357")
        outer.addWidget(divider)
        self.sync_reads = self.localized(QCheckBox, "在原应用查看对话后，自动标为已读")
        self.sync_reads.setChecked(panel.watch.sync_reads)
        outer.addWidget(self.sync_reads)
        self.sound = self.localized(QCheckBox, "新回复提示音")
        self.sound.setChecked(panel.sound)
        sound_row = QHBoxLayout()
        sound_row.addWidget(self.sound)
        sound_row.addStretch()
        self.reset_sounds = self.localized(QPushButton, "恢复默认音效")
        self.reset_sounds.setAutoDefault(False)
        self.reset_sounds.clicked.connect(self.restore_tones)
        sound_row.addWidget(self.reset_sounds)
        outer.addLayout(sound_row)
        self.options = QWidget()
        grid = QGridLayout(self.options)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setVerticalSpacing(9)
        grid.setHorizontalSpacing(12)
        grid.setColumnStretch(1, 1)
        self.volume = QSlider(Qt.Horizontal)
        self.volume.setRange(1, 100)
        self.volume.setValue(panel.volume)
        self.tones = []
        self.checks = []
        self.previews = []
        guide = self.localized(QLabel, "勾选要显示的应用。隐藏后保留历史，不响铃也不计入未读。")
        guide.setObjectName("sub")
        guide.setWordWrap(True)
        outer.addWidget(guide)
        for i, name in enumerate(NAMES):
            check = QCheckBox(name)
            check.setChecked(i in panel.visible_ids)
            self.checks.append(check)
            grid.addWidget(check, i, 0)
            select = QComboBox()
            for key, title in alerts.TONE_NAMES.items():
                select.addItem(title, key)
            select.setCurrentIndex(select.findData(panel.tones[i]))
            self.tones.append(select)
            grid.addWidget(select, i, 1)
            button = self.localized(QPushButton, "试听")
            button.setAutoDefault(False)
            self.previews.append(button)
            check.toggled.connect(self.update_options)
            select.currentIndexChanged.connect(self.update_options)
            button.clicked.connect(
                lambda _, s=select: panel.player.play(s.currentData(), self.volume.value(), preview=True))
            grid.addWidget(button, i, 2)
        grid.addWidget(self.localized(QLabel, "提示音量"), len(NAMES), 0)
        grid.addWidget(self.volume, len(NAMES), 1)
        value = QLabel(f"{panel.volume}%")
        value.setAlignment(Qt.AlignCenter)
        self.volume.valueChanged.connect(lambda n: value.setText(f"{n}%"))
        grid.addWidget(value, len(NAMES), 2)
        self.sound.toggled.connect(self.update_options)
        self.update_options()
        outer.addWidget(self.options)
        self.warning = QLabel()
        self.warning.setObjectName("warning")
        self.warning.setWordWrap(True)
        self.warning.hide()
        outer.addWidget(self.warning)
        actions = QHBoxLayout()
        version = QLabel("Agent Inbox  ·  v" + alerts.VERSION)
        version.setObjectName("sub")
        actions.addWidget(version)
        actions.addStretch()
        cancel = self.localized(QPushButton, "取消")
        cancel.clicked.connect(self.reject)
        actions.addWidget(cancel)
        save = self.localized(QPushButton, "保存")
        save.setObjectName("ok")
        save.setDefault(True)
        save.clicked.connect(self.commit)
        actions.addWidget(save)
        outer.addLayout(actions)
        self.language.currentIndexChanged.connect(self.retranslate)
        self.retranslate()
        self.adjustSize()
        screen = panel.screen().availableGeometry()
        center = panel.frameGeometry().center() if panel.isVisible() else screen.center()
        self.move(max(screen.left(), min(center.x()-self.width()//2, screen.right()-self.width()-8)),
                  max(screen.top(), min(center.y()-self.height()//2, screen.bottom()-self.height()-50)))

    def localized(self, widget, source):
        control = widget()
        self.labels[control] = source
        return control

    def retranslate(self):
        lang = self.language.currentData()
        self.setWindowTitle(translate(lang, "提醒设置"))
        for control, source in self.labels.items():
            control.setText(translate(lang, source))
        for combo in self.tones:
            for index in range(combo.count()):
                combo.setItemText(index, translate(lang, alerts.TONE_NAMES[combo.itemData(index)]))
        if self.error_message:
            self.warning.setText(translate(lang, self.error_message))
        if self.isVisible():
            self.adjustSize()

    def restore_tones(self):
        for combo, tone in zip(self.tones, alerts.DEFAULT_TONES):
            combo.setCurrentIndex(combo.findData(tone))

    def update_options(self):
        sound = self.sound.isChecked()
        self.reset_sounds.setEnabled(sound and any(
            combo.currentData() != tone for combo, tone in zip(self.tones, alerts.DEFAULT_TONES)))
        self.volume.setEnabled(sound)
        for check, combo, preview in zip(self.checks, self.tones, self.previews):
            enabled = sound and check.isChecked()
            combo.setEnabled(enabled)
            preview.setEnabled(enabled and combo.currentData() != "off")

    def commit(self):
        panel = self.panel
        old = panel.sound, panel.tones, panel.volume, panel.visible_ids, panel.watch.sync_reads, panel.language
        try:
            panel.language = self.language.currentData()
            panel.sound = self.sound.isChecked()
            panel.tones = [c.currentData() for c in self.tones]
            panel.volume = self.volume.value()
            panel.visible_ids = [i for i, check in enumerate(self.checks) if check.isChecked()]
            panel.watch.sync_reads = self.sync_reads.isChecked()
            panel.save()
            if self.startup.isEnabled():
                on = self.startup.isChecked()
                if (alerts.startup_command() if on else "") != alerts.current_startup():
                    alerts.set_startup(on)
        except (ValueError, OSError) as exc:
            panel.sound, panel.tones, panel.volume, panel.visible_ids, panel.watch.sync_reads, panel.language = old
            try:
                panel.save()
            except OSError:
                pass
            self.error_message = str(exc) if isinstance(exc, ValueError) else "无法保存设置，请检查目录和登录启动项权限。"
            self.warning.setText(translate(self.language.currentData(), self.error_message))
            self.warning.show()
            return
        panel.player.cancel()
        panel.layout_change(0 if panel.compact else panel.rows, persist=False)
        panel.retranslate()
        self.accept()
