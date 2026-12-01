# -*- coding: utf-8 -*-
"""He toa do Viet Nam ben trong QGIS.

  * Dung doi tuong QgsCoordinateReferenceSystem tu WKT2 (khong qua chuoi PROJ:
    QGIS tu "nhan dien" chuoi PROJ cua WGS84 TM thanh EPSG:5899 - loi 224 m).
  * Dang ky danh muc vao "User-defined CRS" cua QGIS, nen moi hop chon he toa
    do (du an, lop, Reproject, Add Delimited Text...) deu co san.
  * Nhan dien mot CRS bat ky co phai he VN nao khong, va DO bang so xem QGIS
    tinh co dung nhu dinh nghia khong (so voi core/geodesy.py).

Ten datum trong WKT co chu dich: "VN-2000 (QD05/2007)". Neu dat dung ten EPSG
"Vietnam 2000", GDAL ghi GeoPackage se thay bang EPSG:5899 (quy uoc tham so
khac, lech 0,75 m); neu de "unknown", Shapefile ghi boi cong cu khac se mat
datum va lech 224 m khi mo lai. Ten hien tai: GPKG giu nguyen dinh nghia,
Shapefile tu cong cu khac mo lai lech toi da 0,75 m.

Toc do: QGIS dung CRS tu WKT mat ~0,2 s/he va so voi MOI he nguoi dung da co,
nen dang ky tuan tu 39 he mat hon 2 phut. O day tach hai pha - dung + kiem
chung, roi ghi (<1 s) - va tra cuu he da dang ky bang USER:id doc thang tu
qgis.db, khong qua userCrsList().

LOI QGIS 3.36 (da do): doi tuong CRS luu trong bo nho dem cua QGIS "thuoc ve"
luong da tao ra no dau tien. Neu luong nen tao truoc, luong chinh dung sau, thi
khi luong nen ket thuc (~30 s) doi tuong trong bo nho dem mat dinh nghia PROJ:
isValid() van True nhung toWkt() rong - moi phep chuyen/ghi file sau do hong ma
khong bao loi. Vi vay moi CRS cua plugin deu duoc TAO O LUONG CHINH (call_main)
va giu lai; luong nen chi dung ban sao.
"""
from __future__ import annotations
import math, os, re, sqlite3, threading

from qgis.core import (QgsApplication, QgsCoordinateReferenceSystem,
                       QgsCoordinateTransform, QgsCoordinateTransformContext,
                       QgsPointXY, QgsSettings)
from qgis.PyQt.QtCore import QCoreApplication, QObject, Qt, QThread, pyqtSignal

from ..core import vncrs
from . import compat

# Tang so nay khi doi cach sinh dinh nghia -> plugin tu cap nhat ban da dang ky.
DEFINITION_VERSION = 1
SETTING_VERSION = "csv2shp_vn/crs_definition_version"
SETTING_AUTO = "csv2shp_vn/auto_register_crs"

VERIFY_TOL = 0.001            # m
_LOCK = threading.RLock()
_WKT = {}                     # key -> WKT2
_KEY_OF_WKT = {}              # WKT2 -> key
_IDS = None                   # ten -> srs_id (bo nho dem, xoa khi so dang ky doi)
_KEEP = {}                    # khoa -> CRS tao o luong chinh (giu song)
_RUNNER = None
MAIN_TIMEOUT = 10.0           # s cho luong chinh tao CRS ho


# ------------------------------------------------------ tao CRS o luong chinh
class _MainThreadRunner(QObject):
    job = pyqtSignal(object)

    def __init__(self):
        super().__init__()
        self.job.connect(self._run, Qt.QueuedConnection)

    def _run(self, holder):
        try:
            holder["result"] = holder["fn"]()
        except Exception as e:           # tra loi ve cho luong goi
            holder["error"] = e
        finally:
            holder["done"].set()


def on_main_thread():
    app = QCoreApplication.instance()
    return app is None or QThread.currentThread() == app.thread()


def install_main_thread_runner():
    """Goi tu luong chinh (plugin, kiem thu) truoc khi chay thuat toan nen."""
    global _RUNNER
    if _RUNNER is None and QCoreApplication.instance() is not None and on_main_thread():
        _RUNNER = _MainThreadRunner()
    return _RUNNER


