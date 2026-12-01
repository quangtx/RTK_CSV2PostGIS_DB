# -*- coding: utf-8 -*-
"""Nha cung cap thuat toan cho Processing Toolbox."""
from __future__ import annotations
import os

from qgis.core import QgsProcessingProvider
from qgis.PyQt.QtGui import QIcon

from .algs import ALGORITHMS


class Csv2ShpProvider(QgsProcessingProvider):

    def __init__(self):
        super().__init__()
        self._algs = []

    def loadAlgorithms(self):
        # Giu tham chieu Python: neu doi tuong Python bi thu gom, QGIS goi
        # createInstance() se nhan None ("Exception: unknown").
        self._algs = [cls() for cls in ALGORITHMS]
        for alg in self._algs:
            self.addAlgorithm(alg)

    def id(self):
        return "csv2shp_vn"

    def name(self):
        return u"CSV toạ độ Việt Nam"

    def longName(self):
        return u"CSV toạ độ Việt Nam (VN-2000 / WGS 84 TM)"

    def icon(self):
        path = os.path.join(os.path.dirname(__file__), "icon.png")
        if os.path.exists(path):
            return QIcon(path)
        return QgsProcessingProvider.icon(self)

    def svgIconPath(self):
        return ""

    def supportsNonFileBasedOutput(self):
        """Cho phep ghi thang vao GeoPackage, PostGIS, lop tam trong bo nho."""
        return True
