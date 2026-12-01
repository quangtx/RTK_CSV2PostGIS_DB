# -*- coding: utf-8 -*-
"""Thuat toan 3 - Giai kinh tuyen truc tu mot lop da co trong du an.

Tinh huong that: so do dia chinh / file may RTK da nap vao QGIS, bang thuoc
tinh co san hai cot X, Y do may ghi, nhung khong ai nho lo do dung kinh tuyen
truc nao. Neu co kinh/vi do (cot rieng, hoac hinh hoc o mot he da biet) thi
giai duoc bang chinh du lieu.
"""
from __future__ import annotations

from qgis.core import (QgsCoordinateTransform,
                       QgsFeatureRequest, QgsProcessingException,
                       QgsProcessingOutputNumber, QgsProcessingOutputString,
                       QgsProcessingParameterEnum, QgsProcessingParameterField,
                       QgsProcessingParameterFileDestination,
                       QgsProcessingParameterNumber)

from ..core import detect, sniff, vncrs
from ..qgisutil import compat, crsreg
from ..qgisutil import report as R
from ..qgisutil.source import plain
from . import common as C
from .common import tr

ZONE_LABELS = [tr(u"Cả 3° và 6°"), u"3°", u"6°"]
ZONE_SETS = [(3, 6), (3,), (6,)]
DATUM_LABELS = [tr(u"Cả hai kiểu"), vncrs.DATUM_LABELS[vncrs.DATUM_WGS84],
                vncrs.DATUM_LABELS[vncrs.DATUM_VN2000]]
DATUM_SETS = [(vncrs.DATUM_WGS84, vncrs.DATUM_VN2000), (vncrs.DATUM_WGS84,),
              (vncrs.DATUM_VN2000,)]