def call_main(fn):
    """Chay fn o luong chinh va doi ket qua. O luong chinh thi chay ngay.

    Luong chinh ban qua MAIN_TIMEOUT (vi du dang doi chinh tac vu nay) thi chay
    tai cho - chap nhan nguy co loi bo nho dem con hon treo QGIS.
    """
    if on_main_thread():
        install_main_thread_runner()
        return fn()
    runner = _RUNNER
    if runner is None:
        return fn()
    holder = {"fn": fn, "done": threading.Event()}
    runner.job.emit(holder)
    if not holder["done"].wait(MAIN_TIMEOUT):
        return fn()
    if "error" in holder:
        raise holder["error"]
    return holder.get("result")


def _kept(key, factory):
    """Doi tuong CRS giu san (tao o luong chinh), tra ve ban sao."""
    with _LOCK:
        crs = _KEEP.get(key)
    if crs is not None and crs.isValid() and crs.toWkt():
        return QgsCoordinateReferenceSystem(crs)

    def make():
        c = factory()
        if c.isValid():
            c.toWkt()                       # dung doi tuong PROJ ngay o luong chinh
            with _LOCK:
                _KEEP[key] = c
        return c
    crs = call_main(make)
    return QgsCoordinateReferenceSystem(crs) if crs is not None else QgsCoordinateReferenceSystem()


def make_crs(text):
    """QgsCoordinateReferenceSystem(text) tao o luong chinh ('EPSG:4326', 'USER:...')."""
    text = (text or u"").strip()
    return _kept(u"str:" + text, lambda: QgsCoordinateReferenceSystem(text))


def wgs84():
    return make_crs("EPSG:4326")


def warm(crs):
    """Bao dam he toa do nay co ban tao o luong chinh trong bo nho dem QGIS.

    Goi truoc khi luong nen mo mot lop dung he nay (QGIS se tim he theo srsid).
    """
    if crs is None or not crs.isValid():
        return
    d = identify(crs)
    if d is not None:
        crs_for(d)
    auth = crs.authid() or u""
    if auth:
        make_crs(auth)

_DEG = 'ANGLEUNIT["degree",0.0174532925199433]'
_METRE = 'LENGTHUNIT["metre",1]'
_WGS84_BASE = (
    'BASEGEOGCRS["WGS 84",DATUM["World Geodetic System 1984",'
    'ELLIPSOID["WGS 84",6378137,298.257223563,%s]],PRIMEM["Greenwich",0,%s],'
    'ID["EPSG",4326]]' % (_METRE, _DEG))
_WKT_START = re.compile(r"^\s*(BOUNDCRS|PROJCRS|GEOGCRS|GEODCRS|PROJCS|GEOGCS|"
                        r"COMPOUNDCRS|COMPD_CS|BASEGEOGCRS)\s*\[", re.IGNORECASE)


def _tm_conversion(d):
    return (
        'CONVERSION["%s",METHOD["Transverse Mercator",ID["EPSG",9807]],'
        'PARAMETER["Latitude of natural origin",0,%s,ID["EPSG",8801]],'
        'PARAMETER["Longitude of natural origin",%s,%s,ID["EPSG",8802]],'
        'PARAMETER["Scale factor at natural origin",%s,SCALEUNIT["unity",1],ID["EPSG",8805]],'
        'PARAMETER["False easting",%s,%s,ID["EPSG",8806]],'
        'PARAMETER["False northing",0,%s,ID["EPSG",8807]]]'
        % ("TM-%d %s" % (d.zone, vncrs.fmt_meridian_dash(d.lon0)),
           _DEG, vncrs._num(d.lon0), _DEG, vncrs._num(d.k),
           vncrs._num(vncrs.FALSE_EASTING), _METRE, _METRE))


def _wgs84_tm_wkt(d):
    return ('PROJCRS["%s",%s,%s,CS[Cartesian,2],'
            'AXIS["easting (X)",east,ORDER[1],%s],'
            'AXIS["northing (Y)",north,ORDER[2],%s]]'
            % (d.wkt_name, _WGS84_BASE, _tm_conversion(d), _METRE, _METRE))


def _rename_first(wkt, keyword, new_name, only_if=None):
    pat = re.compile(r'\b%s\["([^"]*)"' % keyword)
    m = pat.search(wkt)
    if not m or (only_if is not None and not only_if(m.group(1))):
        return wkt
    return wkt[:m.start()] + '%s["%s"' % (keyword, new_name) + wkt[m.end():]


