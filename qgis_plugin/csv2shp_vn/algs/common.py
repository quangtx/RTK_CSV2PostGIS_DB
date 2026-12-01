# -*- coding: utf-8 -*-
"""Phan dung chung cho cac thuat toan Processing cua plugin."""
from __future__ import annotations
import os, re

from qgis.core import (QgsCoordinateTransform,
                       QgsPointXY, QgsProcessingAlgorithm, QgsProcessingException,
                       QgsProcessingParameterEnum,
                       QgsProcessingParameterFeatureSource,
                       QgsProcessingParameterNumber, QgsProcessingUtils,
                       QgsProject)
from qgis.PyQt.QtCore import QCoreApplication
from qgis.PyQt.QtGui import QIcon

from ..core import detect, sniff, vncrs
from ..qgisutil import compat, crsreg, hub
from ..qgisutil import source as srcmod

PLUGIN_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GROUP = u"CSV toạ độ Việt Nam"
GROUP_ID = "csvvn"


def tr(text):
    return QCoreApplication.translate("csv2shp_vn", text)


ENCODING_LABELS = [label for label, _ in srcmod.ENCODING_CHOICES]
DELIMITER_LABELS = [label for label, _ in srcmod.DELIMITER_CHOICES]


class InputData(object):
    """Nguon da mo: doi tuong duyet duoc + thong tin CSV (neu co)."""

    def __init__(self, source, name, csv=None, keep=None):
        self.source, self.name, self.csv = source, name, csv
        self._keep = keep          # giu lop tu mo con song den het thuat toan

    @property
    def fields(self):
        return self.source.fields()

    @property
    def normalize(self):
        return bool(self.csv and self.csv.encoding == "cp1258")

    @property
    def crs(self):
        try:
            return self.source.sourceCrs()
        except AttributeError:
            return self.source.crs()


