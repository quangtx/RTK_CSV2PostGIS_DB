# -*- coding: utf-8 -*-
"""Do cot toa do va giai he toa do nguon tu chinh du lieu.

Nguyen tac: MIEN GIA TRI thang TEN COT. Du lieu that hay co cot ten "lat"
nhung lai chua northing (file RTK_HP.csv: lat1 = 2 334 464, lon1 = 472 702).
Ten cot chi dung de pha the hoa.

Giai kinh tuyen truc: khi bang co CA kinh/vi do LAN X/Y, chieu kinh/vi do sang
tung phuong an (kinh tuyen x mui 3/6 do x 2 kieu datum) roi so voi X/Y trong
bang. Tinh bang core/geodesy.py (nhanh, doc lap PROJ); phuong an thang cuoc van
duoc QGIS tinh lai o lop tren truoc khi dung.
"""
from __future__ import annotations
import math, re

from . import vncrs
from .sniff import to_float

ROLE_LAT, ROLE_LON = "lat", "lon"
ROLE_N, ROLE_E = "northing", "easting"

ROLE_LABELS = {
    ROLE_LAT: u"Vĩ độ (lat)", ROLE_LON: u"Kinh độ (lon)",
    ROLE_N: u"Toạ độ Y / Northing", ROLE_E: u"Toạ độ X / Easting",
}

# Mien gia tri: (min tuyet doi, max tuyet doi, min "dep", max "dep")
# Khoang "dep" = pham vi Viet Nam, trung thi cong diem.
RANGES = {
    ROLE_LAT: (-90.0, 90.0, 8.0, 24.0),
    ROLE_LON: (-180.0, 180.0, 102.0, 118.0),
    ROLE_N: (0.0, 10000000.0, 800000.0, 2800000.0),
    ROLE_E: (0.0, 1000000.0, 100000.0, 900000.0),
}

NAME_PATTERNS = {
    ROLE_LAT: [r"^lat", r"vi_?do", r"vido", r"latitude", r"^b$", r"^phi$"],
    ROLE_LON: [r"^lon", r"^lng", r"kinh_?do", r"^kinh", r"longitude", r"^l$"],
    ROLE_N: [r"north", r"^n$", r"^y$", r"_y$", r"toa_?do_?y", r"^y[_ ]?vn"],
    ROLE_E: [r"east", r"^e$", r"^x$", r"_x$", r"toa_?do_?x", r"^x[_ ]?vn"],
}
# Luu y: trac dia Viet Nam goi X la huong Bac. Ten cot chi cong diem nho; mien
# gia tri (northing ~2 trieu, easting ~500 nghin) moi quyet dinh, va cap cot
# bi dao se duoc sua o guess().

GOOD_FIT = 0.05        # m: sai so khop coi la "tai lap dung"


def _fold(name):
    import unicodedata
    n = unicodedata.normalize("NFD", u"%s" % name)
    n = u"".join(c for c in n if unicodedata.category(c) != "Mn")
    return n.replace(u"đ", u"d").replace(u"Đ", u"D").strip().lower().replace(u" ", u"_")


def _name_bonus(name, role):
    n = _fold(name)
    for pat in NAME_PATTERNS[role]:
        if re.search(pat, n):
            return 0.6
    return 0.0


def _range_score(profile, role):
    """0 = khong the la vai tro nay. Cang cao cang kha di."""
    if not profile.is_numeric or profile.vmin is None:
        return 0.0
    lo, hi, glo, ghi = RANGES[role]
    if profile.vmin < lo or profile.vmax > hi:
        return 0.0                         # veto cung
    if role in (ROLE_N, ROLE_E) and profile.vmax < 1000.0:
        return 0.0                         # kinh/vi do, so thu tu... khong phai met
    s = 1.0
    if glo <= profile.vmin and profile.vmax <= ghi:
        s += 1.5                           # nam tron pham vi Viet Nam
    # Toa do phai co bien thien; cot hang so gan nhu chac chan khong phai toa do
    if profile.vmax - profile.vmin < 1e-12:
        s *= 0.05
    # Lat/lon that thuong co nhieu chu so thap phan
    if role in (ROLE_LAT, ROLE_LON) and profile.max_decimals >= 5:
        s += 0.3
    # Cot rong qua nua thi kem tin cay
    if profile.n_total and profile.n_empty * 2 > profile.n_total:
        s *= 0.3
    return s


