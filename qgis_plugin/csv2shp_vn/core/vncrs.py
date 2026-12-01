# -*- coding: utf-8 -*-
"""Danh muc he toa do Viet Nam ma plugin dang ky vao QGIS.

Hai "ho" hay bi nham trong san xuat:

  VN-2000 (QD05)  VN-2000 quoc gia: TM tren ellipsoid WGS84 CO 7 tham so dich
                  datum sang WGS84 (Quyet dinh 05/2007/QD-BTNMT). Dung cho ho so
                  dia chinh. Tham so viet theo quy uoc +towgs84 (position vector)
                  - dang cong dong GIS Viet Nam va ban 2.x cua cong cu dung.
  WGS 84 TM       TM dat thang tren WGS84, KHONG dich datum. Phan lon may
                  RTK/GNSS cam tay xuat kieu nay (cot "wgs" ghi WGS84:107.75:3).

Hai ho lech nhau 190-230 m. EPSG cung co cac ma VN-2000 (5896-5899, 9205-9218,
3405-3406) nhung ghi CUNG bo so theo quy uoc coordinate frame (EPSG:6960), nen
lech ho "QD05" khoang 0,75 m. Plugin giu quy uoc cu de ket qua khong doi; ma EPSG
tuong ung chi dung de tham chieu.

Module nay khong import qgis.*; phan dung doi tuong CRS cua QGIS nam o
qgisutil/crsreg.py.
"""
from __future__ import annotations
import re

from . import geodesy

DATUM_VN2000 = "VN2000"
DATUM_WGS84 = "WGS84"

# VN-2000 -> WGS84, QD 05/2007/QD-BTNMT, quy uoc +towgs84 (position vector)
TOWGS84_VN2000 = (-191.90441429, -39.30318279, -111.45032835,
                  -0.00928836, 0.01975479, -0.00427372, 0.252906278)
HELMERT_VN2000 = geodesy.Helmert(*TOWGS84_VN2000)

ZONE_K = {3: 0.9999, 6: 0.9996}
FALSE_EASTING = 500000.0

DATUM_LABELS = {
    DATUM_VN2000: u"VN-2000 quốc gia (7 tham số QĐ 05/2007)",
    DATUM_WGS84: u"WGS 84 TM – không dịch datum (kiểu máy RTK)",
}
DATUM_SHORT = {DATUM_VN2000: u"VN-2000", DATUM_WGS84: u"WGS 84 TM"}

# Kinh tuyen truc theo tinh - Bang 4, Thong tu 973/2001/TT-TCDC (dia gioi nam
# 2001; Dien Bien, Dak Nong, Hau Giang tach nam 2004 giu KTT cua tinh goc).
# Da doi chieu voi pham vi su dung cua EPSG 9205-9218, 5899. Dia gioi sau sap
# xep nam 2025 co the khac: day chi la GOI Y, plugin khong tu ap dung.
PROVINCES = {
    103.00: u"Lai Châu, Điện Biên",
    104.00: u"Sơn La",
    104.50: u"Kiên Giang, Cà Mau",
    104.75: u"Lào Cai, Yên Bái, Nghệ An, Phú Thọ, An Giang",
    105.00: (u"Hà Nội, Hà Tây, Vĩnh Phúc, Hà Nam, Ninh Bình, Thanh Hoá, "
             u"Đồng Tháp, Cần Thơ, Hậu Giang, Bạc Liêu"),
    105.50: (u"Hà Giang, Bắc Ninh, Hải Dương, Hưng Yên, Thái Bình, Nam Định, "
             u"Hà Tĩnh, Tây Ninh, Vĩnh Long, Trà Vinh, Sóc Trăng"),
    105.75: (u"Hải Phòng, TP. Hồ Chí Minh, Cao Bằng, Long An, Tiền Giang, "
             u"Bến Tre, Bình Dương"),
    106.00: u"Tuyên Quang, Hoà Bình, Quảng Bình",
    106.25: u"Quảng Trị, Bình Phước",
    106.50: u"Bắc Kạn, Thái Nguyên",
    107.00: u"Bắc Giang, Thừa Thiên Huế",
    107.25: u"Lạng Sơn",
    107.50: u"Kon Tum",
    107.75: (u"Quảng Ninh, Đà Nẵng, Quảng Nam, Đồng Nai, Bà Rịa – Vũng Tàu, "
             u"Lâm Đồng"),
    108.00: u"Quảng Ngãi",
    108.25: u"Bình Định, Khánh Hoà, Ninh Thuận",
    108.50: u"Đắk Lắk, Đắk Nông, Gia Lai, Phú Yên, Bình Thuận",
}
# Mui 3 do cua luoi quoc gia (EPSG 5896-5898): 102, 105, 108
NATIONAL_TM3 = (102.0, 105.0, 108.0)
TM3_MERIDIANS = sorted(set(PROVINCES) | set(NATIONAL_TM3))
TM6_MERIDIANS = (105.0, 111.0)            # VN-2000 / UTM 48N, 49N

