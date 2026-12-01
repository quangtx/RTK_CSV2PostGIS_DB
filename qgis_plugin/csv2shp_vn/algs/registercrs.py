# -*- coding: utf-8 -*-
"""Thuat toan 4 - Dang ky / go cac he toa do Viet Nam trong QGIS.

Plugin tu dang ky khi nap. Thuat toan nay de lam lai bang tay, hoac de cai
dat hang loat may bang qgis_process:
    qgis_process run csv2shp_vn:registercrs --ACTION=0
"""
from __future__ import annotations

from qgis.core import (QgsProcessingOutputNumber, QgsProcessingParameterBoolean,
                       QgsProcessingParameterEnum)

from ..core import vncrs
from ..qgisutil import compat, crsreg
from . import common as C
from .common import tr

ACTIONS = [tr(u"Thêm / cập nhật danh mục hệ toạ độ Việt Nam"),
           tr(u"Gỡ các hệ toạ độ do plugin đã thêm")]


class RegisterCrsAlgorithm(C.VnAlgorithm):

    ACTION, FORCE = "ACTION", "FORCE"
    N_ADDED, N_UPDATED, N_SAME = "N_ADDED", "N_UPDATED", "N_SAME"
    N_REMOVED, N_FAILED = "N_REMOVED", "N_FAILED"

    def createInstance(self):
        return RegisterCrsAlgorithm()

    def name(self):
        return "registercrs"

    def displayName(self):
        return tr(u"4. Đăng ký hệ toạ độ VN-2000 / WGS 84 TM vào QGIS")

    def shortDescription(self):
        return tr(u"Thêm các múi VN-2000 (QĐ05/2007) và WGS 84 TM vào danh sách hệ toạ "
                  u"độ của QGIS.")

    def flags(self):
        return super().flags() | compat.ALG_NO_THREADING

    def shortHelpString(self):
        items = u"".join(u"<li>%s</li>" % t for t in (
            tr(u"VN-2000 / TM-3 cho %d kinh tuyến trục (TT 973/2001 + lưới quốc gia), "
               u"7 tham số QĐ 05/2007") % len(vncrs.TM3_MERIDIANS),
            tr(u"VN-2000 / TM-6 kinh tuyến 105° và 111°"),
            tr(u"VN-2000 kinh/vĩ độ"),
            tr(u"WGS 84 / TM-3 (kiểu máy RTK) cho %d kinh tuyến trục")
            % len(vncrs.TM3_MERIDIANS)))
        return tr(
            u"<p>Thêm vào mục <i>User-defined Coordinate Reference Systems</i> của QGIS:"
            u"</p><ul>%s</ul><p>Sau đó mọi hộp chọn hệ toạ độ của QGIS (dự án, lớp, "
            u"Reproject, Add Delimited Text…) đều có các hệ này – gõ “VN-2000” hoặc "
            u"“107-45” để lọc. Mỗi hệ được chiếu thử và so với công thức độc lập trước khi "
            u"thêm; hệ nào QGIS tính lệch quá 1 mm sẽ không được thêm.</p>"
            u"<p>Plugin tự chạy việc này khi nạp; thuật toán để làm lại bằng tay hoặc cài "
            u"hàng loạt bằng <code>qgis_process</code>.</p>") % items

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterEnum(
            self.ACTION, tr(u"Việc cần làm"), options=ACTIONS, defaultValue=0))
        force = QgsProcessingParameterBoolean(
            self.FORCE, tr(u"Ghi đè định nghĩa đã có"), defaultValue=False)
        compat.mark_advanced(force)
        self.addParameter(force)
        for key, text in ((self.N_ADDED, u"Số hệ đã thêm"),
                          (self.N_UPDATED, u"Số hệ đã cập nhật"),
                          (self.N_SAME, u"Số hệ giữ nguyên"),
                          (self.N_REMOVED, u"Số hệ đã gỡ"),
                          (self.N_FAILED, u"Số hệ lỗi")):
            self.addOutput(QgsProcessingOutputNumber(key, tr(text)))

    def processAlgorithm(self, parameters, context, feedback):
        out = {k: 0 for k in (self.N_ADDED, self.N_UPDATED, self.N_SAME,
                              self.N_REMOVED, self.N_FAILED)}
        if self.parameterAsEnum(parameters, self.ACTION, context) == 1:
            out[self.N_REMOVED] = crsreg.remove_all()
            feedback.pushInfo(tr(u"Đã gỡ %d hệ toạ độ.") % out[self.N_REMOVED])
            self.publish_later("crs", dict(out))
            return out
        res = crsreg.sync(force=self.parameterAsBool(parameters, self.FORCE, context),
                          log=feedback.pushInfo)
        out[self.N_ADDED] = len(res["added"])
        out[self.N_UPDATED] = len(res["updated"])
        out[self.N_SAME] = len(res["same"])
        out[self.N_FAILED] = len(res["failed"])
        feedback.pushInfo(tr(u"Thêm %d · cập nhật %d · giữ nguyên %d · lỗi %d")
                          % (out[self.N_ADDED], out[self.N_UPDATED], out[self.N_SAME],
                             out[self.N_FAILED]))
        for d, err in res["failed"]:
            compat.push_warning(feedback, u"%s: %s" % (d.name, err))
        self.publish_later("crs", dict(out))
        return out
