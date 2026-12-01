# -*- coding: utf-8 -*-
"""Menu chon nhanh he toa do Viet Nam, gan canh QgsProjectionSelectionWidget.

Hop chon he toa do cua QGIS da co san cac he nay (plugin dang ky vao danh
sach he nguoi dung). Menu nay chi rut ngan thao tac: chon ho he -> kinh tuyen
truc (kem ten tinh), hoac chon thang theo ten tinh.
"""
from __future__ import annotations

from qgis.core import QgsCoordinateReferenceSystem
from qgis.PyQt.QtWidgets import QMenu, QToolButton

from ..core import schema, vncrs
from ..qgisutil import crsreg


def _add_meridians(menu, datum, zone, meridians, pick):
    for lon0 in meridians:
        d = vncrs.tm(datum, lon0, zone)
        text = u"%s  (%s)" % (vncrs.fmt_meridian(lon0), vncrs._num(lon0))
        hint = d.hint
        if hint:
            short = hint if len(hint) <= 48 else hint[:46].rsplit(u",", 1)[0] + u", …"
            text += u" – " + short
        act = menu.addAction(text)
        act.setToolTip(hint or d.name)
        act.triggered.connect(lambda _=False, dd=d: pick(dd))


def build_menu(parent, pick_def, pick_crs):
    """pick_def(VnCrs), pick_crs(QgsCoordinateReferenceSystem)."""
    menu = QMenu(parent)
    menu.setToolTipsVisible(True)

    m = menu.addMenu(u"VN-2000 (QĐ05/2007) – múi 3°")
    _add_meridians(m, vncrs.DATUM_VN2000, 3, vncrs.TM3_MERIDIANS, pick_def)
    m = menu.addMenu(u"VN-2000 (QĐ05/2007) – múi 6°")
    _add_meridians(m, vncrs.DATUM_VN2000, 6, vncrs.TM6_MERIDIANS, pick_def)
    m = menu.addMenu(u"WGS 84 TM (máy RTK) – múi 3°")
    _add_meridians(m, vncrs.DATUM_WGS84, 3, vncrs.TM3_MERIDIANS, pick_def)
    m = menu.addMenu(u"WGS 84 / UTM (múi 6°)")
    for code, text in ((32648, u"UTM 48N – kinh tuyến 105°"),
                       (32649, u"UTM 49N – kinh tuyến 111°"),
                       (32650, u"UTM 50N – kinh tuyến 117°")):
        act = m.addAction(u"%s  (EPSG:%d)" % (text, code))
        act.triggered.connect(lambda _=False, c=code: pick_crs(
            QgsCoordinateReferenceSystem("EPSG:%d" % c)))

    prov = menu.addMenu(u"VN-2000 theo tỉnh (TT 973/2001)")
    pairs = []
    for lon0, names in vncrs.PROVINCES.items():
        for name in names.split(u","):
            name = name.strip()
            if name:
                pairs.append((name, lon0))
    pairs.sort(key=lambda p: schema.ascii_fold(p[0]).lower())
    for name, lon0 in pairs:
        act = prov.addAction(u"%s – KTT %s" % (name, vncrs.fmt_meridian(lon0)))
        act.triggered.connect(lambda _=False, l0=lon0: pick_def(
            vncrs.tm(vncrs.DATUM_VN2000, l0, 3)))
    prov.addSeparator()
    note = prov.addAction(u"Địa giới trước sắp xếp 2025 – chỉ là gợi ý")
    note.setEnabled(False)

    menu.addSeparator()
    act = menu.addAction(u"WGS 84 kinh/vĩ độ (EPSG:4326)")
    act.triggered.connect(lambda: pick_crs(QgsCoordinateReferenceSystem("EPSG:4326")))
    act = menu.addAction(u"VN-2000 kinh/vĩ độ (QĐ05/2007)")
    act.triggered.connect(lambda: pick_def(vncrs.VnCrs("geog", vncrs.DATUM_VN2000)))
    return menu


def attach(proj_widget, parent=None):
    """Nut 'VN' mo menu; chon xong thi dat vao QgsProjectionSelectionWidget."""
    btn = QToolButton(parent)
    btn.setText(u"VN")
    btn.setToolTip(u"Chọn nhanh hệ toạ độ Việt Nam (theo kinh tuyến trục hoặc theo tỉnh)")
    btn.setPopupMode(QToolButton.InstantPopup)

    def pick_def(d):
        proj_widget.setCrs(crsreg.ensure(d))

    def pick_crs(crs):
        proj_widget.setCrs(crs)

    btn.setMenu(build_menu(btn, pick_def, pick_crs))
    return btn