# Ma EPSG cung phep chieu (datum theo quy uoc EPSG) - chi de tham chieu
EPSG_VN2000 = {
    (3, 102.0): 5896, (3, 105.0): 5897, (3, 108.0): 5898, (3, 107.75): 5899,
    (3, 103.0): 9205, (3, 104.0): 9206, (3, 104.5): 9207, (3, 104.75): 9208,
    (3, 105.5): 9209, (3, 105.75): 9210, (3, 106.0): 9211, (3, 106.25): 9212,
    (3, 106.5): 9213, (3, 107.0): 9214, (3, 107.25): 9215, (3, 107.5): 9216,
    (3, 108.25): 9217, (3, 108.5): 9218,
    (6, 105.0): 3405, (6, 111.0): 3406,
}
# WGS84 mui 6 do trung khop hoan toan voi UTM cua EPSG
EPSG_WGS84_UTM = {105.0: 32648, 111.0: 32649, 117.0: 32650}

# Luoi kinh tuyen bo giai thu: moi 15' tu 102 den 109 do, them 111 do.
SOLVER_MERIDIANS = [102.0 + 0.25 * i for i in range(29)] + [111.0]

TAG = u"QĐ05/2007"
TAG_ASCII = "QD05/2007"


def fmt_meridian(lon0):
    """107.75 -> 107°45′"""
    deg = int(lon0)
    minute = int(round((lon0 - deg) * 60))
    if minute == 60:
        deg, minute = deg + 1, 0
    return u"%d°%02d′" % (deg, minute)


def fmt_meridian_dash(lon0):
    """107.75 -> 107-45 (kieu ten EPSG)"""
    deg = int(lon0)
    minute = int(round((lon0 - deg) * 60))
    if minute == 60:
        deg, minute = deg + 1, 0
    return u"%d-%02d" % (deg, minute)


def meridian_hint(lon0):
    return PROVINCES.get(round(lon0, 4), u"")


