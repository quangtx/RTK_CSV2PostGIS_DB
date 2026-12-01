# -*- coding: utf-8 -*-
"""Nguon du lieu: CSV qua trinh doc "delimitedtext" cua QGIS, hoac lop bat ky.

Keo-tha CSV vao QGIS thi GDAL doc: moi cot la chuoi va mac dinh coi file la
UTF-8 (file cp1258 thanh ky tu rac). Trinh doc delimitedtext - dung o
Layer > Add Layer > Add Delimited Text Layer - nhan kieu so/ngay va doc dung bang
ma neu duoc bao truoc. Plugin do bang ma + dau phan cach (core/sniff.py) roi
dua cho trinh doc do, nen CSV mo ra trong QGIS dung ngay tu dau.
"""
from __future__ import annotations
import io, os, re

from qgis.core import QgsFeatureRequest, QgsProject, QgsVectorLayer
from qgis.PyQt.QtCore import QDate, QDateTime, Qt, QTime, QUrl, QUrlQuery, QVariant

from ..core import sniff
from . import compat

CSV_EXTENSIONS = (".csv", ".txt", ".tsv", ".tab", ".dat")
PROP_CSV = "csv2shp_vn/csv_source"          # thuoc tinh danh dau lop do plugin mo
PROP_ENCODING = "csv2shp_vn/encoding"
PROP_DELIMITER = "csv2shp_vn/delimiter"
PROP_DECIMAL_COMMA = "csv2shp_vn/decimal_comma"

DELIMITER_CHOICES = [(u"Tự dò", None), (u"Phẩy  ,", ","), (u"Chấm phẩy  ;", ";"),
                     (u"Tab", "\t"), (u"Sổ dọc  |", "|")]
ENCODING_CHOICES = [(u"Tự dò", None), (u"UTF-8", "utf-8"),
                    (u"Windows-1258 (tiếng Việt cũ)", "cp1258"),
                    (u"Windows-1252", "cp1252"), (u"Latin-1", "latin-1")]

_DECIMAL_COMMA_RE = re.compile(r"(^|;)\s*-?\d+,\d+\s*(?=;|$)")

_ENCODING_LABELS = {"utf-8-sig": u"UTF-8 (có BOM)", "utf-8": u"UTF-8",
                    "cp1258": u"Windows-1258", "cp1252": u"Windows-1252",
                    "latin-1": u"Latin-1"}


def encoding_label(encoding):
    return _ENCODING_LABELS.get(encoding, encoding or u"?")


def csv_path_of(value):
    """Duong dan CSV neu gia tri tham so la mot file CSV tren dia, khong thi None."""
    if not isinstance(value, str):
        return None
    text = value.strip().strip('"')
    if text.lower().startswith("file://"):
        text = QUrl(text).toLocalFile()
    text = text.split("|")[0]
    if text.lower().endswith(CSV_EXTENSIONS) and os.path.isfile(text):
        return text
    return None


