# -*- coding: utf-8 -*-
"""Phan tich mot bang toa do - dung chung cho thuat toan 1 va bang dieu khien.

Chay duoc o luong nen: chi doc nguon (QgsFeatureSource) va dung
QgsCoordinateTransform, khong cham giao dien hay du an.
"""
from __future__ import annotations

from qgis.core import (QgsCoordinateTransform,
                       QgsCoordinateTransformContext, QgsPointXY)

from ..core import detect, vncrs
from . import crsreg
from . import report as R
from . import source as srcmod


class Analysis(object):
    """Ket qua phan tich."""

    def __init__(self, name, info, sample, guesses, csv=None):
        self.name, self.info, self.sample = name, info, sample
        self.guesses, self.csv = guesses, csv
        self.geo = next((g for g in guesses if g.mode == "geographic"), None)
        self.proj = next((g for g in guesses if g.mode == "projected"), None)
        self.qgis_rms = None
        self.back_check = []          # canh bao kiem tra nguoc
        self.report = None

    @property
    def chosen(self):
        """Cap cot nen dung: toa do met da giai/goi y duoc, khong thi kinh/vi do."""
        p = self.proj
        if p is not None and p.crs is not None and (
                p.source == "hint" or (p.best is not None and p.best.verdict == "ok")):
            return p
        if self.geo is not None:
            return self.geo
        return p

    @property
    def chosen_crs(self):
        """VnCrs cua cap cot da chon (None neu chua xac dinh)."""
        c = self.chosen
        if c is None:
            return None
        if c.mode == "geographic":
            return vncrs.VnCrs("geog", vncrs.DATUM_WGS84)
        return c.crs

    def column_values(self, index):
        from ..core.sniff import to_float
        dc = self.info.decimal_comma
        return [to_float(r[index], dc) if index < len(r) else None for r in self.sample]


def run(source, name, csv=None, max_rows=50000, is_canceled=None,
        transform_context=None, fields=None, total=None):
    info, sample = srcmod.profile(source, name, max_rows, is_canceled, csv, fields, total)
    guesses, _ = detect.guess(info, sample)
    a = Analysis(name, info, sample, guesses, csv)
    ctx = transform_context or QgsCoordinateTransformContext()
    p = a.proj
    if p is not None and p.solutions and a.geo is not None:
        a.qgis_rms = _qgis_rms(p.best.crs, a.column_values(a.geo.x_col.index)[:500],
                               a.column_values(a.geo.y_col.index)[:500],
                               a.column_values(p.x_col.index)[:500],
                               a.column_values(p.y_col.index)[:500], ctx)
    if p is not None and p.crs is not None:
        xs = [v for v in a.column_values(p.x_col.index) if v is not None]
        ys = [v for v in a.column_values(p.y_col.index) if v is not None]
        a.back_check = detect.validate_projected(p.crs, xs, ys)
    a.report = build_report(a)
    return a


def _qgis_rms(d, lons, lats, xs, ys, ctx):
    crs = crsreg.crs_for(d)
    xf = QgsCoordinateTransform(crsreg.wgs84(), crs, ctx)
    s, n = 0.0, 0
    for lon, lat, x, y in zip(lons, lats, xs, ys):
        if None in (lon, lat, x, y):
            continue
        try:
            q = xf.transform(QgsPointXY(lon, lat))
        except Exception:
            continue
        s += (q.x() - x) ** 2 + (q.y() - y) ** 2
        n += 1
    return (s / n) ** 0.5 if n else None