def score_column(profile, role):
    r = _range_score(profile, role)
    return 0.0 if r == 0.0 else r * (1.0 + _name_bonus(profile.name, role))


def rank_roles(info):
    """{role: [(diem, ColumnProfile), ...] giam dan}."""
    out = {}
    for role in (ROLE_LAT, ROLE_LON, ROLE_N, ROLE_E):
        cand = [(score_column(p, role), p) for p in info.profiles]
        cand = [(s, p) for s, p in cand if s > 0]
        cand.sort(key=lambda t: (-t[0], t[1].index))
        out[role] = cand
    return out


class Solution(object):
    """Mot phuong an he toa do va do khop cua no."""

    __slots__ = ("crs", "rms", "centered", "dx", "dy", "n")

    def __init__(self, crs, rms, centered, dx, dy, n):
        self.crs, self.rms, self.centered = crs, rms, centered
        self.dx, self.dy, self.n = dx, dy, n

    @property
    def verdict(self):
        if self.rms < GOOD_FIT:
            return "ok"
        if self.centered < GOOD_FIT:
            return "shifted"
        return "bad"

    # tuong thich kieu tuple cua ban cu: (total, centered, dx, dy, spec)
    def __iter__(self):
        return iter((self.rms, self.centered, self.dx, self.dy, self.crs))


class Guess(object):
    """Ket qua do: cap cot + he toa do de xuat + do tin cay + ghi chu."""

    def __init__(self, mode, x_col, y_col, crs=None, confidence=0.0, notes=None):
        self.mode = mode                # 'geographic' | 'projected'
        self.x_col, self.y_col = x_col, y_col     # ColumnProfile
        self.crs, self.confidence = crs, confidence
        self.notes = notes or []        # [(muc do 'ok'|'warn'|'bad'|'info', van ban)]
        self.solutions = None           # [Solution] khi da giai
        self.hint = None                # CrsHint tu cot may ghi
        self.source = None              # 'solved' | 'hint' | 'fixed' | None

    @property
    def best(self):
        return self.solutions[0] if self.solutions else None

    def note(self, level, text):
        self.notes.append((level, text))

    def __repr__(self):
        return "<Guess %s x=%s y=%s %s>" % (
            self.mode, self.x_col.name, self.y_col.name,
            self.crs.key if self.crs is not None else "?")


class CrsHint(object):
    """He toa do do may ghi trong mot cot (vi du cot 'wgs' = WGS84:107.75:3)."""

    def __init__(self, crs, column, value):
        self.crs, self.column, self.value = crs, column, value


def find_crs_hint(info):
    for p in info.profiles:
        if p.dtype != "str":
            continue
        value = p.dominant_value(0.9)
        crs = vncrs.parse_key(value) if value else None
        if crs is not None:
            return CrsHint(crs, p, value)
    return None


def _best_pair(ranked, role_x, role_y):
    xs, ys = ranked[role_x], ranked[role_y]
    if not xs or not ys:
        return None
    for sx, px in xs:
        for sy, py in ys:
            if px.index != py.index:
                return (sx + sy, px, py)
    return None


def _evaluate(crs, lons, lats, xs, ys):
    dxs, dys = [], []
    for lon, lat, x, y in zip(lons, lats, xs, ys):
        px, py = crs.forward(lon, lat)
        dxs.append(px - x)
        dys.append(py - y)
    n = float(len(dxs))
    mdx, mdy = sum(dxs) / n, sum(dys) / n
    total = math.sqrt(sum(d * d + e * e for d, e in zip(dxs, dys)) / n)
    centered = math.sqrt(sum((d - mdx) ** 2 + (e - mdy) ** 2
                             for d, e in zip(dxs, dys)) / n)
    return Solution(crs, total, centered, mdx, mdy, len(dxs))


def _thin(values, k):
    values = list(values)
    if len(values) <= k:
        return values
    step = len(values) / float(k)
    return [values[int(i * step)] for i in range(k)]