class VnAlgorithm(QgsProcessingAlgorithm):
    """Lop goc: nhom, bieu tuong, va cach mo nguon CSV/lop."""

    INPUT = "INPUT"
    ENCODING, DELIMITER, SCAN_ROWS = "ENCODING", "DELIMITER", "SCAN_ROWS"

    def __init__(self):
        super().__init__()
        self._gui_payload = None

    def group(self):
        return tr(GROUP)

    def groupId(self):
        return GROUP_ID

    def icon(self):
        return QIcon(os.path.join(PLUGIN_DIR, "icon.png"))

    def helpUrl(self):
        return ""

    # ------------------------------------------------------------ tham so
    def add_input(self, description):
        self.addParameter(QgsProcessingParameterFeatureSource(
            self.INPUT, description, [compat.SOURCE_VECTOR_ANY]))

    def add_csv_options(self, with_rows=True):
        params = [
            QgsProcessingParameterEnum(
                self.ENCODING, tr(u"Bảng mã (chỉ khi đầu vào là file CSV)"),
                options=ENCODING_LABELS, defaultValue=0),
            QgsProcessingParameterEnum(
                self.DELIMITER, tr(u"Dấu phân cách (chỉ khi đầu vào là file CSV)"),
                options=DELIMITER_LABELS, defaultValue=0),
        ]
        if with_rows:
            params.append(QgsProcessingParameterNumber(
                self.SCAN_ROWS, tr(u"Số dòng dùng để lập hồ sơ cột"),
                type=compat.NUMBER_INTEGER, defaultValue=50000, minValue=10))
        compat.mark_advanced(*params)
        for p in params:
            self.addParameter(p)

    def checkParameterValues(self, parameters, context):
        """File CSV: kiem tra bang trinh doc cua plugin thay vi GDAL.

        Processing mac dinh thu mo duong dan bang GDAL; GDAL tu choi CSV bang ma
        cp1258 ("not found") truoc khi thuat toan kip chay.
        """
        raw = parameters.get(self.INPUT) if self.parameterDefinition(self.INPUT) else None
        path = srcmod.csv_path_of(raw)
        if path and not _is_project_layer_ref(raw, context):
            params = dict(parameters)
            try:
                opened = srcmod.open_csv(path)
            except (OSError, ValueError) as e:
                return False, u"%s" % e
            params[self.INPUT] = opened.layer
            self._checked_csv = opened.layer       # giu song trong luc kiem tra
            return super().checkParameterValues(params, context)
        return super().checkParameterValues(parameters, context)

    # ------------------------------------------------------------ nguon
    def open_input(self, parameters, context, feedback):
        """Mo dau vao. File CSV duoc mo bang trinh doc delimitedtext cua QGIS,
        voi bang ma va dau phan cach do tu file (hoac theo tham so nang cao)."""
        raw = parameters.get(self.INPUT)
        path = srcmod.csv_path_of(raw)
        if path and not _is_project_layer_ref(raw, context):
            enc = srcmod.ENCODING_CHOICES[
                self.parameterAsEnum(parameters, self.ENCODING, context)][1]
            dlm = srcmod.DELIMITER_CHOICES[
                self.parameterAsEnum(parameters, self.DELIMITER, context)][1]
            try:
                opened = srcmod.open_csv(path, enc, dlm)
            except (OSError, ValueError) as e:
                raise QgsProcessingException(u"%s" % e)
            feedback.pushInfo(tr(u"Đọc CSV bằng trình đọc delimitedtext của QGIS: "
                                 u"bảng mã %s · phân cách %s")
                              % (opened.encoding, opened.delimiter_label))
            return InputData(opened.layer, os.path.basename(path), opened, opened.layer)

        source = self.parameterAsSource(parameters, self.INPUT, context)
        if source is None:
            raise QgsProcessingException(self.invalidSourceError(parameters, self.INPUT))
        layer = self.parameterAsVectorLayer(parameters, self.INPUT, context)
        csv = srcmod.csv_info_of(layer)
        name = layer.name() if layer is not None else (
            source.sourceName() if hasattr(source, "sourceName") else u"")
        if layer is not None and srcmod.is_ogr_csv(layer):
            feedback.pushInfo(tr(
                u"Lớp CSV này do GDAL mở (kéo-thả): mọi cột là chuỗi, plugin tự nhận "
                u"kiểu số. Nếu chữ tiếng Việt bị lỗi, hãy mở lại file bằng bảng điều "
                u"khiển “CSV toạ độ Việt Nam” để chọn đúng bảng mã."))
        return InputData(source, name, csv)

    def scan_rows(self, parameters, context):
        if self.parameterDefinition(self.SCAN_ROWS) is None:
            return 50000
        return self.parameterAsInt(parameters, self.SCAN_ROWS, context)

    def profile(self, data, parameters, context, feedback):
        info, sample = srcmod.profile(data.source, data.name,
                                      self.scan_rows(parameters, context),
                                      feedback.isCanceled, data.csv)
        feedback.pushInfo(tr(u"%d cột · %s dòng đã quét%s")
                          % (len(info.header), u"{:,}".format(info.n_rows).replace(",", " "),
                             tr(u" (file còn dài hơn)") if info.truncated else u""))
        if info.n_replacement:
            compat.push_warning(feedback, tr(
                u"%d ô chứa ký tự lỗi “�” – bảng mã có thể sai.") % info.n_replacement)
        return info, sample

    # ------------------------------------------------------------ bao cao
    def publish_later(self, kind, payload):
        """Luu bao cao de gui cho bang dieu khien o postProcessAlgorithm."""
        self._gui_payload = (kind, payload)

    def postProcessAlgorithm(self, context, feedback):
        if self._gui_payload is not None:
            hub.publish(*self._gui_payload)
            self._gui_payload = None
        return {}


def _is_project_layer_ref(raw, context):
    project = context.project() if context is not None else None
    project = project or QgsProject.instance()
    if project.mapLayer(raw) is not None:
        return True
    return False


def find_field(info, fields, text, label):
    """Chi so cot theo ten (khong phan biet hoa thuong, NFC) hoac so thu tu."""
    text = (u"%s" % (text or u"")).strip()
    if not text:
        return None
    idx = fields.lookupField(text)
    if idx >= 0:
        return idx
    p = info.find(sniff.nfc(text))
    if p is not None:
        return p.index
    if text.lower().startswith("field_") and text[6:].isdigit():
        n = int(text[6:]) - 1
        if 0 <= n < fields.count():
            return n
    raise QgsProcessingException(
        tr(u"Không tìm thấy cột %s “%s”. Các cột có trong bảng: %s")
        % (label, text, u", ".join(p.name for p in info.profiles)))