def build_report(a):
    info = a.info
    rep = R.Report(u"Phân tích bảng toạ độ", a.name)
    meta = [(u"Nguồn", R.esc(a.name)),
            (u"Số cột / dòng đã quét", u"%d / %s%s" % (
                len(info.header), R.num(info.n_rows),
                u" (chưa hết bảng)" if info.truncated else u""))]
    if a.csv is not None:
        meta.append((u"Bảng mã / phân cách", u"%s / %s%s" % (
            R.esc(srcmod.encoding_label(a.csv.encoding)), R.esc(a.csv.delimiter_label),
            u" · dấu phẩy thập phân" if a.csv.decimal_comma else u"")))
    rep.kv(meta)
    if info.n_replacement:
        rep.banner(u"<b>%d ô chứa ký tự lỗi (�).</b> Bảng mã đọc file có thể sai – hãy "
                   u"chọn lại bảng mã." % info.n_replacement, "bad")

    rep.h(u"Kết luận")
    chosen = a.chosen
    if chosen is None:
        rep.banner(u"<b>Không dò được cặp cột toạ độ.</b> Không cột nào có miền giá trị hợp "
                   u"lệ cho kinh/vĩ độ hay toạ độ mét. Hãy tự chọn cột X/Y.", "bad")
    else:
        kind = u"kinh/vĩ độ (độ)" if chosen.mode == "geographic" else u"toạ độ mét (phép chiếu)"
        crs_html = (u"WGS 84 kinh/vĩ độ (EPSG:4326)" if chosen.mode == "geographic"
                    else R.crs_cell(chosen.crs))
        rep.kv([
            (u"Cặp cột dùng", u"X = <code>%s</code> · Y = <code>%s</code> – %s"
             % (R.esc(chosen.x_col.name), R.esc(chosen.y_col.name), R.esc(kind))),
            (u"Hệ toạ độ nguồn", crs_html),
        ])
        rep.spacer()
        for level, note in chosen.notes:
            rep.banner(R.esc(note), level)
        other = a.geo if chosen is a.proj else a.proj
        if other is not None and other is not chosen:
            rep.p(u"Bảng còn có cặp %s <code>%s</code> / <code>%s</code>."
                  % (u"kinh/vĩ độ" if other.mode == "geographic" else u"toạ độ mét",
                     R.esc(other.x_col.name), R.esc(other.y_col.name)), muted=True)
        if a.proj is not None and a.proj is not chosen:
            for level, note in a.proj.notes:
                if level in ("bad", "warn"):
                    rep.banner(u"Cặp toạ độ mét <code>%s</code>/<code>%s</code>: %s"
                               % (R.esc(a.proj.x_col.name), R.esc(a.proj.y_col.name),
                                  R.esc(note)), level)

    p = a.proj
    if p is not None and p.solutions:
        sol = p.best
        rep.h(u"Xếp hạng phương án hệ toạ độ")
        rep.p(u"Chiếu kinh/vĩ độ trong bảng sang từng phương án rồi so với X/Y cũng trong "
              u"bảng (công thức độc lập, %d điểm)." % sol.n)
        R.add_solution_table(rep, p.solutions)
        if a.qgis_rms is not None:
            agree = abs(a.qgis_rms - sol.rms) < 0.001 or a.qgis_rms < 0.001
            rep.banner(u"QGIS tính lại phương án ★ bằng hệ toạ độ của plugin: sai số %s (%s)."
                       % (R.metres(a.qgis_rms), u"khớp công thức" if agree
                          else u"KHÁC công thức – hãy báo lỗi"), "ok" if agree else "bad")
        rep.spacer()
        R.trap_banner(rep)
    elif p is not None and p.hint is None and a.geo is None:
        rep.h(u"Kinh tuyến trục")
        rep.banner(u"Bảng chỉ có toạ độ mét, không có kinh/vĩ độ để đối chiếu, nên <b>không "
                   u"giải được kinh tuyến trục từ dữ liệu</b>. Chọn múi chiếu theo tỉnh "
                   u"(TT 973/2001) hoặc theo cấu hình máy đo.", "warn")

    if p is not None and p.crs is not None:
        rep.h(u"Kiểm tra ngược")
        if a.back_check:
            for w in a.back_check:
                rep.banner(R.esc(w), "bad")
        else:
            rep.banner(u"Chuyển ngược X/Y về kinh/vĩ độ: nằm trong Việt Nam và sát kinh tuyến "
                       u"trục. Hệ toạ độ nguồn hợp lý.", "ok")
        epsg = p.crs.epsg_equivalent
        if epsg and not p.crs.epsg_is_identical:
            rep.p(u"Mã EPSG cùng phép chiếu: EPSG:%d – quy ước 7 tham số khác, chênh khoảng "
                  u"0,75 m so với “%s”." % (epsg, R.esc(p.crs.name)), muted=True)

    rep.h(u"Hồ sơ từng cột")
    R.add_profile_table(rep, info)
    return rep


def summary_lines(a):
    """Vai dong ngan cho bang dieu khien: [(muc do, van ban)]."""
    out = []
    c = a.chosen
    if c is None:
        return [("bad", u"Không dò được cặp cột toạ độ – hãy tự chọn cột X/Y.")]
    kind = u"kinh/vĩ độ" if c.mode == "geographic" else u"toạ độ mét"
    out.append(("ok", u"X = %s · Y = %s (%s)" % (c.x_col.name, c.y_col.name, kind)))
    if c.mode == "geographic":
        out.append(("ok", u"Hệ nguồn: WGS 84 kinh/vĩ độ (EPSG:4326)"))
    elif c.crs is not None:
        if c.source == "solved":
            out.append(("ok", u"Hệ nguồn: %s – khớp %s (%d điểm)"
                        % (c.crs.short_label, R.metres(c.best.rms), c.best.n)))
        else:
            out.append(("warn", u"Hệ nguồn: %s – theo cột “%s”, chưa đối chiếu được bằng số"
                        % (c.crs.short_label, c.hint.column.name)))
    if a.proj is not None and a.proj is c and a.proj.solutions and len(a.proj.solutions) > 1:
        second = a.proj.solutions[1]
        if second.crs.lon0 == c.crs.lon0 and second.crs.datum != c.crs.datum:
            out.append(("warn", u"Cùng KTT nhưng %s thì lệch %s – đừng nhầm hai hệ."
                        % (vncrs.DATUM_SHORT[second.crs.datum], R.metres(second.rms))))
    if a.proj is not None and c is not a.proj:
        if a.proj.crs is None and a.proj.hint is None:
            out.append(("info", u"Bảng còn cặp toạ độ mét %s/%s – chưa rõ kinh tuyến trục."
                        % (a.proj.x_col.name, a.proj.y_col.name)))
        elif a.proj.best is not None and a.proj.best.verdict != "ok":
            out.append(("warn", u"Cặp toạ độ mét %s/%s không khớp phương án nào (%s)."
                        % (a.proj.x_col.name, a.proj.y_col.name,
                           R.metres(a.proj.best.rms))))
    for w in a.back_check:
        out.append(("bad", w))
    if a.info.n_replacement:
        out.append(("bad", u"%d ô chứa ký tự lỗi – bảng mã có thể sai." % a.info.n_replacement))
    return out