def solve_meridian(lons, lats, xs, ys, zones=(3, 6),
                   datums=(vncrs.DATUM_WGS84, vncrs.DATUM_VN2000),
                   meridians=None, coarse=60, keep=8):
    """Xep hang cac phuong an he toa do theo do khop voi X/Y trong bang.

    Hai buoc: loc tho tren `coarse` diem, roi tinh lai `keep` phuong an dau tren
    toan bo mau. Tra ve list Solution tang dan theo rms (sai so that so voi X/Y).

      rms       sai so so voi X/Y trong bang -> dung de xep hang
      centered  sai so SAU KHI tru lech deu

    Tren mot khu do nho, sai datum hay sai false easting chi lam du lieu dich
    deu mot doan: rms lon ma centered ~ 0 => dung kinh tuyen/mui, lech goc.
    """
    quads = [(a, b, c, d) for a, b, c, d in zip(lons, lats, xs, ys)
             if None not in (a, b, c, d)]
    if len(quads) < 3:
        return []
    lons, lats, xs, ys = zip(*quads)
    small = list(zip(*_thin(quads, coarse)))
    first = []
    for crs in vncrs.solver_candidates(zones, datums, meridians):
        try:
            first.append(_evaluate(crs, *small))
        except (ValueError, OverflowError, ZeroDivisionError):
            continue
    first.sort(key=lambda s: s.rms)
    head = []
    for s in first[:keep]:
        try:
            head.append(_evaluate(s.crs, lons, lats, xs, ys))
        except (ValueError, OverflowError, ZeroDivisionError):
            continue
    head.sort(key=lambda s: s.rms)
    return head + first[keep:]


def check_lonlat(lons, lats, lon0=None, zone=None):
    """Canh bao khi kinh/vi do (sau khi chuyen nguoc) khong hop ly cho Viet Nam."""
    warns = []
    lons = [v for v in lons if v is not None and v == v and abs(v) < 1e30]
    lats = [v for v in lats if v is not None and v == v and abs(v) < 1e30]
    if not lons or not lats:
        return [u"Chuyển ngược thất bại – hệ toạ độ gần như chắc chắn sai."]
    if not (102.0 <= min(lons) and max(lons) <= 118.0):
        warns.append(u"Kinh độ sau khi chuyển ngược = %.4f…%.4f, ngoài Việt Nam "
                     u"(102–118°) → sai kinh tuyến trục hoặc đảo cột X/Y?"
                     % (min(lons), max(lons)))
    if not (8.0 <= min(lats) and max(lats) <= 24.0):
        warns.append(u"Vĩ độ sau khi chuyển ngược = %.4f…%.4f, ngoài Việt Nam (8–24°)."
                     % (min(lats), max(lats)))
    if lon0 is not None and zone:
        half = zone / 2.0 + 0.5
        off = max(abs(min(lons) - lon0), abs(max(lons) - lon0))
        if off > half:
            warns.append(u"Dữ liệu cách kinh tuyến trục %.2f° (múi %d° chỉ phủ ±%.1f°) "
                         u"→ biến dạng lớn, nhiều khả năng nhầm múi hoặc kinh tuyến."
                         % (off, zone, half))
    return warns


def validate_projected(crs, xs, ys, max_check=300):
    """Kiem tra nguoc bang cong thuc: X/Y voi he VN nay co roi vao Viet Nam khong."""
    if crs.is_geographic:
        return check_lonlat(_thin(xs, max_check), _thin(ys, max_check))
    lons, lats = [], []
    for x, y in zip(_thin(xs, max_check), _thin(ys, max_check)):
        try:
            lon, lat = crs.inverse(x, y)
        except (ValueError, OverflowError):
            continue
        lons.append(lon)
        lats.append(lat)
    return check_lonlat(lons, lats, crs.lon0, crs.zone)


def _column_values(sample, index, decimal_comma=False):
    return [to_float(r[index], decimal_comma) if index < len(r) else None for r in sample]


