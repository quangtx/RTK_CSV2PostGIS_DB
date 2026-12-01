# -*- coding: utf-8 -*-
"""Bao cao HTML hien NGAY TRONG QGIS.

Bao cao duoc dua vao nhat ky Processing (pushFormattedMessage) va vao the
"Báo cáo" cua bang dieu khien - ca hai la QTextBrowser, chi doc HTML4 + CSS2
(khong flexbox, khong border-radius, khong bien CSS). Nen o day dung bang va
mau dat thang inline. File .html ghi ra van mo duoc bang trinh duyet.
"""
from __future__ import annotations
import io, os

from ..core import vncrs

INK = "#1a1a1a"
MUTED = "#5b6670"
LINE = "#d7dde3"
BRAND = "#1b6ca8"
KINDS = {
    "ok": ("#e7f4ea", "#1b5e2b"),
    "warn": ("#fff4d6", "#7a5200"),
    "bad": ("#fdeaea", "#8c1d1d"),
    "info": ("#eef3f8", "#1f3b57"),
}
HEAD_BG = "#eef3f8"


def esc(text):
    return (u"" if text is None else u"%s" % text) \
        .replace(u"&", u"&amp;").replace(u"<", u"&lt;").replace(u">", u"&gt;")


def num(v, dec=4):
    if v is None:
        return u"—"
    if v == int(v) and abs(v) < 1e15:
        return u"{:,}".format(int(v)).replace(u",", u" ")
    return (u"%.*f" % (dec, v)).rstrip(u"0").rstrip(u".")


def metres(v):
    if v is None:
        return u"—"
    if v < 0.01:
        return u"%.4f m" % v
    if v < 1000:
        return u"%.3f m" % v
    return u"%.1f km" % (v / 1000.0)


class Report(object):
    """Gom cac khoi HTML lai roi ghi ra file / dua vao QGIS."""

    def __init__(self, title, subtitle=u""):
        self.title = title
        self.blocks = []
        self.plain = [title]
        self.head(title, subtitle)

    def head(self, title, subtitle):
        self.blocks.append(
            u'<table width="100%%" cellpadding="12" cellspacing="0" '
            u'bgcolor="%s"><tr><td>'
            u'<div style="color:#ffffff;font-size:15pt;font-weight:bold;">%s</div>'
            u'<div style="color:#cfe3f3;font-size:9.5pt;">%s</div>'
            u'</td></tr></table>' % (BRAND, esc(title), esc(subtitle)))

    def h(self, text):
        self.plain.append(u"")
        self.plain.append(u"== %s ==" % text)
        self.blocks.append(
            u'<div style="color:%s;font-size:11.5pt;font-weight:bold;'
            u'margin-top:14px;margin-bottom:5px;">%s</div>' % (INK, esc(text)))

    def p(self, html, muted=False):
        self.blocks.append(
            u'<div style="color:%s;font-size:9.5pt;margin-bottom:4px;">%s</div>'
            % (MUTED if muted else INK, html))

    def banner(self, html, kind="ok", plain=None):
        bg, ink = KINDS[kind]
        self.plain.append(u"%s %s" % ({"ok": u"✔", "warn": u"⚠", "bad": u"✖",
                                        "info": u"·"}[kind], plain or _strip(html)))
        self.blocks.append(
            u'<table width="100%%" cellpadding="8" cellspacing="0" bgcolor="%s">'
            u'<tr><td style="color:%s;font-size:10pt;">%s</td></tr></table>'
            u'<div style="font-size:3pt;">&nbsp;</div>' % (bg, ink, html))

    def kv(self, pairs):
        rows = []
        for k, v in pairs:
            self.plain.append(u"%s: %s" % (k, _strip(v)))
            rows.append(
                u'<tr><td width="32%%" valign="top" style="color:%s;padding:3px 8px;">%s</td>'
                u'<td style="color:%s;font-weight:bold;padding:3px 8px;">%s</td></tr>'
                % (MUTED, esc(k), INK, v))
        self.blocks.append(
            u'<table width="100%%" cellpadding="0" cellspacing="0" '
            u'style="font-size:9.5pt;">%s</table>' % u"".join(rows))

    def table(self, headers, rows, aligns=None):
        aligns = aligns or [u"left"] * len(headers)
        th = u"".join(
            u'<th bgcolor="%s" align="%s" style="color:%s;padding:5px 7px;'
            u'border-bottom:1px solid %s;font-size:9pt;">%s</th>'
            % (HEAD_BG, a, INK, LINE, esc(h)) for h, a in zip(headers, aligns))
        body = []
        for i, row in enumerate(rows):
            bg = u"#ffffff" if i % 2 == 0 else u"#f7f9fb"
            tds = u"".join(
                u'<td bgcolor="%s" align="%s" valign="top" style="color:%s;'
                u'padding:4px 7px;border-bottom:1px solid %s;font-size:9pt;">%s</td>'
                % (bg, a, INK, LINE, c) for c, a in zip(row, aligns))
            body.append(u"<tr>%s</tr>" % tds)
            self.plain.append(u"  " + u" | ".join(_strip(c) for c in row))
        self.blocks.append(
            u'<table width="100%%" cellpadding="0" cellspacing="0" '
            u'style="border:1px solid %s;"><tr>%s</tr>%s</table>'
            % (LINE, th, u"".join(body)))

    def spacer(self):
        self.blocks.append(u'<div style="font-size:5pt;">&nbsp;</div>')

    # ---------------------------------------------------------------- xuat
    def body(self):
        return u"".join(self.blocks)

    def html(self):
        return (u'<html><head><meta charset="utf-8"><title>%s</title></head>'
                u'<body style="font-family:Segoe UI,DejaVu Sans,Arial,sans-serif;'
                u'background-color:#ffffff;color:%s;margin:0;padding:10px;">'
                u'%s</body></html>' % (esc(self.title), INK, self.body()))

    def text(self):
        return u"\n".join(self.plain)

    def write(self, path):
        if not path:
            return None
        folder = os.path.dirname(os.path.abspath(path))
        if folder and not os.path.isdir(folder):
            os.makedirs(folder)
        with io.open(path, "w", encoding="utf-8") as f:
            f.write(self.html())
        return path