class VnCrs(object):
    """Mot he toa do Viet Nam: bat bien, khong phu thuoc QGIS."""

    __slots__ = ("kind", "datum", "lon0", "zone", "k")

    def __init__(self, kind, datum, lon0=None, zone=None):
        if kind not in ("tm", "geog"):
            raise ValueError(kind)
        if datum not in (DATUM_VN2000, DATUM_WGS84):
            raise ValueError(datum)
        if kind == "tm":
            if zone not in ZONE_K:
                raise ValueError(u"Bề rộng múi phải là 3 hoặc 6 độ, nhận được %r" % zone)
            lon0 = round(float(lon0), 6)
        self.kind, self.datum = kind, datum
        self.lon0 = lon0 if kind == "tm" else None
        self.zone = zone if kind == "tm" else None
        self.k = ZONE_K[zone] if kind == "tm" else None

    # --------------------------------------------------------- nhan dien
    @property
    def key(self):
        if self.kind == "geog":
            return "%s:geog" % self.datum
        return "%s:%s:%d" % (self.datum, _num(self.lon0), self.zone)

    def __eq__(self, other):
        return isinstance(other, VnCrs) and other.key == self.key

    def __ne__(self, other):
        return not self.__eq__(other)

    def __hash__(self):
        return hash(self.key)

    def __repr__(self):
        return "<VnCrs %s>" % self.key

    @property
    def is_geographic(self):
        return self.kind == "geog"

    @property
    def has_datum_shift(self):
        return self.datum == DATUM_VN2000

    @property
    def is_standard(self):
        """Nam trong danh muc chinh thuc (duoc dang ky san vao QGIS)."""
        if self.kind == "geog":
            return self.datum == DATUM_VN2000
        if self.zone == 3:
            return self.lon0 in TM3_MERIDIANS
        return self.datum == DATUM_VN2000 and self.lon0 in TM6_MERIDIANS

    @property
    def epsg_equivalent(self):
        """Ma EPSG cung phep chieu. Voi VN-2000: khac quy uoc datum ~0,75 m."""
        if self.kind == "geog":
            return 4756 if self.datum == DATUM_VN2000 else 4326
        if self.datum == DATUM_VN2000:
            return EPSG_VN2000.get((self.zone, self.lon0))
        if self.zone == 6:
            return EPSG_WGS84_UTM.get(self.lon0)
        return None

    @property
    def epsg_is_identical(self):
        """EPSG tuong ung co trung khop tuyet doi (khong chenh quy uoc) khong."""
        return self.datum == DATUM_WGS84 and self.epsg_equivalent is not None

    # -------------------------------------------------------------- ten
    @property
    def name(self):
        """Ten dang ky trong QGIS (hien o hop chon he toa do)."""
        if self.kind == "geog":
            if self.datum == DATUM_VN2000:
                return u"VN-2000 kinh/vĩ độ (%s)" % TAG
            return u"WGS 84 kinh/vĩ độ"
        zone = u"TM-%d %s" % (self.zone, fmt_meridian_dash(self.lon0))
        if self.datum == DATUM_VN2000:
            return u"VN-2000 / %s (%s)" % (zone, TAG)
        return u"WGS 84 / %s (máy RTK)" % zone

    @property
    def wkt_name(self):
        """Ten ASCII dat trong WKT (QGIS chuyen WKT qua Latin-1)."""
        if self.kind == "geog":
            return "VN-2000 (%s)" % TAG_ASCII if self.datum == DATUM_VN2000 else "WGS 84"
        zone = "TM-%d %s" % (self.zone, fmt_meridian_dash(self.lon0))
        if self.datum == DATUM_VN2000:
            return "VN-2000 / %s (%s)" % (zone, TAG_ASCII)
        return "WGS 84 / %s (RTK)" % zone

    @property
    def label(self):
        """Mo ta day du cho nhat ky/bao cao."""
        if self.kind == "geog":
            if self.datum == DATUM_WGS84:
                return u"WGS 84 kinh/vĩ độ (EPSG:4326)"
            return u"%s – kinh/vĩ độ" % DATUM_LABELS[self.datum]
        text = u"%s / múi %d° KTT %s" % (DATUM_LABELS[self.datum], self.zone,
                                          fmt_meridian(self.lon0))
        if not self.is_standard:
            text += u" (ngoài danh mục chuẩn)"
        return text

    @property
    def short_label(self):
        if self.kind == "geog":
            return u"VN-2000 kinh/vĩ độ" if self.datum == DATUM_VN2000 else u"WGS 84 kinh/vĩ độ"
        return u"%s · múi %d° · KTT %s" % (DATUM_SHORT[self.datum], self.zone,
                                           fmt_meridian(self.lon0))

    @property
    def hint(self):
        return meridian_hint(self.lon0) if self.kind == "tm" else u""

    # ------------------------------------------------------- dinh nghia
    def proj4(self):
        if self.kind == "geog":
            p = "+proj=longlat +ellps=WGS84"
        else:
            p = ("+proj=tmerc +lat_0=0 +lon_0=%s +k=%s +x_0=%s +y_0=0 +ellps=WGS84"
                 % (_num(self.lon0), _num(self.k), _num(FALSE_EASTING)))
        if self.datum == DATUM_VN2000:
            p += " +towgs84=" + ",".join(_num(v) for v in TOWGS84_VN2000)
        else:
            p += " +towgs84=0,0,0,0,0,0,0"
        return p + (" +no_defs" if self.kind == "geog" else " +units=m +no_defs")

    # ------------------------------------------------- tinh toan tham chieu
    def forward(self, lon, lat):
        """Kinh/vi do WGS84 -> toa do cua he nay (tinh doc lap voi PROJ)."""
        if self.datum == DATUM_VN2000:
            lon, lat = HELMERT_VN2000.lonlat_from_wgs84(lon, lat)
        if self.kind == "geog":
            return lon, lat
        return geodesy.tm_forward(lon, lat, self.lon0, self.k, FALSE_EASTING)

    def inverse(self, x, y):
        """Toa do cua he nay -> kinh/vi do WGS84."""
        if self.kind == "geog":
            lon, lat = x, y
        else:
            lon, lat = geodesy.tm_inverse(x, y, self.lon0, self.k, FALSE_EASTING)
        if self.datum == DATUM_VN2000:
            lon, lat = HELMERT_VN2000.lonlat_to_wgs84(lon, lat)
        return lon, lat


