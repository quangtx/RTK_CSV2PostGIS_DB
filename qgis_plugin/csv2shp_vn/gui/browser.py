# -*- coding: utf-8 -*-
"""Chuot phai tren file CSV trong bang Browser cua QGIS."""
from __future__ import annotations
import os

from qgis.gui import QgsDataItemGuiProvider
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction

from ..qgisutil import source as srcmod

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class CsvBrowserProvider(QgsDataItemGuiProvider):

    def __init__(self, plugin):
        super().__init__()
        self.plugin = plugin

    def name(self):
        return "csv2shp_vn"

    def populateContextMenu(self, item, menu, selectedItems, context):
        path = None
        for getter in ("uri", "path"):
            fn = getattr(item, getter, None)
            if fn is None:
                continue
            try:
                path = srcmod.csv_path_of(fn())
            except Exception:
                path = None
            if path:
                break
        if not path:
            return
        act = QAction(QIcon(os.path.join(HERE, "icon.png")),
                      u"Mở bằng CSV toạ độ Việt Nam", menu)
        act.triggered.connect(lambda _=False, p=path: self.plugin.show_dock(csv_path=p))
        menu.addAction(act)