def _bound_wkt(d):
    """VN-2000: de chinh PROJ (qua OSR) sinh BOUNDCRS tu +towgs84, roi dat ten.

    Khong viet tay tham so: PROJ doc "Scale difference" trong
    ABRIDGEDTRANSFORMATION theo quy uoc rieng (he so 1+ppm); viet sai don vi la
    lech hang chuc km. De PROJ tu sinh thi luon khop voi PROJ dang chay.
    """
    from osgeo import osr
    srs = osr.SpatialReference()
    if srs.ImportFromProj4(d.proj4()) != 0:
        raise RuntimeError("OSR khong doc duoc %s" % d.proj4())
    wkt = srs.ExportToWkt(["FORMAT=WKT2_2019", "MULTILINE=NO"])
    geog_name = "VN-2000 (%s)" % vncrs.TAG_ASCII
    unknown = lambda n: n.lower().startswith("unknown")  # noqa: E731
    if d.kind == "tm":
        wkt = _rename_first(wkt, "PROJCRS", d.wkt_name, unknown)
        wkt = _rename_first(wkt, "BASEGEOGCRS", geog_name, unknown)
        wkt = _rename_first(wkt, "CONVERSION",
                            "TM-%d %s" % (d.zone, vncrs.fmt_meridian_dash(d.lon0)), unknown)
    else:
        wkt = _rename_first(wkt, "GEOGCRS", geog_name, unknown)
    wkt = _rename_first(wkt, "DATUM", geog_name, unknown)
    wkt = _rename_first(wkt, "ABRIDGEDTRANSFORMATION",
                        "VN-2000 to WGS 84 (%s, +towgs84)" % vncrs.TAG_ASCII)
    return wkt


def wkt_for(d):
    """WKT2 cua mot VnCrs (co bo nho dem, dung duoc tu luong nen)."""
    with _LOCK:
        wkt = _WKT.get(d.key)
    if wkt is None:
        # Khong giu khoa o day: buoc nay goi OSR hoac nho luong chinh dung CRS,
        # giu khoa la chan luong chinh va treo ca hai ben.
        if d.has_datum_shift:
            wkt = _bound_wkt(d)
        elif d.kind == "tm":
            wkt = _wgs84_tm_wkt(d)
        else:
            wkt = wgs84().toWkt(compat.WKT2_2019)
        with _LOCK:
            _WKT[d.key] = wkt
            _KEY_OF_WKT[wkt] = d.key
    return wkt


def def_of_wkt(text):
    """VnCrs neu chuoi la WKT do plugin sinh ra trong phien nay."""
    key = _KEY_OF_WKT.get((text or u"").strip())
    return vncrs.parse_key(key) if key else None


def looks_like_wkt(text):
    return isinstance(text, str) and bool(_WKT_START.match(text))


def needs_registration(d):
    """He co ma EPSG trung khop (WGS84 kinh/vi do, UTM) thi khong can dang ky."""
    if d.datum == vncrs.DATUM_WGS84 and (d.kind == "geog" or d.epsg_is_identical):
        return False
    return True


def crs_for(d):
    """QgsCoordinateReferenceSystem cua mot VnCrs (tao o luong chinh, xem dau file).

    He da dang ky -> USER:id (ten tieng Viet). Chua dang ky -> dung tu WKT2.
    """
    if not needs_registration(d):
        return make_crs("EPSG:%d" % (4326 if d.kind == "geog" else d.epsg_equivalent))
    srs_id = registered_ids().get(d.name)
    wkt = wkt_for(d)

    def make():
        if srs_id is not None:
            c = QgsCoordinateReferenceSystem.fromSrsId(srs_id)
            if c.isValid() and c.toWkt():
                return c
        return QgsCoordinateReferenceSystem.fromWkt(wkt)
    return _kept(u"vn:%s:%s" % (d.key, srs_id), make)


def crs_token(d):
    """Chuoi he toa do dung lai duoc o tham so Processing (Model, Python).

    Ma EPSG khi trung khop tuyet doi, con lai la WKT2 day du - khong bao gio
    la chuoi PROJ (QGIS se ghep nham sang EPSG:5899).
    """
    if not needs_registration(d):
        return u"EPSG:%d" % (4326 if d.kind == "geog" else d.epsg_equivalent)
    return wkt_for(d)


def crs_from_value(value):
    """CRS tu chuoi WKT ma khong qua buoc 'thu mo nhu file' cua Processing."""
    d = def_of_wkt(value)
    if d is not None:
        return crs_for(d)
    return _kept(u"wkt:" + value, lambda: QgsCoordinateReferenceSystem.fromWkt(value))


# ------------------------------------------------------------ kiem chung
def probe_point(d):
    if d.kind == "geog":
        return 106.0, 16.0
    return d.lon0 + 0.35, 16.0