def _num(v):
    """So gon, on dinh: 107.75 -> '107.75', 500000.0 -> '500000'."""
    text = repr(float(v))
    if text.endswith(".0"):
        text = text[:-2]
    return text


# ------------------------------------------------------------- danh muc
def tm(datum, lon0, zone=3):
    return VnCrs("tm", datum, lon0, zone)


def catalog():
    """Moi he plugin dang ky vao QGIS, theo thu tu hien thi."""
    out = [VnCrs("geog", DATUM_VN2000)]
    out += [tm(DATUM_VN2000, m, 3) for m in TM3_MERIDIANS]
    out += [tm(DATUM_VN2000, m, 6) for m in TM6_MERIDIANS]
    out += [tm(DATUM_WGS84, m, 3) for m in TM3_MERIDIANS]
    return out


def solver_candidates(zones=(3, 6), datums=(DATUM_WGS84, DATUM_VN2000),
                      meridians=None):
    meridians = meridians or SOLVER_MERIDIANS
    return [tm(d, m, z) for d in datums for z in zones for m in meridians]


_KEY_RE = re.compile(
    r"^\s*(vn[-_ ]?2000|wgs[-_ ]?84)\s*[:;,/ |]\s*"
    r"(geog|\d{2,3}(?:[.,]\d+)?|\d{2,3}[-°]\d{1,2}'?)\s*"
    r"(?:[:;,/ |]\s*(3|6)\s*(?:°|do|độ|deg)?)?\s*$", re.IGNORECASE)


def parse_key(text):
    """'WGS84:107.75:3', 'VN2000:105-45:3', 'vn-2000:geog' -> VnCrs (hoac None).

    Nhan ca dang may RTK ghi trong cot (vi du cot "wgs" = WGS84:107.75:3).
    """
    if not text:
        return None
    m = _KEY_RE.match(u"%s" % text)
    if not m:
        return None
    datum = DATUM_VN2000 if m.group(1).lower().startswith("vn") else DATUM_WGS84
    mer = m.group(2).lower()
    if mer == "geog":
        return VnCrs("geog", datum)
    if re.match(r"^\d{2,3}[-°]", mer):
        deg, minute = re.split(r"[-°]", mer.rstrip("'"))
        lon0 = int(deg) + int(minute) / 60.0
    else:
        lon0 = float(mer.replace(",", "."))
    if not (90.0 <= lon0 <= 125.0):
        return None
    zone = int(m.group(3) or 3)
    try:
        return VnCrs("tm", datum, round(lon0, 6), zone)
    except ValueError:
        return None


