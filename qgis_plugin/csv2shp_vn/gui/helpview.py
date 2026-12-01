# -*- coding: utf-8 -*-
"""Huong dan su dung, mo ngay trong QGIS (khong can trinh duyet)."""
from __future__ import annotations
import os

from qgis.PyQt.QtCore import QUrl
from qgis.PyQt.QtWidgets import QDialog, QDialogButtonBox, QTextBrowser, QVBoxLayout

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HELP = os.path.join(HERE, "help", "huong_dan.html")


class HelpDialog(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(u"CSV toạ độ Việt Nam – Hướng dẫn")
        self.resize(820, 760)
        lay = QVBoxLayout(self)
        self.view = QTextBrowser()
        self.view.setOpenExternalLinks(True)
        self.view.setSearchPaths([os.path.dirname(HELP)])
        if os.path.exists(HELP):
            self.view.setSource(QUrl.fromLocalFile(HELP))
        else:
            self.view.setHtml(u"<p>Không tìm thấy file hướng dẫn %s.</p>" % HELP)
        lay.addWidget(self.view)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.close)
        lay.addWidget(buttons)


def show_help(parent=None):
    dlg = HelpDialog(parent)
    dlg.show()
    return dlg
