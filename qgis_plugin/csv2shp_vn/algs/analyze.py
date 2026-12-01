# -*- coding: utf-8 -*-
"""Thuat toan 1 - Phan tich bang toa do: do cot X/Y, giai he toa do nguon.

Khong ghi lop nao. Tra ve bao cao (hien ngay trong nhat ky Processing va trong
bang dieu khien cua plugin, kem file .html neu chon) va cac dau ra noi thang
duoc sang thuat toan 2 trong Model: ten cot X/Y va he toa do nguon duoi dang
WKT2/EPSG (khong bao gio la chuoi PROJ - QGIS se ghep nham sang EPSG:5899).
"""
from __future__ import annotations

from qgis.core import (QgsProcessingOutputNumber, QgsProcessingOutputString,
                       QgsProcessingParameterFileDestination)

from ..qgisutil import analysis, compat, crsreg
from . import common as C
from .common import tr


class AnalyzeAlgorithm(C.VnAlgorithm):

    OUTPUT_HTML_FILE = "OUTPUT_HTML_FILE"
    X_COL, Y_COL, X_INDEX, Y_INDEX = "X_COL", "Y_COL", "X_INDEX", "Y_INDEX"
    LON_COL, LAT_COL = "LON_COL", "LAT_COL"
    SRC_CRS, SRC_CRS_LABEL, SRC_CRS_KEY = "SRC_CRS", "SRC_CRS_LABEL", "SRC_CRS_KEY"
    MATCH_RMS = "MATCH_RMS"
    N_COLUMNS, N_ROWS = "N_COLUMNS", "N_ROWS"
    ENCODING_USED, DELIMITER_USED = "ENCODING_USED", "DELIMITER_USED"

    def createInstance(self):
        return AnalyzeAlgorithm()

    def name(self):
        return "analyzecsv"

    def displayName(self):
        return tr(u"1. Phân tích bảng toạ độ (dò cột, giải hệ toạ độ)")

    def shortDescription(self):
        return tr(u"Dò cột X/Y theo miền giá trị và giải kinh tuyến trục từ chính dữ liệu.")

    def tags(self):
        return ["csv", "vn2000", "wgs84", "kinh tuyen truc", "rtk", "gnss", "phan tich"]

    def shortHelpString(self):
        return tr(
            u"<p>Quét một bảng toạ độ – file CSV, Excel, DBF hay lớp đã có trong dự án – "
            u"và trả về báo cáo: hồ sơ từng cột, cặp cột toạ độ, hệ toạ độ nguồn.</p>"
            u"<p><b>Dò cột theo miền giá trị, không tin tên cột.</b> Cột tên <i>lat</i> "
            u"chứa 2 334 464 thì đó là Northing, không phải vĩ độ.</p>"
            u"<p><b>Giải kinh tuyến trục.</b> Khi bảng có cả kinh/vĩ độ lẫn toạ độ mét, "
            u"công cụ thử mọi kinh tuyến trục × múi 3°/6° × hai kiểu datum (VN-2000 quốc "
            u"gia / WGS 84 TM) rồi chọn phương án tái lập đúng X/Y. Nếu bảng chỉ có X/Y, "
            u"công cụ dùng cột máy RTK ghi (vd. <code>WGS84:107.75:3</code>) nếu có.</p>"
            u"<p>Đầu ra <i>Hệ toạ độ nguồn</i> là WKT2/EPSG, nối thẳng được vào ô hệ toạ độ "
            u"của thuật toán 2 trong Model.</p>"
            u"<p>File CSV được đọc bằng trình đọc <i>delimitedtext</i> của QGIS; bảng mã và "
            u"dấu phân cách tự dò (chỉnh ở tham số nâng cao).</p>")

    def initAlgorithm(self, config=None):
        self.add_input(tr(u"Bảng/lớp chứa toạ độ (CSV, Excel, DBF, lớp trong dự án…)"))
        self.addParameter(QgsProcessingParameterFileDestination(
            self.OUTPUT_HTML_FILE, tr(u"Báo cáo phân tích (HTML)"),
            tr(u"HTML (*.html)"), optional=True, createByDefault=False))
        self.add_csv_options()
        for key, text in ((self.X_COL, u"Cột X (tên)"), (self.Y_COL, u"Cột Y (tên)"),
                          (self.LON_COL, u"Cột kinh độ (tên)"),
                          (self.LAT_COL, u"Cột vĩ độ (tên)"),
                          (self.SRC_CRS, u"Hệ toạ độ nguồn (WKT2/EPSG, dùng lại được)"),
                          (self.SRC_CRS_LABEL, u"Hệ toạ độ nguồn (mô tả)"),
                          (self.SRC_CRS_KEY, u"Hệ toạ độ nguồn (khoá dạng VN2000:105.75:3)"),
                          (self.ENCODING_USED, u"Bảng mã đã dùng"),
                          (self.DELIMITER_USED, u"Dấu phân cách đã dùng")):
            self.addOutput(QgsProcessingOutputString(key, tr(text)))
        for key, text in ((self.X_INDEX, u"Cột X (số thứ tự)"),
                          (self.Y_INDEX, u"Cột Y (số thứ tự)"),
                          (self.MATCH_RMS, u"Sai số khớp (m); -1 = không giải được"),
                          (self.N_COLUMNS, u"Số cột"), (self.N_ROWS, u"Số dòng đã quét")):
            self.addOutput(QgsProcessingOutputNumber(key, tr(text)))

    def processAlgorithm(self, parameters, context, feedback):
        data = self.open_input(parameters, context, feedback)
        feedback.setProgress(5)
        a = analysis.run(data.source, data.name, data.csv,
                         self.scan_rows(parameters, context), feedback.isCanceled,
                         context.transformContext())
        feedback.setProgress(80)
        info = a.info
        feedback.pushInfo(tr(u"%d cột · %s dòng đã quét") % (len(info.header), info.n_rows))
        for level, text in analysis.summary_lines(a):
            if level == "bad":
                compat.push_warning(feedback, text)
            else:
                feedback.pushInfo(u"  · " + text)

        chosen, crs = a.chosen, a.chosen_crs
        out = {self.X_COL: u"", self.Y_COL: u"", self.X_INDEX: -1, self.Y_INDEX: -1,
               self.LON_COL: a.geo.x_col.name if a.geo else u"",
               self.LAT_COL: a.geo.y_col.name if a.geo else u"",
               self.SRC_CRS: u"", self.SRC_CRS_LABEL: u"", self.SRC_CRS_KEY: u"",
               self.MATCH_RMS: -1.0,
               self.N_COLUMNS: len(info.header), self.N_ROWS: info.n_rows,
               self.ENCODING_USED: data.csv.encoding if data.csv else u"",
               self.DELIMITER_USED: data.csv.delimiter if data.csv else u""}
        if chosen is not None:
            out[self.X_COL], out[self.Y_COL] = chosen.x_col.name, chosen.y_col.name
            out[self.X_INDEX], out[self.Y_INDEX] = chosen.x_col.index, chosen.y_col.index
        if crs is not None:
            out[self.SRC_CRS] = crsreg.crs_token(crs)
            out[self.SRC_CRS_LABEL] = crs.label
            out[self.SRC_CRS_KEY] = crs.key
        if a.proj is not None and a.proj.best is not None:
            out[self.MATCH_RMS] = a.proj.best.rms

        rep = a.report
        html_path = self.parameterAsFileOutput(parameters, self.OUTPUT_HTML_FILE, context)
        if html_path:
            rep.write(html_path)
            feedback.pushInfo(tr(u"Báo cáo: %s") % html_path)
        compat.push_html(feedback, rep.body(), rep.text())
        out[self.OUTPUT_HTML_FILE] = html_path or u""
        feedback.setProgress(100)
        self.publish_later("report", {"title": rep.title, "html": rep.html(),
                                      "source": data.name, "results": dict(out)})
        return out
