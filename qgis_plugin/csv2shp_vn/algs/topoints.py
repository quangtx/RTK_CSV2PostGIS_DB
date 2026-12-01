# -*- coding: utf-8 -*-
"""Thuat toan 2 - Bang toa do -> lop diem, doi he toa do bang bo may cua QGIS.

Moi phep chuyen do QgsCoordinateTransform thuc hien, voi he toa do VN dung tu
WKT2 da kiem chung - nen con so ghi ra dung bang con so QGIS hien tren ban do.
Dau ra la feature sink chuan (Shapefile, GeoPackage, PostGIS, lop tam...).
Sau khi ghi, thuat toan doc lai lop va do sai so ca gia tri lan hien thi.
"""
from __future__ import annotations
import time

from qgis.core import (QgsCoordinateTransform,
                       QgsFeature, QgsField, QgsGeometry, QgsPointXY,
                       QgsProcessingException, QgsProcessingOutputNumber,
                       QgsProcessingOutputString, QgsProcessingParameterBoolean,
                       QgsProcessingParameterCrs, QgsProcessingParameterEnum,
                       QgsProcessingParameterFeatureSink,
                       QgsProcessingParameterField,
                       QgsProcessingParameterFieldMapping)
from qgis.PyQt.QtCore import QVariant

from ..core import detect, geodesy, sniff, vncrs
from ..core import schema as S
from ..qgisutil import compat, crsreg, fields as F, output as O
from . import common as C
from .common import tr

NAME_AUTO, NAME_DBF, NAME_KEEP = 0, 1, 2
NAME_LABELS = [tr(u"Tự động theo định dạng đầu ra (Shapefile: ≤10 ký tự, không dấu)"),
               tr(u"Luôn theo chuẩn DBF (≤10 ký tự, không dấu)"),
               tr(u"Giữ nguyên tên cột gốc")]
SHP_ENC = [("UTF-8", tr(u"UTF-8 – giữ dấu tiếng Việt (khuyên dùng)")),
           ("windows-1258", tr(u"Windows-1258 – bảng mã tiếng Việt cũ")),
           (None, tr(u"Theo ô đầu ra / thiết lập của QGIS"))]
TOL_WARN = 0.01          # m

# Tham so kieu 2.x (SRC_MODE/DST_MODE + chi so kinh tuyen) - van doc duoc
_LEGACY_MERIDIANS = [102.0, 102.17, 102.5, 103.0, 104.0, 104.5, 104.75, 105.0, 105.5,
                     105.75, 106.0, 106.25, 106.5, 107.0, 107.25, 107.5, 107.75,
                     108.0, 108.25, 108.5, 109.0]