def forward_error(d, crs, lon=None, lat=None):
    """Khoang cach (m) giua QGIS va cong thuc khi chieu (lon, lat) WGS84 sang he d."""
    if lon is None:
        lon, lat = probe_point(d)
    try:
        xf = QgsCoordinateTransform(wgs84(), crs, QgsCoordinateTransformContext())
        p = xf.transform(QgsPointXY(lon, lat))
    except Exception:          # QgsCsException
        return None
    ex, ey = d.forward(lon, lat)
    if p.x() != p.x() or p.y() != p.y():
        return None
    if d.kind == "geog":
        return math.hypot((p.x() - ex) * 111320.0 * math.cos(math.radians(lat)),
                          (p.y() - ey) * 110574.0)
    return math.hypot(p.x() - ex, p.y() - ey)


def check(d, crs=None, lon=None, lat=None):
    """(dat?, sai so m). Dat khi QGIS tinh dung nhu dinh nghia toi 1 mm."""
    crs = crs if crs is not None else crs_for(d)
    if not crs.isValid() or not crs.toWkt():
        return False, None
    err = forward_error(d, crs, lon, lat)
    return (err is not None and err <= VERIFY_TOL), err


# ------------------------------------------------------------ nhan dien
def identify(crs):
    """VnCrs cua mot CRS QGIS, hoac None.

    Chi nhan khi QGIS thuc su tinh giong dinh nghia cua plugin (sai < 1 mm):
    EPSG:5899 cung KTT nhung khac quy uoc 7 tham so se KHONG duoc nhan la
    "VN-2000 (QD05)".
    """
    if crs is None or not crs.isValid():
        return None
    auth = (crs.authid() or u"").upper()
    if auth.startswith("USER:"):
        d = vncrs.from_name(crs.description())
        if d is not None:
            return d
    proj = crs.toProj() if hasattr(crs, "toProj") else crs.toProj4()
    d = vncrs.from_proj_params(vncrs.parse_proj_string(proj))
    if d is None:
        return None
    ok, _ = check(d, crs)
    return d if ok else None


def describe(crs):
    """Nhan de doc cho nhat ky/bao cao."""
    if crs is None or not crs.isValid():
        return u"(chưa chọn)"
    d = identify(crs)
    auth = crs.authid() or u""
    if d is not None:
        text = d.label
        if auth.upper().startswith("EPSG:"):
            text += u" [%s]" % auth
        return text
    desc = crs.description() or u"Hệ toạ độ tuỳ chỉnh"
    return u"%s [%s]" % (desc, auth) if auth and auth not in desc else desc


def has_datum_shift(crs):
    """CRS co keo theo tham so dich datum rieng (TOWGS84) khong."""
    if crs is None or not crs.isValid():
        return False
    proj = crs.toProj() if hasattr(crs, "toProj") else crs.toProj4()
    tow = vncrs.parse_proj_string(proj).get("towgs84")
    if not tow:
        return False
    try:
        return any(abs(float(v)) > 1e-12 for v in tow.split(","))
    except ValueError:
        return True


def epsg_vn2000_note(crs):
    """Ghi chu khi nguoi dung chon ma EPSG VN-2000 (quy uoc 7 tham so khac)."""
    auth = (crs.authid() or u"").upper() if crs is not None else u""
    if not auth.startswith("EPSG:"):
        return u""
    try:
        code = int(auth.split(":")[1])
    except (IndexError, ValueError):
        return u""
    if code in set(vncrs.EPSG_VN2000.values()) or code == 4756:
        return (u"%s dùng phép chuyển datum của CSDL EPSG (quy ước coordinate frame), "
                u"chênh khoảng 0,75 m so với bộ 7 tham số QĐ 05/2007 dạng +towgs84 "
                u"mà plugin dùng cho các hệ “VN-2000 … (QĐ05/2007)”." % auth)
    return u""


# ------------------------------------------------------------ dang ky
def registry():
    return QgsApplication.coordinateReferenceSystemRegistry()


def invalidate():
    """Goi khi danh sach he nguoi dung thay doi (tin hieu cua registry)."""
    global _IDS
    with _LOCK:
        _IDS = None
        stale = [k for k in _KEEP if k.startswith((u"vn:", u"str:USER", u"wkt:"))]
        for k in stale:
            _KEEP.pop(k, None)


def registered_ids():
    """{ten: srs_id} cac he plugin quan ly - doc thang qgis.db, khong dung CRS."""
    global _IDS
    with _LOCK:
        if _IDS is not None:
            return dict(_IDS)
        ids = {}
        path = QgsApplication.qgisUserDatabaseFilePath()
        if path and os.path.exists(path):
            try:
                con = sqlite3.connect("file:%s?mode=ro" % path.replace("\\", "/"),
                                      uri=True, timeout=5)
                try:
                    for srs_id, name in con.execute("select srs_id, description from tbl_srs"):
                        if vncrs.from_name(name) is not None:
                            ids[name] = int(srs_id)
                finally:
                    con.close()
            except sqlite3.Error:
                ids = {}
        _IDS = ids
        return dict(ids)


