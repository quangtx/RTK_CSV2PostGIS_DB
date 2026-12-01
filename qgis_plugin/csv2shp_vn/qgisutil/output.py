# -*- coding: utf-8 -*-
"""Dau ra: bang ma Shapefile, file .prj giu 7 tham so, va tu kiem tra sau khi ghi.

Ba loi da do o ban 2.x nam het o day:
  C  trinh ghi Shapefile viet .prj dang ESRI - khong co TOWGS84 - nen lop
     VN-2000 mo lai bi ve lech. Plugin viet lai .prj dang WKT1_GDAL (GDAL/QGIS
     doc lai dung 7 tham so).
  D  chay tu hop thoai, o dau ra tu gan fileEncoding = bang ma he thong
     (windows-1252) va de len thiet lap cua cong cu -> mat dau tieng Viet.
     Plugin sua thang vao dinh nghia dau ra truoc khi tao sink.
  va phep tu kiem tra: doc lai lop vua ghi, chieu ve WGS84 bang chinh he toa do
  QGIS doc duoc tu file, so voi kinh/vi do mong doi. Lech la bao ngay.
"""
from __future__ import annotations
import io, math, os

from qgis.core import (QgsCoordinateTransform,
                       QgsPointXY, QgsProcessingOutputLayerDefinition,
                       QgsVectorLayer)

from ..core import geodesy
from . import compat, crsreg

DBF_EXTENSIONS = (".shp", ".dbf")
_DB_PREFIXES = ("memory:", "postgres", "postgis:", "mssql:", "oracle:", "dbname=",
                "spatialite:", "hana:")


def dest_text(value):
    """Chuoi dich ma nguoi dung chon (duong dan, TEMPORARY_OUTPUT, URI...)."""
    if isinstance(value, QgsProcessingOutputLayerDefinition):
        try:
            v = value.sink.staticValue()
        except (AttributeError, TypeError):
            return u""
        return u"" if v is None else u"%s" % v
    return u"" if value is None else u"%s" % value


def dest_file(value):
    """Duong dan file dich, hoac None (lop tam, CSDL...)."""
    text = dest_text(value).strip()
    if not text or text.upper().startswith("TEMPORARY_OUTPUT"):
        return None
    if text.lower().startswith("ogr:"):
        # ogr:dbname='D:/x.gpkg' table="ten" (geom)
        import re
        m = re.search(r"dbname='([^']+)'", text) or re.search(r'dbname="([^"]+)"', text)
        return m.group(1) if m else None
    low = text.lower()
    if u"://" in low or low.startswith(_DB_PREFIXES):
        return None
    return text.split(u"|")[0]


def is_dbf_output(value):
    path = dest_file(value)
    return bool(path) and path.lower().endswith(DBF_EXTENSIONS)


def ensure_dir(value, feedback=None):
    """QGIS khong tu tao thu muc dich; OGR chi bao 'No such file'."""
    path = dest_file(value)
    if not path:
        return
    folder = os.path.dirname(os.path.abspath(path))
    if folder and not os.path.isdir(folder):
        try:
            os.makedirs(folder)
            if feedback is not None:
                feedback.pushInfo(u"Đã tạo thư mục đầu ra %s" % folder)
        except OSError as e:
            compat.push_warning(feedback, u"Không tạo được thư mục %s: %s" % (folder, e))


def file_encoding(value):
    if isinstance(value, QgsProcessingOutputLayerDefinition):
        return (value.createOptions or {}).get("fileEncoding")
    return None


def set_file_encoding(parameters, name, encoding):
    """Tra ve ban sao parameters voi fileEncoding cua dau ra `name` da dat."""
    params = dict(parameters)
    value = params.get(name)
    if not isinstance(value, QgsProcessingOutputLayerDefinition):
        value = QgsProcessingOutputLayerDefinition(u"%s" % (value or u"TEMPORARY_OUTPUT"))
    opts = dict(value.createOptions or {})
    opts["fileEncoding"] = encoding
    value.createOptions = opts
    params[name] = value
    return params


# ------------------------------------------------------------------ .prj
def fix_prj(path, crs):
    """Viet lai .prj dang WKT1_GDAL khi he toa do co tham so dich datum.

    Tra ve thong diep (hoac None neu khong can/khong lam).
    """
    if not path or not path.lower().endswith(".shp"):
        return None
    if not crsreg.has_datum_shift(crs):
        return None
    wkt = crs.toWkt(compat.WKT1_GDAL)
    if "TOWGS84" not in wkt:
        return None
    prj = os.path.splitext(path)[0] + ".prj"
    try:
        with io.open(prj, "w", encoding="ascii", errors="replace", newline="") as f:
            f.write(wkt)
    except OSError as e:
        return u"Không ghi lại được %s: %s" % (prj, e)
    return (u"Đã ghi %s dạng WKT1_GDAL để giữ 7 tham số dịch datum "
            u"(dạng ESRI mặc định làm mất chúng)." % os.path.basename(prj))