def guess(info, sample=None):
    """De xuat cap cot + he toa do. sample: cac dong da doc (list chuoi)."""
    ranked = rank_roles(info)
    geo = _best_pair(ranked, ROLE_LON, ROLE_LAT)
    if geo:
        taken = {geo[1].index, geo[2].index}
        ranked[ROLE_E] = [c for c in ranked[ROLE_E] if c[1].index not in taken]
        ranked[ROLE_N] = [c for c in ranked[ROLE_N] if c[1].index not in taken]
    proj = _best_pair(ranked, ROLE_E, ROLE_N)
    hint = find_crs_hint(info)

    # Trong pham vi VN, northing luon lon hon easting -> sua neu bi dao
    if proj:
        s, pe, pn = proj
        if pe.vmin is not None and pn.vmin is not None and pe.vmin > pn.vmin:
            proj = (s, pn, pe)

    guesses = []
    if geo:
        s, plon, plat = geo
        g = Guess("geographic", plon, plat, None, s)
        g.source = "fixed"
        if not (102.0 <= (plon.vmin or 0) and (plon.vmax or 0) <= 118.0):
            g.note("warn", u"Kinh độ nằm ngoài phạm vi Việt Nam (102–118°).")
        guesses.append(g)
    if proj:
        s, pe, pn = proj
        g = Guess("projected", pe, pn, None, s)
        g.hint = hint
        guesses.append(g)

    pg = next((g for g in guesses if g.mode == "projected"), None)
    solved = False
    if geo and pg is not None and sample:
        _, plon, plat = geo
        dc = info.decimal_comma
        res = solve_meridian(_column_values(sample, plon.index, dc),
                             _column_values(sample, plat.index, dc),
                             _column_values(sample, pg.x_col.index, dc),
                             _column_values(sample, pg.y_col.index, dc))
        if res:
            solved = True
            best = res[0]
            pg.solutions = res
            pg.crs = best.crs
            pg.source = "solved"
            pg.note("info", u"Tự dò từ dữ liệu: %s" % best.crs.label)
            pg.note("info", u"Sai số khớp so với X/Y trong bảng = %.4f m (%d điểm)"
                    % (best.rms, best.n))
            if best.verdict == "ok":
                pg.confidence += 10.0
                pg.note("ok", u"Khớp rất tốt – kết luận đáng tin cậy.")
            elif best.verdict == "shifted":
                pg.note("bad", u"Đúng kinh tuyến/múi nhưng gốc toạ độ lệch đều "
                               u"dX = %.3f m, dY = %.3f m → sai datum hoặc sai false "
                               u"easting/northing." % (best.dx, best.dy))
            else:
                pg.note("bad", u"Chưa phương án nào khớp tốt (sai số phân tán %.3f m) – "
                               u"hãy kiểm tra thủ công." % best.centered)
            if hint is not None:
                if hint.crs == best.crs:
                    pg.note("ok", u"Trùng với cột “%s” do máy ghi (%s)."
                            % (hint.column.name, hint.value))
                else:
                    pg.note("warn", u"Cột “%s” ghi %s, nhưng dữ liệu khớp với %s hơn."
                            % (hint.column.name, hint.value, best.crs.short_label))
    if pg is not None and not solved:
        if hint is not None:
            pg.crs = hint.crs
            pg.source = "hint"
            pg.note("info", u"Theo cột “%s” do máy ghi: %s → %s"
                    % (hint.column.name, hint.value, hint.crs.label))
            dc = info.decimal_comma
            xs = [v for v in _column_values(sample or [], pg.x_col.index, dc) if v is not None]
            ys = [v for v in _column_values(sample or [], pg.y_col.index, dc) if v is not None]
            warns = validate_projected(hint.crs, xs, ys) if xs else []
            for w in warns:
                pg.note("bad", w)
            if not warns:
                pg.note("warn", u"Không có kinh/vĩ độ để đối chiếu nên chưa xác nhận "
                                u"được bằng số – chỉ kiểm tra được dữ liệu nằm trong "
                                u"Việt Nam và sát kinh tuyến trục.")
        else:
            pg.note("warn", u"Toạ độ mét nhưng bảng không có kinh/vĩ độ để đối chiếu – "
                            u"cần chọn kinh tuyến trục theo tỉnh.")

    guesses.sort(key=lambda g: -g.confidence)
    return guesses, ranked