class SolveMeridianAlgorithm(C.VnAlgorithm):

    X_FIELD, Y_FIELD = "X_FIELD", "Y_FIELD"
    LON_FIELD, LAT_FIELD = "LON_FIELD", "LAT_FIELD"
    ZONES, DATUMS, MAX_POINTS = "ZONES", "DATUMS", "MAX_POINTS"
    OUTPUT_HTML_FILE = "OUTPUT_HTML_FILE"

    BEST_CRS, BEST_CRS_LABEL, BEST_CRS_KEY = "BEST_CRS", "BEST_CRS_LABEL", "BEST_CRS_KEY"
    RMS, CENTERED_RMS, QGIS_RMS = "RMS", "CENTERED_RMS", "QGIS_RMS"
    N_POINTS = "N_POINTS"

    def createInstance(self):
        return SolveMeridianAlgorithm()

    def name(self):
        return "solvemeridian"

    def displayName(self):
        return tr(u"3. Giải kinh tuyến trục từ lớp có sẵn")

    def shortDescription(self):
        return tr(u"Lớp có trường X/Y do máy đo ghi: lô dữ liệu dùng kinh tuyến trục, "
                  u"múi và datum nào?")

    def tags(self):
        return ["kinh tuyen truc", "vn2000", "wgs84", "mui chieu", "meridian"]

    def shortHelpString(self):
        return tr(
            u"<p>Cho một lớp có <b>hai trường X, Y do máy đo ghi</b>, trả lời: <i>lô dữ "
            u"liệu này dùng kinh tuyến trục, múi và datum nào?</i></p>"
            u"<p>Lấy kinh/vĩ độ của từng điểm, chiếu sang mọi kinh tuyến trục × múi 3°/6° "
            u"× 2 kiểu datum, so với X/Y trong bảng. Phương án tái lập đúng X/Y là phương "
            u"án đúng – sai số tính bằng mét. QGIS tính lại phương án thắng để xác nhận.</p>"
            u"<p><b>Kinh/vĩ độ</b>: để trống hai ô thì lấy từ hình học của lớp (lớp phải có "
            u"hệ toạ độ đúng). Trường có thể là số hoặc chuỗi.</p>"
            u"<p>Đầu ra <i>Hệ toạ độ khớp nhất</i> (WKT2/EPSG) dán thẳng được vào ô hệ toạ "
            u"độ của thuật toán 2; hệ này cũng có sẵn trong hộp chọn hệ toạ độ của QGIS.</p>")

    def initAlgorithm(self, config=None):
        self.add_input(tr(u"Lớp nguồn"))
        for key, text, opt in (
                (self.X_FIELD, u"Trường X / Easting (máy đo ghi)", False),
                (self.Y_FIELD, u"Trường Y / Northing (máy đo ghi)", False),
                (self.LON_FIELD, u"Trường kinh độ (trống = lấy từ hình học)", True),
                (self.LAT_FIELD, u"Trường vĩ độ (trống = lấy từ hình học)", True)):
            self.addParameter(QgsProcessingParameterField(
                key, tr(text), parentLayerParameterName=self.INPUT,
                type=compat.FIELD_ANY, optional=opt))
        self.addParameter(QgsProcessingParameterFileDestination(
            self.OUTPUT_HTML_FILE, tr(u"Báo cáo xếp hạng (HTML)"), tr(u"HTML (*.html)"),
            optional=True, createByDefault=False))
        adv = [
            QgsProcessingParameterEnum(self.ZONES, tr(u"Bề rộng múi cần thử"),
                                       options=ZONE_LABELS, defaultValue=0),
            QgsProcessingParameterEnum(self.DATUMS, tr(u"Kiểu datum cần thử"),
                                       options=DATUM_LABELS, defaultValue=0),
            QgsProcessingParameterNumber(self.MAX_POINTS, tr(u"Số điểm lấy mẫu"),
                                         type=compat.NUMBER_INTEGER, defaultValue=500,
                                         minValue=3),
        ]
        compat.mark_advanced(*adv)
        for p in adv:
            self.addParameter(p)
        for key, text in ((self.BEST_CRS, u"Hệ toạ độ khớp nhất (WKT2/EPSG)"),
                          (self.BEST_CRS_LABEL, u"Hệ toạ độ khớp nhất (mô tả)"),
                          (self.BEST_CRS_KEY, u"Hệ toạ độ khớp nhất (khoá)")):
            self.addOutput(QgsProcessingOutputString(key, tr(text)))
        for key, text in ((self.RMS, u"Sai số khớp (m)"),
                          (self.CENTERED_RMS, u"Sai số sau khi trừ lệch đều (m)"),
                          (self.QGIS_RMS, u"Sai số khi QGIS tính lại (m)"),
                          (self.N_POINTS, u"Số điểm đã dùng")):
            self.addOutput(QgsProcessingOutputNumber(key, tr(text)))

    def processAlgorithm(self, parameters, context, feedback):
        source = self.parameterAsSource(parameters, self.INPUT, context)
        if source is None:
            raise QgsProcessingException(self.invalidSourceError(parameters, self.INPUT))
        fx = self.parameterAsString(parameters, self.X_FIELD, context)
        fy = self.parameterAsString(parameters, self.Y_FIELD, context)
        flon = self.parameterAsString(parameters, self.LON_FIELD, context)
        flat = self.parameterAsString(parameters, self.LAT_FIELD, context)
        use_geom = not (flon and flat)
        limit = self.parameterAsInt(parameters, self.MAX_POINTS, context)
        lons, lats, xs, ys = self._collect(source, context, feedback, fx, fy, flon, flat,
                                           use_geom, limit)
        if len(xs) < 3:
            raise QgsProcessingException(tr(
                u"Chỉ lấy được %d điểm hợp lệ, cần tối thiểu 3. Kiểm tra các trường đã chọn "
                u"có rỗng hoặc không phải số không.") % len(xs))
        feedback.pushInfo(tr(u"Dùng %d điểm để giải.") % len(xs))
        feedback.setProgress(40)

        zones = ZONE_SETS[self.parameterAsEnum(parameters, self.ZONES, context)]
        datums = DATUM_SETS[self.parameterAsEnum(parameters, self.DATUMS, context)]
        results = detect.solve_meridian(lons, lats, xs, ys, zones=zones, datums=datums)
        if not results:
            raise QgsProcessingException(tr(u"Không thử được phương án nào."))
        best = results[0]
        qrms = C.confirm_with_qgis(best.crs, lons, lats, xs, ys, context)
        feedback.setProgress(85)
        feedback.pushInfo(tr(u"Khớp nhất: %s") % best.crs.label)
        feedback.pushInfo(tr(u"Sai số so với X/Y trong bảng = %.4f m; QGIS tính lại = %s")
                          % (best.rms, u"—" if qrms is None else u"%.4f m" % qrms))

        name = source.sourceName() if hasattr(source, "sourceName") else u""
        rep = R.Report(tr(u"Giải kinh tuyến trục"), name)
        rep.kv([
            (tr(u"Số điểm đã dùng"), u"%d" % len(xs)),
            (tr(u"Kinh/vĩ độ lấy từ"),
             tr(u"hình học của lớp (%s)") % R.esc(crsreg.describe(source.sourceCrs()))
             if use_geom else tr(u"trường %s / %s") % (R.esc(flon), R.esc(flat))),
            (tr(u"Trường X / Y đối chiếu"),
             u"<code>%s</code> / <code>%s</code>" % (R.esc(fx), R.esc(fy))),
        ])
        rep.h(tr(u"Kết luận"))
        verdict = best.verdict
        if verdict == "ok":
            rep.banner(tr(u"<b>%s</b><br>Sai số khớp %s – tái lập đúng X/Y trong bảng, kết "
                          u"luận đáng tin cậy.") % (R.crs_cell(best.crs), R.metres(best.rms)),
                       "ok")
        elif verdict == "shifted":
            rep.banner(tr(u"<b>Đúng kinh tuyến trục và bề rộng múi, nhưng gốc toạ độ lệch đều "
                          u"dX = %.3f m, dY = %.3f m.</b><br>Dấu hiệu của sai datum (VN-2000 "
                          u"quốc gia ↔ WGS 84 TM lệch 190–230 m) hoặc sai false easting/"
                          u"northing. Phương án gần nhất: %s")
                       % (best.dx, best.dy, R.esc(best.crs.label)), "warn")
        else:
            rep.banner(tr(u"<b>Chưa phương án nào khớp tốt</b> – sai số phân tán %.3f m sau "
                          u"khi trừ lệch đều. X/Y trong bảng có thể không phải toạ độ TM Việt "
                          u"Nam, hoặc kinh/vĩ độ lấy sai nguồn.") % best.centered, "bad")
            compat.push_warning(feedback, tr(u"Không phương án nào khớp tốt (phân tán %.3f m).")
                                % best.centered)
        if qrms is not None:
            agree = abs(qrms - best.rms) < 0.001 or qrms < 0.001
            rep.banner(tr(u"QGIS tính lại bằng hệ toạ độ đã đăng ký: sai số %s (%s).")
                       % (R.metres(qrms), tr(u"khớp công thức") if agree
                          else tr(u"KHÁC công thức")), "ok" if agree else "bad")
        rep.h(tr(u"Xếp hạng"))
        R.add_solution_table(rep, results, limit=12)
        R.trap_banner(rep)

        html_path = self.parameterAsFileOutput(parameters, self.OUTPUT_HTML_FILE, context)
        if html_path:
            rep.write(html_path)
            feedback.pushInfo(tr(u"Báo cáo: %s") % html_path)
        compat.push_html(feedback, rep.body(), rep.text())
        out = {
            self.OUTPUT_HTML_FILE: html_path or u"",
            self.BEST_CRS: crsreg.crs_token(best.crs),
            self.BEST_CRS_LABEL: best.crs.label,
            self.BEST_CRS_KEY: best.crs.key,
            self.RMS: best.rms,
            self.CENTERED_RMS: best.centered,
            self.QGIS_RMS: -1.0 if qrms is None else qrms,
            self.N_POINTS: len(xs),
        }
        self.publish_later("report", {"title": rep.title, "html": rep.html(),
                                      "source": name, "results": dict(out)})
        return out

    def _collect(self, source, context, feedback, fx, fy, flon, flat, use_geom, limit):
        """Lay mau (lon, lat, x, y) rai deu tren ca lop."""
        n_total = source.featureCount()
        step = max(1, n_total // limit) if n_total > limit > 0 else 1
        fields = source.fields()
        ix, iy = fields.lookupField(fx), fields.lookupField(fy)
        ilon = fields.lookupField(flon) if flon else -1
        ilat = fields.lookupField(flat) if flat else -1
        if ix < 0 or iy < 0 or (not use_geom and (ilon < 0 or ilat < 0)):
            raise QgsProcessingException(tr(u"Không tìm thấy trường đã chọn trong lớp."))
        xform = None
        req = QgsFeatureRequest()
        if use_geom:
            crs = source.sourceCrs()
            if not crs.isValid():
                raise QgsProcessingException(tr(
                    u"Lớp không có hệ toạ độ hợp lệ nên không lấy được kinh/vĩ độ từ hình "
                    u"học. Hãy chọn trường kinh độ và vĩ độ."))
            xform = QgsCoordinateTransform(crs, crsreg.wgs84(),
                                           context.transformContext())
        else:
            req.setFlags(compat.REQUEST_NO_GEOMETRY)
        lons, lats, xs, ys = [], [], [], []
        skipped = 0
        for i, feat in enumerate(source.getFeatures(req)):
            if feedback.isCanceled():
                break
            if i % step:
                continue
            if len(xs) >= limit:
                break
            attrs = feat.attributes()
            x = sniff.to_float(plain(attrs[ix]))
            y = sniff.to_float(plain(attrs[iy]))
            if x is None or y is None:
                continue
            if use_geom:
                g = feat.geometry()
                if g is None or g.isEmpty():
                    skipped += 1
                    continue
                try:
                    p = xform.transform(g.centroid().asPoint())
                except Exception:
                    skipped += 1
                    continue
                lon, lat = p.x(), p.y()
            else:
                lon = sniff.to_float(plain(attrs[ilon]))
                lat = sniff.to_float(plain(attrs[ilat]))
                if lon is None or lat is None:
                    continue
            if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                continue
            lons.append(lon)
            lats.append(lat)
            xs.append(x)
            ys.append(y)
        if skipped:
            feedback.pushInfo(tr(u"Bỏ %d đối tượng không có hình học dùng được.") % skipped)
        return lons, lats, xs, ys