# ------------------------------------------------------------ tu kiem tra
class Verifier(object):
    """Lay mau khi ghi, doc lai sau khi ghi, do sai so bang met.

    value_err   toa do DA GHI so voi cong thuc doc lap (chi khi he dich la he
                VN plugin biet) - bat loi chuyen doi.
    display_err nap lai lop, QGIS chieu ve WGS84 theo he toa do doc tu file, so
                voi kinh/vi do mong doi - bat loi .prj / he toa do ghi kem.
    """

    def __init__(self, src_crs, dst_crs, context, max_samples=300, total=None):
        self.to_wgs = QgsCoordinateTransform(
            src_crs, crsreg.wgs84(),
            context.transformContext())
        self.src_is_geo = src_crs.isGeographic()
        self.dst_def = crsreg.identify(dst_crs)
        self.step = max(1, int((total or max_samples) / max_samples))
        self.samples = {}               # thu tu ghi -> (lon, lat, x, y)
        self.max_samples = max_samples
        self.value_err = None
        self.display_err = None
        self.n_checked = 0
        self.note = u""
        self.attrs = {}                 # thu tu ghi -> gia tri thuoc tinh da ghi
        self.attr_errors = {}           # ten truong -> so gia tri doc lai khac

    def want(self, index):
        return index % self.step == 0 and len(self.samples) < self.max_samples

    def add(self, index, sx, sy, x, y, attrs=None):
        try:
            p = self.to_wgs.transform(QgsPointXY(sx, sy))
        except Exception:
            return
        self.samples[index] = (p.x(), p.y(), x, y)
        if attrs is not None:
            self.attrs[index] = list(attrs)

    def compute_value_error(self):
        if self.dst_def is None or not self.samples:
            return None
        worst = 0.0
        for lon, lat, x, y in self.samples.values():
            ex, ey = self.dst_def.forward(lon, lat)
            if self.dst_def.is_geographic:
                d = geodesy.metres_between(ex, ey, x, y)
            else:
                d = math.hypot(ex - x, ey - y)
            worst = max(worst, d)
        self.value_err = worst
        return worst

    def check_layer(self, layer, context, fields=None):
        """Doc lai lop da ghi: do sai so hien thi va so lai gia tri thuoc tinh.

        fields: QgsFields da dung khi ghi (thu tu = thu tu gia tri trong attrs).
        GDAL ghi tran do rong truong DBF chi bao canh bao va de lai o hong -
        so lai la cach duy nhat biet chac du lieu con nguyen.
        """
        if layer is None or not layer.isValid() or not self.samples:
            self.note = u"không đọc lại được lớp kết quả"
            return None
        xf = QgsCoordinateTransform(layer.crs(), crsreg.wgs84(),
                                    context.transformContext())
        out_fields = layer.fields()
        mapping = []
        if fields is not None:
            for k in range(fields.count()):
                name = fields.at(k).name()
                j = out_fields.lookupField(name)
                if j >= 0:
                    mapping.append((k, j, name, out_fields.at(j).precision()))
                else:
                    self.attr_errors[name] = self.attr_errors.get(name, 0) + len(self.samples)
        worst = 0.0
        n = 0
        last = max(self.samples)
        for i, feat in enumerate(layer.getFeatures()):
            if i > last:
                break
            s = self.samples.get(i)
            if s is None:
                continue
            g = feat.geometry()
            if g is not None and not g.isEmpty():
                try:
                    q = xf.transform(g.asPoint())
                    worst = max(worst, geodesy.metres_between(s[0], s[1], q.x(), q.y()))
                    n += 1
                except Exception:
                    pass
            expected = self.attrs.get(i)
            if expected is None:
                continue
            got = feat.attributes()
            for k, j, name, prec in mapping:
                if k < len(expected) and not same_value(expected[k], got[j], prec):
                    self.attr_errors[name] = self.attr_errors.get(name, 0) + 1
        self.n_checked = n
        self.display_err = worst if n else None
        return self.display_err


def same_value(expected, got, precision=0):
    """So gia tri da ghi voi gia tri doc lai (chiu sai so lam tron cua truong)."""
    from .source import plain
    expected, got = plain(expected), plain(got)
    if expected is None or got is None:
        return (expected is None or expected == u"") and (got is None or got == u"")
    if isinstance(expected, bool) or isinstance(got, bool):
        return bool(expected) == bool(got)
    if isinstance(expected, (int, float)) and isinstance(got, (int, float)):
        tol = 0.5 * 10 ** (-precision) if precision else 0.0
        return abs(float(expected) - float(got)) <= tol + 1e-9 * max(1.0, abs(float(expected)))
    if hasattr(expected, "toString") and hasattr(got, "toString"):
        return expected == got
    return u"%s" % expected == u"%s" % got


def reopen(dest_id, context):
    """Mo lai lop vua ghi. Tra ve (lop, la_lop_rieng).

    Lop tam: lay tu kho lop tam cua context (khong nap moi). File: tu mo mot lop
    rieng de nguoi goi xoa ngay sau khi do - khong giu khoa file tren Windows.
    """
    from qgis.core import QgsProcessingUtils
    try:
        layer = QgsProcessingUtils.mapLayerFromString(dest_id, context, False)
    except TypeError:
        layer = None
    if layer is not None:
        return layer, False
    path = dest_file(dest_id)
    if not path or not os.path.exists(path):
        return None, False
    uri = dest_id if u"|" in (dest_id or u"") else path
    layer = QgsVectorLayer(uri, "verify", "ogr")
    return (layer, True) if layer.isValid() else (None, False)