class CsvToPointsAlgorithm(C.VnAlgorithm):

    X_FIELD, Y_FIELD = "X_FIELD", "Y_FIELD"
    SRC_CRS, DST_CRS = "SRC_CRS", "DST_CRS"
    FIELD_MAPPING = "FIELD_MAPPING"
    OUTPUT = "OUTPUT"
    ADD_XY, NAME_MODE, SHP_ENCODING = "ADD_XY", "NAME_MODE", "SHP_ENCODING"
    AUTO_TYPES, STRICT, VERIFY = "AUTO_TYPES", "STRICT", "VERIFY"

    SRC_CRS_USED, DST_CRS_USED = "SRC_CRS_USED", "DST_CRS_USED"
    SRC_CRS_OUT = "SRC_CRS_WKT"
    N_WRITTEN, N_SKIPPED = "N_WRITTEN", "N_SKIPPED"
    VALUE_ERROR, DISPLAY_ERROR, ATTR_ERRORS = "VALUE_ERROR", "DISPLAY_ERROR", "ATTR_ERRORS"

    def createInstance(self):
        return CsvToPointsAlgorithm()

    def name(self):
        return "csvtopoints"

    def displayName(self):
        return tr(u"2. Bảng toạ độ → lớp điểm (VN-2000 / WGS 84 TM)")

    def shortDescription(self):
        return tr(u"Tạo lớp điểm từ bảng toạ độ, đổi hệ toạ độ bằng bộ máy của QGIS và "
                  u"tự kiểm tra kết quả.")

    def tags(self):
        return ["csv", "diem", "points", "vn2000", "wgs84", "rtk", "shapefile",
                "geopackage", "chuyen doi"]

    def shortHelpString(self):
        return tr(
            u"<p>Tạo lớp điểm từ bảng toạ độ (CSV, Excel, DBF, lớp trong dự án) và đổi hệ "
            u"toạ độ. Đầu ra tuỳ chọn: GeoPackage, Shapefile, PostGIS, lớp tạm…</p>"
            u"<p><b>Cột X / Y</b> và <b>Hệ toạ độ NGUỒN</b> để trống thì công cụ tự dò "
            u"(như thuật toán 1). Hệ <b>VN-2000 / TM-3 … (QĐ05/2007)</b> và <b>WGS 84 / "
            u"TM-3 … (máy RTK)</b> có sẵn trong hộp chọn hệ toạ độ – gõ “VN-2000” hoặc "
            u"“107-45” để lọc.</p>"
            u"<p><b>VN-2000 quốc gia</b> (7 tham số dịch datum) khác <b>WGS 84 TM</b> (kiểu "
            u"máy RTK xuất) khoảng 190–230 m.</p>"
            u"<p><b>Trường thuộc tính</b>: bảng sửa trường của QGIS – đổi tên, đổi kiểu, "
            u"bỏ cột, thêm trường hằng số (<code>'RTK Hải Phòng'</code>) hay biểu thức.</p>"
            u"<p>Shapefile: tên trường tự rút gọn ≤10 ký tự, ghi UTF-8, và file .prj giữ "
            u"7 tham số dịch datum. Sau khi ghi, công cụ đọc lại lớp và đo sai số.</p>")

    # ------------------------------------------------------------------
    def initAlgorithm(self, config=None):
        self.add_input(tr(u"Bảng/lớp chứa toạ độ (CSV, Excel, DBF, lớp trong dự án…)"))
        self.addParameter(QgsProcessingParameterField(
            self.X_FIELD, tr(u"Cột X / kinh độ / Easting (trống = tự dò)"),
            parentLayerParameterName=self.INPUT, type=compat.FIELD_ANY, optional=True))
        self.addParameter(QgsProcessingParameterField(
            self.Y_FIELD, tr(u"Cột Y / vĩ độ / Northing (trống = tự dò)"),
            parentLayerParameterName=self.INPUT, type=compat.FIELD_ANY, optional=True))
        self.addParameter(QgsProcessingParameterCrs(
            self.SRC_CRS, tr(u"Hệ toạ độ NGUỒN của X/Y (trống = tự dò từ dữ liệu)"),
            optional=True))
        self.addParameter(QgsProcessingParameterCrs(
            self.DST_CRS, tr(u"Hệ toạ độ ĐẦU RA")))
        self.addParameter(QgsProcessingParameterFieldMapping(
            self.FIELD_MAPPING, tr(u"Trường thuộc tính (trống = giữ tất cả, tự nhận kiểu)"),
            parentLayerParameterName=self.INPUT, optional=True))
        self.addParameter(QgsProcessingParameterFeatureSink(
            self.OUTPUT, tr(u"Lớp điểm đầu ra"), type=compat.SOURCE_VECTOR_POINT))

        adv = [
            QgsProcessingParameterBoolean(
                self.ADD_XY, tr(u"Thêm 2 trường toạ độ theo hệ đầu ra"), defaultValue=False),
            QgsProcessingParameterEnum(
                self.NAME_MODE, tr(u"Quy tắc đặt tên trường"), options=NAME_LABELS,
                defaultValue=NAME_AUTO),
            QgsProcessingParameterEnum(
                self.SHP_ENCODING, tr(u"Bảng mã khi ghi Shapefile"),
                options=[label for _, label in SHP_ENC], defaultValue=0),
            QgsProcessingParameterBoolean(
                self.AUTO_TYPES, tr(u"Tự nhận kiểu số/ngày cho cột lấy nguyên từ nguồn"),
                defaultValue=True),
            QgsProcessingParameterBoolean(
                self.STRICT, tr(u"Dừng nếu kiểm tra hệ toạ độ báo lỗi"), defaultValue=False),
            QgsProcessingParameterBoolean(
                self.VERIFY, tr(u"Đọc lại lớp sau khi ghi để đo sai số"), defaultValue=True),
        ]
        compat.mark_advanced(*adv)
        for p in adv:
            self.addParameter(p)
        self.add_csv_options()

        for key, text in ((self.SRC_CRS_USED, u"Hệ toạ độ nguồn đã dùng"),
                          (self.SRC_CRS_OUT, u"Hệ toạ độ nguồn (WKT2/EPSG)"),
                          (self.DST_CRS_USED, u"Hệ toạ độ đầu ra đã dùng")):
            self.addOutput(QgsProcessingOutputString(key, tr(text)))
        for key, text in ((self.N_WRITTEN, u"Số điểm đã ghi"),
                          (self.N_SKIPPED, u"Số dòng bị bỏ"),
                          (self.VALUE_ERROR, u"Sai số giá trị lớn nhất (m); -1 = không đo"),
                          (self.DISPLAY_ERROR, u"Sai số hiển thị lớn nhất (m); -1 = không đo"),
                          (self.ATTR_ERRORS, u"Số giá trị thuộc tính đọc lại khác đã ghi; -1 = không đo")):
            self.addOutput(QgsProcessingOutputNumber(key, tr(text)))

    def checkParameterValues(self, parameters, context):
        params = self._legacy(dict(parameters), None)
        return super().checkParameterValues(params, context)

    # ------------------------------------------------------------------
    def processAlgorithm(self, parameters, context, feedback):
        t0 = time.time()
        parameters = self._legacy(dict(parameters), feedback)
        data = self.open_input(parameters, context, feedback)
        info, sample = self.profile(data, parameters, context, feedback)
        feedback.setProgress(3)

        xi, yi, src_crs, src_note = self._resolve_source(parameters, context, feedback,
                                                         data, info, sample)
        dst_crs = self._crs_param(parameters, self.DST_CRS, context, feedback)
        if dst_crs is None or not dst_crs.isValid():
            raise QgsProcessingException(tr(u"Chưa chọn hệ toạ độ đầu ra."))
        src_label, dst_label = crsreg.describe(src_crs), crsreg.describe(dst_crs)
        feedback.pushInfo(tr(u"Cột: X = %s · Y = %s") % (info.header[xi], info.header[yi]))
        feedback.pushInfo(tr(u"Từ  : %s%s") % (src_label, src_note))
        feedback.pushInfo(tr(u"Sang: %s") % dst_label)
        for note in filter(None, (crsreg.epsg_vn2000_note(src_crs),
                                  crsreg.epsg_vn2000_note(dst_crs))):
            feedback.pushInfo(u"  · " + note)

        xs = C.column_values(sample, xi, info.decimal_comma)
        ys = C.column_values(sample, yi, info.decimal_comma)
        center = C.centroid_lonlat(src_crs, xs, ys, context)
        self._check_crs(src_crs, dst_crs, center, parameters, context, feedback, xs, ys)

        # ----------------------------------------------------------- truong
        dbf = self._dbf_names(parameters, context, feedback)
        mapping = _mapping_value(parameters.get(self.FIELD_MAPPING))
        auto = self.parameterAsBool(parameters, self.AUTO_TYPES, context)
        if mapping:
            plans = F.plans_from_mapping(mapping, info, data.fields, auto, dbf)
        else:
            plans = F.inferred_plans(info, data.fields, dbf)
        renamed = F.finalize(plans, dbf)
        errs = F.validate(plans, dbf)
        if errs:
            raise QgsProcessingException(
                tr(u"Cấu hình trường chưa hợp lệ:\n- ") + u"\n- ".join(errs))
        for old, new in renamed:
            feedback.pushInfo(tr(u"   đổi tên trường: %s → %s") % (old, new))
        for p in plans:
            if p.note:
                feedback.pushInfo(u"   %s: %s" % (p.name, p.note))
        qfields = F.qgs_fields(plans)
        add_xy = self.parameterAsBool(parameters, self.ADD_XY, context)
        xy_names = self._xy_names(dst_crs, qfields, dbf) if add_xy else []
        for nm in xy_names:
            qfields.append(QgsField(nm, QVariant.Double, "double",
                                    20 if dbf else 0, 9 if dst_crs.isGeographic() else 4))

        # ------------------------------------------------------------ sink
        enc_choice = SHP_ENC[self.parameterAsEnum(parameters, self.SHP_ENCODING, context)][0]
        out_value = parameters.get(self.OUTPUT)
        if enc_choice and O.is_dbf_output(out_value):
            old = O.file_encoding(out_value)
            parameters = O.set_file_encoding(parameters, self.OUTPUT, enc_choice)
            if old and old.lower() != enc_choice.lower():
                feedback.pushInfo(tr(u"Bảng mã Shapefile: %s (thay cho %s của ô đầu ra).")
                                  % (enc_choice, old))
        O.ensure_dir(parameters.get(self.OUTPUT), feedback)
        sink, dest_id = self.parameterAsSink(parameters, self.OUTPUT, context, qfields,
                                             compat.WKB_POINT, dst_crs)
        if sink is None:
            raise QgsProcessingException(self.invalidSinkError(parameters, self.OUTPUT))

        # ----------------------------------------------------------- ghi
        xform = QgsCoordinateTransform(src_crs, dst_crs, context.transformContext())
        total = data.source.featureCount()
        verify = self.parameterAsBool(parameters, self.VERIFY, context)
        checker = O.Verifier(src_crs, dst_crs, context, total=total) if verify else None
        builder = F.RowBuilder(plans, data.fields,
                               self._expression_context(parameters, context, data),
                               data.normalize)
        decimal_comma = info.decimal_comma
        written = bad_coord = bad_xform = 0
        feat_out = QgsFeature(qfields)
        step = max(1, total // 200) if total and total > 0 else 500
        for n, feat in enumerate(data.source.getFeatures()):
            if n % step == 0:
                if feedback.isCanceled():
                    break
                if total > 0:
                    feedback.setProgress(5 + 85.0 * n / total)
            attrs = feat.attributes()
            x = _num(attrs[xi], decimal_comma)
            y = _num(attrs[yi], decimal_comma)
            if x is None or y is None:
                bad_coord += 1
                continue
            try:
                p = xform.transform(QgsPointXY(x, y))
            except Exception:
                bad_xform += 1
                continue
            if not (_finite(p.x()) and _finite(p.y())):
                bad_xform += 1
                continue
            values = builder.values(feat)
            if xy_names:
                values = values + [p.x(), p.y()]
            feat_out.setAttributes(values)
            feat_out.setGeometry(QgsGeometry.fromPointXY(p))
            if not sink.addFeature(feat_out, compat.SINK_FAST_INSERT):
                err = sink.lastError() if hasattr(sink, "lastError") else u""
                raise QgsProcessingException(
                    tr(u"Ghi đối tượng thứ %d thất bại. %s") % (written + 1, err))
            if checker is not None and checker.want(written):
                checker.add(written, x, y, p.x(), p.y(), values)
            written += 1
        canceled = feedback.isCanceled()
        del sink                     # dong file truoc khi sua .prj va doc lai

        # ----------------------------------------------------- sau khi ghi
        path = O.dest_file(dest_id)
        msg = O.fix_prj(path, dst_crs)
        if msg:
            feedback.pushInfo(msg)
        feedback.setProgress(93)

        value_err = display_err = -1.0
        attr_errors = -1
        if checker is not None and written and not canceled:
            v = checker.compute_value_error()
            layer, own = O.reopen(dest_id, context)
            d = checker.check_layer(layer, context, qfields)
            if own:
                del layer
            value_err = -1.0 if v is None else v
            display_err = -1.0 if d is None else d
            attr_errors = sum(checker.attr_errors.values()) if checker.attrs else -1
            self._report_verify(checker, feedback, parameters, context)

        feedback.setProgress(100)
        if canceled:
            compat.push_warning(feedback, tr(u"Đã huỷ – lớp đầu ra chỉ có %d điểm đầu tiên.")
                                % written)
        for name, cnt in sorted(builder.errors.items()):
            compat.push_warning(feedback, tr(u"Trường %s: %d giá trị không chuyển được kiểu "
                                             u"(để trống).") % (name, cnt))
        feedback.pushInfo(tr(u"Đã ghi %d điểm → %s (%.2f s)") % (written, dest_id,
                                                                 time.time() - t0))
        if bad_coord:
            feedback.pushInfo(tr(u"Bỏ %d dòng không đọc được toạ độ (rỗng/không phải số).")
                              % bad_coord)
        if bad_xform:
            compat.push_warning(feedback, tr(u"Bỏ %d dòng chuyển hệ toạ độ thất bại.")
                                % bad_xform)
        if written == 0:
            compat.push_warning(feedback, tr(u"Không ghi được điểm nào – kiểm tra cột X/Y."))

        result = {
            self.OUTPUT: dest_id,
            self.SRC_CRS_USED: src_label,
            self.SRC_CRS_OUT: _token(src_crs),
            self.DST_CRS_USED: dst_label,
            self.N_WRITTEN: written,
            self.N_SKIPPED: bad_coord + bad_xform,
            self.VALUE_ERROR: value_err,
            self.DISPLAY_ERROR: display_err,
            self.ATTR_ERRORS: attr_errors,
        }
        self.publish_later("converted", dict(result))
        return result

    # ----------------------------------------------------- tham so kieu 2.x
    def _legacy(self, parameters, feedback):
        """SRC_MODE/DST_MODE + chi so kinh tuyen cua ban 2.x -> SRC_CRS/DST_CRS."""
        def vn(prefix):
            try:
                lon0 = _LEGACY_MERIDIANS[int(parameters.get(prefix + "_MERIDIAN", 7))]
                zone = (3, 6)[int(parameters.get(prefix + "_ZONE", 0))]
                datum = (vncrs.DATUM_WGS84, vncrs.DATUM_VN2000)[
                    int(parameters.get(prefix + "_DATUM", 0))]
            except (IndexError, TypeError, ValueError):
                return None
            return crsreg.crs_token(vncrs.tm(datum, lon0, zone))

        used = False
        if "SRC_MODE" in parameters:
            used = True
            mode = int(parameters.get("SRC_MODE") or 0)
            if mode == 0:
                parameters[self.SRC_CRS] = None
            elif mode == 2:
                parameters[self.SRC_CRS] = vn("SRC")
        if "DST_MODE" in parameters:
            used = True
            if int(parameters.get("DST_MODE") or 0) == 1:
                parameters[self.DST_CRS] = vn("DST")
        if used and feedback is not None:
            feedback.pushInfo(tr(u"Đã đọc tham số kiểu bản 2.x (SRC_MODE/DST_MODE)."))
        if "FIELD_OVERRIDES" in parameters and feedback is not None:
            compat.push_warning(feedback, tr(
                u"FIELD_OVERRIDES (bản 2.x) không còn dùng – hãy dùng FIELD_MAPPING."))
        return parameters

    def _crs_param(self, parameters, name, context, feedback):
        raw = parameters.get(name)
        if raw is None or raw == u"":
            return None
        legacy = C.legacy_crs(raw)
        if legacy is not None:
            if feedback is not None:
                feedback.pushInfo(tr(u"Chuỗi PROJ “%s…” được dựng lại thành %s để QGIS không "
                                     u"ghép nhầm sang EPSG:5899.")
                                  % ((u"%s" % raw)[:40], legacy.name))
            return crsreg.crs_for(legacy)
        crs = C.crs_from_raw(raw)
        if crs is None:
            crs = self.parameterAsCrs(parameters, name, context)
        return crs if crs.isValid() else None

    # --------------------------------------------------- cot + he nguon
    def _resolve_source(self, parameters, context, feedback, data, info, sample):
        fields = data.fields
        xi = C.find_field(info, fields, self.parameterAsString(parameters, self.X_FIELD, context), u"X")
        yi = C.find_field(info, fields, self.parameterAsString(parameters, self.Y_FIELD, context), u"Y")
        src = self._crs_param(parameters, self.SRC_CRS, context, feedback)
        guesses = None
        if xi is None or yi is None or src is None:
            guesses, _ = detect.guess(info, sample)

        if xi is None or yi is None:
            if not guesses:
                raise QgsProcessingException(tr(
                    u"Không tự dò được cột toạ độ. Hãy chỉ định Cột X và Cột Y."))
            pick = guesses[0]
            if src is None:
                # uu tien cap toa do met ma he toa do da giai dung / co goi y
                pick = next((g for g in guesses if g.mode == "projected" and g.crs is not None
                             and (g.source == "hint" or g.best.verdict == "ok")),
                            guesses[0])
            xi = pick.x_col.index if xi is None else xi
            yi = pick.y_col.index if yi is None else yi
            feedback.pushInfo(tr(u"Tự dò cột: X = %s · Y = %s")
                              % (info.header[xi], info.header[yi]))
        if xi == yi:
            raise QgsProcessingException(tr(u"Cột X và cột Y không được trùng nhau."))

        note = u""
        if src is None:
            src, note = self._auto_crs(info, sample, xi, yi, guesses, feedback)
        return xi, yi, src, note

    def _auto_crs(self, info, sample, xi, yi, guesses, feedback):
        px, py = info.profiles[xi], info.profiles[yi]
        g = next((g for g in guesses if g.x_col.index == xi and g.y_col.index == yi), None)
        if g is not None and g.mode == "geographic":
            return crsreg.wgs84(), tr(u" (tự dò: kinh/vĩ độ)")
        if g is not None and g.crs is not None:
            for level, text in g.notes:
                feedback.pushInfo(u"  · " + text)
            how = tr(u"tự giải từ dữ liệu") if g.source == "solved" else \
                tr(u"theo cột máy ghi")
            if g.source == "solved" and g.best.verdict != "ok":
                raise QgsProcessingException(tr(
                    u"Tự dò hệ toạ độ nguồn không đạt (sai số %.3f m). Hãy chọn hệ toạ độ "
                    u"nguồn thủ công.") % g.best.rms)
            return crsreg.crs_for(g.crs), u" (%s)" % how
        # cot nguoi dung chi dinh: kinh/vi do?
        if (px.vmin is not None and py.vmin is not None
                and -180 <= px.vmin <= px.vmax <= 180 and -90 <= py.vmin <= py.vmax <= 90):
            return crsreg.wgs84(), tr(u" (tự dò: kinh/vĩ độ)")
        geo = next((gg for gg in guesses if gg.mode == "geographic"), None)
        if geo is not None:
            dc = info.decimal_comma
            res = detect.solve_meridian(C.column_values(sample, geo.x_col.index, dc),
                                        C.column_values(sample, geo.y_col.index, dc),
                                        C.column_values(sample, xi, dc),
                                        C.column_values(sample, yi, dc))
            if res and res[0].verdict == "ok":
                feedback.pushInfo(tr(u"  · Tự giải từ dữ liệu: %s, sai số %.4f m")
                                  % (res[0].crs.label, res[0].rms))
                return crsreg.crs_for(res[0].crs), tr(u" (tự giải từ dữ liệu)")
        hint = detect.find_crs_hint(info)
        if hint is not None:
            return crsreg.crs_for(hint.crs), tr(u" (theo cột “%s”)") % hint.column.name
        raise QgsProcessingException(tr(
            u"Không tự dò được hệ toạ độ nguồn: bảng cần có cả kinh/vĩ độ lẫn toạ độ mét "
            u"(hoặc cột máy ghi dạng WGS84:107.75:3). Hãy chọn hệ toạ độ nguồn."))

    def _check_crs(self, src, dst, center, parameters, context, feedback, xs, ys):
        """Kiem chung he toa do bang so truoc khi ghi."""
        strict = self.parameterAsBool(parameters, self.STRICT, context)
        problems = []
        lon, lat = center if center else (None, None)
        for crs, role in ((src, tr(u"nguồn")), (dst, tr(u"đầu ra"))):
            d = crsreg.identify(crs)
            if d is None:
                continue
            ok, err = crsreg.check(d, crs, lon, lat)
            if not ok:
                raise QgsProcessingException(tr(
                    u"QGIS tính hệ %s (%s) lệch %s m so với định nghĩa – dừng để không ghi "
                    u"ra lớp sai.") % (role, d.name, u"?" if err is None else u"%.3f" % err))
        # kiem tra nguoc du lieu nguon
        if not src.isGeographic():
            d = crsreg.identify(src)
            vals = [(x, y) for x, y in zip(xs, ys) if x is not None and y is not None]
            if d is not None:
                problems = detect.validate_projected(d, [v[0] for v in vals],
                                                     [v[1] for v in vals])
            elif vals:
                lons, lats = C.lonlat_sample(src, [v[0] for v in vals],
                                             [v[1] for v in vals], context)
                problems = detect.check_lonlat(lons, lats)
        else:
            lons = [x for x in xs if x is not None]
            lats = [y for y in ys if y is not None]
            if lons:
                problems = detect.check_lonlat(lons, lats)
        for w in problems:
            compat.push_warning(feedback, tr(u"CẢNH BÁO: ") + w)
        if problems and strict:
            raise QgsProcessingException(tr(
                u"Kiểm tra hệ toạ độ nguồn không đạt (đang bật chế độ dừng khi có lỗi):\n- ")
                + u"\n- ".join(problems))
        # dich datum du kien
        ds, dd = crsreg.identify(src), crsreg.identify(dst)
        datum_s = ds.datum if ds else (vncrs.DATUM_WGS84 if src.authid() == "EPSG:4326" else None)
        datum_d = dd.datum if dd else (vncrs.DATUM_WGS84 if dst.authid() == "EPSG:4326" else None)
        if center and datum_s and datum_d and datum_s != datum_d:
            wlon, wlat = center
            a = vncrs.VnCrs("geog", vncrs.DATUM_VN2000).forward(wlon, wlat)
            shift = geodesy.metres_between(wlon, wlat, a[0], a[1])
            feedback.pushInfo(tr(u"Có dịch datum %s → %s: cùng một điểm, toạ độ hai hệ chênh "
                                 u"khoảng %.1f m tại khu đo – đúng như mong đợi.")
                              % (vncrs.DATUM_SHORT[datum_s], vncrs.DATUM_SHORT[datum_d], shift))

    def _expression_context(self, parameters, context, data):
        """Ngu canh bieu thuc cho bang Field mapping (co ca lop CSV tu mo)."""
        from qgis.core import QgsExpressionContextUtils, QgsProcessingFeatureSource
        if isinstance(data.source, QgsProcessingFeatureSource):
            ctx = self.createExpressionContext(parameters, context, data.source)
        else:
            ctx = self.createExpressionContext(parameters, context)
            try:
                ctx.appendScope(QgsExpressionContextUtils.layerScope(data.source))
            except TypeError:
                pass
        ctx.setFields(data.fields)
        return ctx

    # ------------------------------------------------------------- ten
    def _dbf_names(self, parameters, context, feedback):
        mode = self.parameterAsEnum(parameters, self.NAME_MODE, context)
        if mode == NAME_DBF:
            return True
        if mode == NAME_KEEP:
            return False
        is_dbf = O.is_dbf_output(parameters.get(self.OUTPUT))
        feedback.pushInfo(tr(u"Tên trường: %s") % (
            tr(u"theo chuẩn DBF vì đầu ra là Shapefile") if is_dbf
            else tr(u"giữ nguyên tên gốc")))
        return is_dbf

    @staticmethod
    def _xy_names(dst, qfields, dbf):
        base = (u"lon", u"lat") if dst.isGeographic() else (u"x", u"y")
        taken = {qfields.at(i).name().lower() for i in range(qfields.count())}
        out = []
        for name in base:
            cand, n = name, 1
            while cand.lower() in taken:
                cand = u"%s_%d" % (name, n)
                n += 1
            if dbf:
                cand = cand[:S.DBF_NAME_LEN]
            taken.add(cand.lower())
            out.append(cand)
        return out

    def _report_verify(self, checker, feedback, parameters, context):
        strict = self.parameterAsBool(parameters, self.STRICT, context)
        parts = []
        bad = False
        if checker.attr_errors:
            text = tr(u"Đọc lại lớp: giá trị thuộc tính KHÁC giá trị đã ghi ở %s. Có thể độ "
                      u"rộng trường quá nhỏ (Shapefile) – hãy tăng độ rộng hoặc dùng "
                      u"GeoPackage.") % u", ".join(
                u"%s (%d)" % kv for kv in sorted(checker.attr_errors.items()))
            if strict:
                raise QgsProcessingException(text)
            compat.push_warning(feedback, text)
        if checker.value_err is not None:
            parts.append(tr(u"giá trị %.4f m") % checker.value_err)
            bad = bad or checker.value_err > TOL_WARN
        if checker.display_err is not None:
            parts.append(tr(u"hiển thị %.4f m") % checker.display_err)
            bad = bad or checker.display_err > TOL_WARN
        if not parts:
            feedback.pushInfo(tr(u"Tự kiểm tra: không đọc lại được lớp (%s).") % checker.note)
            return
        text = tr(u"Tự kiểm tra %d điểm: sai số lớn nhất %s.") % (
            max(checker.n_checked, len(checker.samples)), u", ".join(parts))
        if not bad:
            feedback.pushInfo(u"✔ " + text)
            return
        text += tr(u" Lớp kết quả KHÔNG khớp kinh/vĩ độ gốc – kiểm tra lại hệ toạ độ.")
        if strict:
            raise QgsProcessingException(text)
        compat.push_warning(feedback, text)


def _mapping_value(value):
    """Gia tri tham so FIELD_MAPPING -> list dict (co the rong)."""
    if not value:
        return []
    if isinstance(value, dict):
        return [value]
    try:
        return [m for m in value if isinstance(m, dict)]
    except TypeError:
        return []


def _num(value, decimal_comma):
    if hasattr(value, "isNull"):
        value = None if value.isNull() else value.value()
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        v = float(value)
        return v if v == v else None
    return sniff.to_float(value, decimal_comma)


def _finite(v):
    return v == v and abs(v) < 1e30


def _token(crs):
    d = crsreg.identify(crs)
    if d is not None:
        return crsreg.crs_token(d)
    auth = crs.authid() or u""
    if auth.upper().startswith("EPSG:"):
        return auth
    return crs.toWkt(compat.WKT2_2019)