def column_values(sample, index, decimal_comma=False):
    return [sniff.to_float(r[index], decimal_comma) if index < len(r) else None
            for r in sample]


def centroid_lonlat(crs, xs, ys, context):
    """Kinh/vi do WGS84 cua tam mau (de do sai so tai khu do that)."""
    pts = [(x, y) for x, y in zip(xs, ys) if x is not None and y is not None]
    if not pts:
        return None
    mx = sum(p[0] for p in pts) / len(pts)
    my = sum(p[1] for p in pts) / len(pts)
    if crs.isGeographic() or crs.authid() == "EPSG:4326":
        return mx, my
    try:
        xf = QgsCoordinateTransform(crs, crsreg.wgs84(),
                                    context.transformContext())
        p = xf.transform(QgsPointXY(mx, my))
    except Exception:
        return None
    if -180 <= p.x() <= 180 and -90 <= p.y() <= 90:
        return p.x(), p.y()
    return None


def lonlat_sample(crs, xs, ys, context, limit=300):
    """Chuyen mau X/Y ve kinh/vi do bang QGIS (cho he toa do bat ky)."""
    pairs = [(x, y) for x, y in zip(xs, ys) if x is not None and y is not None]
    if len(pairs) > limit:
        step = len(pairs) / float(limit)
        pairs = [pairs[int(i * step)] for i in range(limit)]
    if crs.authid() == "EPSG:4326":
        return [p[0] for p in pairs], [p[1] for p in pairs]
    xf = QgsCoordinateTransform(crs, crsreg.wgs84(),
                                context.transformContext())
    lons, lats = [], []
    for x, y in pairs:
        try:
            p = xf.transform(QgsPointXY(x, y))
        except Exception:
            continue
        lons.append(p.x())
        lats.append(p.y())
    return lons, lats


def confirm_with_qgis(d, lons, lats, xs, ys, context):
    """RMS (m) khi chinh QGIS chieu kinh/vi do sang he d, so voi X/Y trong bang."""
    crs = crsreg.crs_for(d)
    xf = QgsCoordinateTransform(crsreg.wgs84(), crs,
                                context.transformContext())
    s, n = 0.0, 0
    for lon, lat, x, y in zip(lons, lats, xs, ys):
        if None in (lon, lat, x, y):
            continue
        try:
            p = xf.transform(QgsPointXY(lon, lat))
        except Exception:
            continue
        s += (p.x() - x) ** 2 + (p.y() - y) ** 2
        n += 1
    return (s / n) ** 0.5 if n else None


_AUTH_RE = re.compile(r"^\s*(EPSG|USER|ESRI|IGNF|OGC)\s*:\s*[\w.]+\s*$", re.IGNORECASE)


def crs_from_raw(value):
    """CRS tu chuoi ma/WKT, bo qua buoc Processing thu mo chuoi nhu mot file.

    Tra ve None khi khong phai dang nay (de parameterAsCrs xu ly: lop, doi
    tuong CRS, 'ProjectCrs'...).
    """
    if not isinstance(value, str):
        return None
    if _AUTH_RE.match(value):
        return crsreg.make_crs(value.strip())
    if crsreg.looks_like_wkt(value):
        return crsreg.crs_from_value(value.strip())
    # khoa kieu may RTK "VN2000:107.75:3" hoac ten dang ky "VN-2000 / TM-3 107-45 (...)"
    d = vncrs.parse_key(value) or vncrs.from_name(value.strip())
    if d is not None:
        return crsreg.crs_for(d)
    return None


def legacy_crs(value):
    """Chuoi 'PROJ4:...'/'+proj=...' cua ban 2.x -> VnCrs (hoac None)."""
    if not isinstance(value, str):
        return None
    text = value.strip()
    low = text.lower()
    for prefix in ("proj4:", "proj:"):
        if low.startswith(prefix):
            text = text[len(prefix):]
            break
    else:
        if not low.startswith("+proj"):
            return None
    return vncrs.from_proj_params(vncrs.parse_proj_string(text), assume_wgs84=True)


def crs_label(crs):
    return crsreg.describe(crs)


def guesses_for(info, sample):
    return detect.guess(info, sample)