def _strip(html):
    import re
    text = re.sub(r"<br\s*/?>", u" ", u"%s" % html)
    text = re.sub(r"<[^>]+>", u"", text)
    return text.replace(u"&nbsp;", u" ").replace(u"&amp;", u"&") \
        .replace(u"&lt;", u"<").replace(u"&gt;", u">").replace(u"&quot;", u'"')


# ------------------------------------------------------- khoi dung chung
def add_profile_table(rep, info):
    from ..core.sniff import TYPE_LABELS
    rows = []
    for p in info.profiles:
        empty = u"—"
        if p.n_total:
            pct = 100.0 * p.n_empty / p.n_total
            empty = u"%d (%.0f%%)" % (p.n_empty, pct)
            if pct >= 50:
                empty = u'<span style="color:%s;font-weight:bold;">%s</span>' \
                        % (KINDS["bad"][1], empty)
        rng = u"—"
        if p.is_numeric and p.vmin is not None:
            rng = u"%s … %s" % (num(p.vmin), num(p.vmax))
        kind = TYPE_LABELS.get(p.dtype, p.dtype)
        if p.n_leading_zero:
            kind += u" (có số 0 đứng đầu)"
        rows.append([
            u'<span style="color:%s;">%d</span>' % (MUTED, p.index),
            u"<b>%s</b>" % esc(p.name), esc(kind), rng, empty,
            esc(u" · ".join(p.samples[:3])),
        ])
    rep.table([u"#", u"Tên cột", u"Kiểu", u"Miền giá trị", u"Ô trống", u"Giá trị mẫu"],
              rows, [u"right", u"left", u"left", u"right", u"right", u"left"])


def add_solution_table(rep, solutions, limit=8):
    rows = []
    for i, s in enumerate(solutions[:limit]):
        mark = u""
        if i == 0:
            mark = u'<span style="color:%s;font-weight:bold;">★</span> ' % KINDS["ok"][1]
        epsg = s.crs.epsg_equivalent
        ref = u"—"
        if epsg:
            ref = u"EPSG:%d%s" % (epsg, u"" if s.crs.epsg_is_identical else u" *")
        rows.append([mark + esc(s.crs.short_label), metres(s.rms), metres(s.centered),
                     u"%.3f / %.3f" % (s.dx, s.dy), ref])
    rep.table([u"Phương án", u"Sai số so với X/Y", u"Sai số sau khi trừ lệch đều",
               u"Lệch đều dX / dY (m)", u"Mã EPSG cùng phép chiếu"],
              rows, [u"left", u"right", u"right", u"right", u"left"])
    rep.p(u"<i>Sai số so với X/Y</i> ≈ 0: phương án tái lập đúng toạ độ trong bảng. "
          u"Cột này lớn mà <i>sai số sau khi trừ lệch đều</i> ≈ 0: đúng kinh tuyến/múi "
          u"nhưng sai datum hoặc sai false easting/northing. "
          u"* Mã EPSG VN-2000 dùng quy ước 7 tham số khác (chênh ~0,75 m).", muted=True)


def trap_banner(rep):
    rep.banner(
        u"<b>Cái bẫy 190–230 m.</b> Ở Việt Nam có hai thứ đều bị gọi là "
        u"&quot;VN-2000&quot;: <b>VN-2000 quốc gia</b> (7 tham số dịch datum, dùng cho hồ "
        u"sơ địa chính) và <b>WGS 84 TM</b> (chiếu thẳng trên WGS84, không dịch datum – "
        u"phần lớn máy RTK cầm tay xuất kiểu này). Hai hệ lệch nhau 190–230 m; chọn nhầm "
        u"thì bản đồ vẫn &quot;trông có vẻ đúng&quot;.", "warn",
        plain=u"Cái bẫy 190–230 m: VN-2000 quốc gia khác WGS 84 TM (máy RTK).")


def crs_cell(d):
    if d is None:
        return u"<i>chưa xác định</i>"
    text = u"%s" % esc(d.label)
    hint = d.hint
    if hint:
        text += u'<br><span style="color:%s;font-weight:normal;">Tỉnh dùng KTT %s '\
                u'(TT 973/2001): %s</span>' % (MUTED, vncrs.fmt_meridian(d.lon0), esc(hint))
    return text