def by_key(key):
    d = parse_key(key)
    if d is None:
        raise KeyError(key)
    return d


_NAME_RE = re.compile(
    u"^(VN-2000|WGS 84) / TM-(3|6) (\\d{2,3})-(\\d{2}) \\((%s|máy RTK)\\)$" % re.escape(TAG))


def from_name(name):
    """Ten dang ky trong QGIS -> VnCrs (chi voi ten do plugin tu dat)."""
    if not name:
        return None
    if name == VnCrs("geog", DATUM_VN2000).name:
        return VnCrs("geog", DATUM_VN2000)
    m = _NAME_RE.match(name)
    if not m:
        return None
    datum = DATUM_VN2000 if m.group(1) == u"VN-2000" else DATUM_WGS84
    if (datum == DATUM_VN2000) != (m.group(5) == TAG):
        return None
    lon0 = round(int(m.group(3)) + int(m.group(4)) / 60.0, 6)
    try:
        d = VnCrs("tm", datum, lon0, int(m.group(2)))
    except ValueError:
        return None
    return d if d.name == name else None


def from_proj_params(params, assume_wgs84=False):
    """Nhan dien mot he toa do QGIS qua cac tham so PROJ da tach san.

    params: dict tu chuoi PROJ ('+proj=tmerc +lon_0=...'). Tra ve VnCrs neu he
    do trung dung mot he trong danh muc (ke ca ngoai danh sach chuan).
    assume_wgs84: chuoi '+ellps=WGS84' khong co +towgs84 la WGS84 TM (cach ban
    2.x viet) - chi dung khi doc lai chuoi PROJ cu, khong dung de nhan dien
    CRS cua QGIS (o do thieu towgs84 nghia la datum khac, vi du EPSG:5899).
    """
    proj = params.get("proj")
    ellps_ok = params.get("ellps") == "WGS84" or params.get("datum") == "WGS84"
    if not ellps_ok:
        return None
    tow = params.get("towgs84")
    if params.get("datum") == "WGS84" or tow is None:
        if params.get("datum") == "WGS84" or assume_wgs84:
            datum = DATUM_WGS84
        else:
            datum = None
    else:
        try:
            vals = [float(v) for v in tow.split(",")]
        except ValueError:
            return None
        if all(abs(v) < 1e-9 for v in vals):
            datum = DATUM_WGS84
        elif len(vals) == 7 and all(abs(a - b) < 1e-6 for a, b in zip(vals, TOWGS84_VN2000)):
            datum = DATUM_VN2000
        else:
            return None
    if datum is None:
        return None
    if proj == "longlat":
        return VnCrs("geog", datum) if datum == DATUM_VN2000 else None
    if proj not in ("tmerc", "utm"):
        return None
    try:
        if proj == "utm":
            zone_no = int(params.get("zone", "0"))
            lon0, k, fe, fn = zone_no * 6 - 183.0, 0.9996, 500000.0, 0.0
            if "south" in params:
                return None
        else:
            lon0 = float(params.get("lon_0", "0"))
            k = float(params.get("k", params.get("k_0", "1")))
            fe = float(params.get("x_0", "0"))
            fn = float(params.get("y_0", "0"))
            if abs(float(params.get("lat_0", "0"))) > 1e-9:
                return None
    except ValueError:
        return None
    if abs(fe - FALSE_EASTING) > 1e-6 or abs(fn) > 1e-6:
        return None
    zone = next((z for z, kk in ZONE_K.items() if abs(kk - k) < 1e-9), None)
    if zone is None:
        return None
    return VnCrs("tm", datum, round(lon0, 6), zone)


def parse_proj_string(text):
    out = {}
    for tok in (text or "").split():
        if not tok.startswith("+"):
            continue
        k, _, v = tok[1:].partition("=")
        out[k] = v
    return out