class Registered(object):
    __slots__ = ("id", "name")

    def __init__(self, srs_id, name):
        self.id, self.name = srs_id, name

    @property
    def crs(self):
        return QgsCoordinateReferenceSystem.fromSrsId(self.id)


def registered():
    """{ten: Registered} (co .id, .name, .crs)."""
    return {name: Registered(i, name) for name, i in registered_ids().items()}


def is_up_to_date():
    s = QgsSettings()
    try:
        ver = int(s.value(SETTING_VERSION, 0))
    except (TypeError, ValueError):
        ver = 0
    if ver != DEFINITION_VERSION:
        return False
    have = registered_ids()
    return all(d.name in have for d in vncrs.catalog())


def prepare(defs=None, is_canceled=None):
    """Pha 1: dung CRS tu WKT va kiem chung bang so (~0,2 s moi he).

    Chay o luong chinh (xem loi QGIS o dau file); plugin goi tung he mot qua
    QTimer de giao dien khong dung. Tra ve list (VnCrs, crs|None, sai so|loi).
    """
    out = []
    for d in (list(defs) if defs is not None else vncrs.catalog()):
        if is_canceled is not None and is_canceled():
            break
        if not needs_registration(d):
            continue

        def one(dd=d):
            try:
                crs = QgsCoordinateReferenceSystem.fromWkt(wkt_for(dd))
            except Exception as e:                  # OSR loi
                return (dd, None, u"%s" % e)
            ok, err = check(dd, crs)
            return (dd, crs if ok else None, err)
        out.append(call_main(one))
    return out


def apply(prepared, force=False, log=None):
    """Pha 2 (luong chinh): them/cap nhat vao danh sach he toa do nguoi dung.

    Tra ve dict: added, updated, same, failed.
    """
    invalidate()
    have = registered_ids()
    current = _stored_version() == DEFINITION_VERSION
    reg = registry()
    result = {"added": [], "updated": [], "same": [], "failed": []}
    for d, crs, err in prepared:
        if crs is None:
            result["failed"].append((d, err))
            if log:
                log(u"Bỏ qua %s: QGIS tính lệch %s so với định nghĩa."
                    % (d.name, err if isinstance(err, str) else
                       (u"?" if err is None else u"%.4f m" % err)))
            continue
        srs_id = have.get(d.name)
        if srs_id is None:
            if reg.addUserCrs(crs, d.name, compat.CRS_FORMAT_WKT) < 0:
                result["failed"].append((d, u"addUserCrs"))
            else:
                result["added"].append(d)
        elif current and not force:
            result["same"].append(d)
        elif reg.updateUserCrs(srs_id, crs, d.name, compat.CRS_FORMAT_WKT):
            result["updated"].append(d)
        else:
            result["failed"].append((d, u"updateUserCrs"))
    invalidate()
    names = set(registered_ids())
    if not result["failed"] and all(d.name in names for d in vncrs.catalog()):
        QgsSettings().setValue(SETTING_VERSION, DEFINITION_VERSION)
    return result


def sync(defs=None, force=False, log=None):
    """Hai pha lien tiep (chan luong goi ~7 s voi ca danh muc)."""
    return apply(prepare(defs), force, log)


def _stored_version():
    try:
        return int(QgsSettings().value(SETTING_VERSION, 0))
    except (TypeError, ValueError):
        return 0


def ensure(d):
    """Dang ky mot he (vi du phuong an ngoai danh muc chuan) neu chua co.

    Chi goi tu luong chinh. Tra ve CRS (USER:xxxx neu dang ky duoc).
    """
    if needs_registration(d) and d.name not in registered_ids():
        prepared = prepare([d])
        if prepared and prepared[0][1] is not None:
            invalidate()
            registry().addUserCrs(prepared[0][1], d.name, compat.CRS_FORMAT_WKT)
            invalidate()
    return crs_for(d)


def remove_all():
    """Go moi he plugin da dang ky. Tra ve so he da go."""
    n = 0
    reg = registry()
    for name, srs_id in registered_ids().items():
        if reg.removeUserCrs(srs_id):
            n += 1
    invalidate()
    QgsSettings().remove(SETTING_VERSION)
    return n


def auto_register_enabled():
    return QgsSettings().value(SETTING_AUTO, True, type=bool)


def set_auto_register(on):
    QgsSettings().setValue(SETTING_AUTO, bool(on))
