"""Common language selector for standalone Qt windows."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QSizePolicy

from aaaa_common import i18n


class LanguageChoice(QComboBox):
    def __init__(self, language, changed):
        super().__init__()
        self.setObjectName("languageChoice")
        self.setAccessibleName("Sprache / Language")
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        for key, label in i18n.LANGUAGES:
            self.addItem(label, key)
        self.setCurrentIndex(self.findData(language))
        self.activated.connect(lambda: changed())

    def key(self, default="de"):
        return self.currentData() or default

    def at_right(self, row):
        row.addStretch()
        row.addWidget(self, 0, Qt.AlignRight | Qt.AlignTop)
        return self


def save_language(language):
    from aaaa_common.ui_common import load_config, save_config
    i18n.set_language(language)
    config = load_config()
    config["language"] = language
    save_config(config)
