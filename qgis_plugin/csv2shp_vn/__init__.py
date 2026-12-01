# -*- coding: utf-8 -*-
"""Diem vao plugin QGIS."""


def classFactory(iface):
    from .plugin import Csv2ShpPlugin
    return Csv2ShpPlugin(iface)