def detect_decimal_comma(path, encoding, delimiter):
    """File dung dau phay thap phan (Excel tieng Viet xuat ra ';' + '21,1047')?"""
    if delimiter != ";":
        return False
    try:
        with io.open(path, "r", encoding=encoding, errors="replace") as f:
            lines = [f.readline() for _ in range(50)]
    except OSError:
        return False
    hits = sum(1 for line in lines[1:] if _DECIMAL_COMMA_RE.search(line.strip()))
    return hits >= max(1, (len([l for l in lines[1:] if l.strip()]) + 1) // 2)


def delimited_uri(path, encoding, delimiter, decimal_comma=False, detect_types=True):
    """URI cho provider 'delimitedtext'. encoding la ten bang ma Python."""
    url = QUrl.fromLocalFile(os.path.abspath(path))
    query = QUrlQuery()
    items = [
        ("type", "csv"),
        ("delimiter", "\\t" if delimiter == "\t" else delimiter),
        ("encoding", sniff.QT_ENCODING.get(encoding, encoding)),
        ("detectTypes", "yes" if detect_types else "no"),
        ("geomType", "none"),
        ("trimFields", "yes"),
        ("subsetIndex", "no"),
        ("spatialIndex", "no"),
        ("watchFile", "no"),
    ]
    if decimal_comma:
        items.append(("decimalPoint", ","))
    for k, v in items:
        query.addQueryItem(k, v)
    url.setQuery(query)
    return url.toString()


class CsvOpen(object):
    """Thong tin mo CSV: bang ma/dau phan cach da dung va lop QGIS."""

    def __init__(self, path, encoding, delimiter, decimal_comma, layer):
        self.path, self.encoding, self.delimiter = path, encoding, delimiter
        self.decimal_comma, self.layer = decimal_comma, layer

    @property
    def delimiter_label(self):
        for label, value in DELIMITER_CHOICES:
            if value == self.delimiter:
                return label.split()[0] + (u" " + value if value and value != "\t" else u"")
        return repr(self.delimiter)


def open_csv(path, encoding=None, delimiter=None, name=None, detect_types=False):
    """Mo CSV thanh lop QGIS (khong nap vao du an). Nem ValueError neu hong.

    Mac dinh moi cot la chuoi (detect_types=False): ho so cot thay dung so chu
    so thap phan va so 0 dung dau nhu trong file, kieu dau ra do plugin suy.
    """
    encoding, delimiter = sniff.sniff_file(path, encoding, delimiter)
    dec_comma = detect_decimal_comma(path, encoding, delimiter)
    uri = delimited_uri(path, encoding, delimiter, dec_comma, detect_types)
    layer = QgsVectorLayer(uri, name or os.path.splitext(os.path.basename(path))[0],
                           "delimitedtext")
    if not layer.isValid():
        raise ValueError(u"QGIS không đọc được file CSV %s (bảng mã %s, phân cách %r)."
                         % (path, encoding, delimiter))
    _mark(layer, path, encoding, delimiter, dec_comma)
    return CsvOpen(path, encoding, delimiter, dec_comma, layer)


def _mark(layer, path, encoding, delimiter, dec_comma):
    layer.setCustomProperty(PROP_CSV, path)
    layer.setCustomProperty(PROP_ENCODING, encoding)
    layer.setCustomProperty(PROP_DELIMITER, delimiter)
    layer.setCustomProperty(PROP_DECIMAL_COMMA, "1" if dec_comma else "0")


def reopen_csv(layer, encoding=None, delimiter=None):
    """Doi bang ma / dau phan cach cua lop CSV do plugin mo (giu nguyen lop)."""
    path = layer.customProperty(PROP_CSV)
    if not path:
        raise ValueError(u"Lớp này không do plugin mở từ CSV.")
    encoding, delimiter = sniff.sniff_file(path, encoding, delimiter)
    dec_comma = detect_decimal_comma(path, encoding, delimiter)
    uri = delimited_uri(path, encoding, delimiter, dec_comma, False)
    layer.setDataSource(uri, layer.name(), "delimitedtext")
    _mark(layer, path, encoding, delimiter, dec_comma)
    return CsvOpen(path, encoding, delimiter, dec_comma, layer)


def csv_info_of(layer):
    """CsvOpen (khong kem lop) neu lop do plugin mo tu CSV, khong thi None."""
    if layer is None:
        return None
    try:
        path = layer.customProperty(PROP_CSV)
    except AttributeError:
        return None
    if not path:
        return None
    return CsvOpen(path, layer.customProperty(PROP_ENCODING),
                   layer.customProperty(PROP_DELIMITER),
                   layer.customProperty(PROP_DECIMAL_COMMA) == "1", layer)


def is_ogr_csv(layer):
    """Lop CSV do GDAL mo (keo-tha): moi cot la chuoi, bang ma co the sai."""
    try:
        if layer.providerType() != "ogr":
            return False
        src = layer.source().split("|")[0]
        return src.lower().endswith(CSV_EXTENSIONS)
    except AttributeError:
        return False


# ----------------------------------------------------------- gia tri -> chuoi
def is_null(value):
    if value is None:
        return True
    if isinstance(value, QVariant):
        return value.isNull()
    return False


def plain(value):
    """Bo lop QVariant (PyQGIS tra NULL duoi dang QVariant rong)."""
    if isinstance(value, QVariant):
        return None if value.isNull() else value.value()
    return value


def stringify(value, normalize=False):
    """Gia tri thuoc tinh QGIS -> chuoi (None neu rong). Dung de lap ho so."""
    value = plain(value)
    if value is None:
        return None
    if isinstance(value, str):
        return sniff.nfc(value) if normalize else value
    if isinstance(value, bool):
        return u"true" if value else u"false"
    if isinstance(value, int):
        return u"%d" % value
    if isinstance(value, float):
        if value != value:
            return None
        return repr(value)
    if isinstance(value, QDate):
        return value.toString("yyyy-MM-dd") if value.isValid() else None
    if isinstance(value, QDateTime):
        return value.toString(Qt.ISODate) if value.isValid() else None
    if isinstance(value, QTime):
        return value.toString("HH:mm:ss") if value.isValid() else None
    return u"%s" % value


def source_fields(source):
    return source.fields()


def iter_string_rows(source, limit=None, is_canceled=None, normalize=False):
    """Duyet nguon (QgsFeatureSource/QgsVectorLayer) -> list chuoi moi dong."""
    req = QgsFeatureRequest()
    req.setFlags(compat.REQUEST_NO_GEOMETRY)
    if limit:
        req.setLimit(int(limit))
    n = 0
    for feat in source.getFeatures(req):
        yield [stringify(v, normalize) for v in feat.attributes()]
        n += 1
        if is_canceled is not None and n % 2000 == 0 and is_canceled():
            return


def profile(source, name=u"", max_rows=50000, is_canceled=None, csv=None,
            fields=None, total=None):
    """(TableInfo, mau) cua mot nguon QGIS. csv: CsvOpen neu nguon la CSV.

    fields/total: truyen tu luong chinh khi source la QgsVectorLayerFeatureSource
    (chay nen) - doi tuong do khong co fields()/featureCount().
    """
    fields = fields if fields is not None else source.fields()
    header = sniff.clean_header([f.name() for f in fields])
    encoding = csv.encoding if csv else None
    normalize = encoding == "cp1258"
    rows = iter_string_rows(source, max_rows, is_canceled, normalize)
    info, sample = sniff.profile_rows(
        name, header, rows, max_rows, encoding, csv.delimiter if csv else None,
        is_canceled, bool(csv and csv.decimal_comma))
    if total is None:
        try:
            total = source.featureCount()
        except Exception:
            total = -1
    if total is not None and total > info.n_rows:
        info.truncated = True
    info.total_rows = total if total is not None and total >= 0 else info.n_rows
    return info, sample


def project_layer_by_source(path):
    """Lop CSV do plugin mo tu cung file nay trong du an hien tai (neu co)."""
    norm = os.path.normcase(os.path.abspath(path))
    for layer in QgsProject.instance().mapLayers().values():
        p = layer.customProperty(PROP_CSV)
        if p and os.path.normcase(os.path.abspath(p)) == norm:
            return layer
    return None


