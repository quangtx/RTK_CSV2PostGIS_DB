# -*- coding: utf-8 -*-
"""Bang dieu khien "CSV toa do Viet Nam" - nam ngay trong cua so QGIS.

Thay cho cua so rieng cua ban .exe cu, dung widget goc cua QGIS:
  QgsMapLayerComboBox / QgsFieldComboBox      chon lop, chon cot
  QgsProjectionSelectionWidget                hop chon he toa do cua QGIS
  QgsFieldMappingWidget                       bo sua truong (nhu Refactor fields)
  QgsProcessingLayerOutputDestinationWidget   o dau ra cua Processing
Phan tich chay nen (QgsTask), chuyen doi chay bang thuat toan Processing
csv2shp_vn:csvtopoints trong Task Manager - nen moi lan chay cung co trong
Processing > History va lap lai duoc bang Python / qgis_process.
"""
from __future__ import annotations
import os

from qgis.core import (Qgis, QgsApplication, QgsCoordinateReferenceSystem, QgsField,
                       QgsFields, QgsProcessingOutputLayerDefinition, QgsProject,
                       QgsSettings, QgsTask, QgsVectorLayer, QgsVectorLayerFeatureSource)
from qgis.gui import (QgsCollapsibleGroupBox, QgsDockWidget, QgsFieldComboBox,
                      QgsFieldMappingWidget, QgsMapLayerComboBox,
                      QgsProcessingLayerOutputDestinationWidget,
                      QgsProcessingParameterWidgetContext,
                      QgsProjectionSelectionWidget, QgsScrollArea)
from qgis.PyQt.QtCore import Qt, QTimer, QVariant
from qgis.PyQt.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog,
                                 QFrame, QGridLayout, QHBoxLayout, QLabel, QMenu,
                                 QProgressBar, QPushButton, QSizePolicy, QTabWidget,
                                 QTextBrowser, QToolButton, QVBoxLayout, QWidget)

from ..core import detect, geodesy, vncrs
from ..qgisutil import analysis as AN
from ..qgisutil import compat, crsreg, hub
from ..qgisutil import fields as F
from ..qgisutil import output as O
from ..qgisutil import report as R
from ..qgisutil import source as srcmod
from . import crsmenu, runner

ALG_CONVERT = "csv2shp_vn:csvtopoints"
KEY = "csv2shp_vn/dock/"
COLORS = {"ok": ("#1b5e2b", u"✔"), "warn": ("#7a5200", u"⚠"), "bad": ("#8c1d1d", u"✖"),
          "info": ("#1f3b57", u"ⓘ"), "cmd": ("#5b6670", u"›")}
PLUGIN_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def icon(name, fallback=None):
    ic = QgsApplication.getThemeIcon(name)
    if ic.isNull() and fallback:
        ic = QgsApplication.getThemeIcon(fallback)
    return ic


def tool(icon_name, tip, slot, fallback_text=u""):
    b = QToolButton()
    ic = icon(icon_name)
    if ic.isNull():
        b.setText(fallback_text or tip[:2])
    else:
        b.setIcon(ic)
    b.setToolTip(tip)
    b.setAutoRaise(True)
    b.clicked.connect(slot)
    return b


def lines_html(lines):
    rows = []
    for level, text in lines:
        color, mark = COLORS.get(level, COLORS["info"])
        rows.append(u'<tr><td valign="top" style="color:%s;padding-right:4px;">%s</td>'
                    u'<td style="color:%s;">%s</td></tr>' % (color, mark, color, R.esc(text)))
    return u'<table cellspacing="0" cellpadding="1">%s</table>' % u"".join(rows)


def shrink(widget, min_chars=8):
    """Khong de chu dai (ten he toa do, ten cot) lam bang dieu khien rong ra."""
    combos = [widget] if isinstance(widget, QComboBox) else widget.findChildren(QComboBox)
    for c in combos:
        c.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        c.setMinimumContentsLength(min_chars)
    widget.setMinimumWidth(60)
    widget.setSizePolicy(QSizePolicy.Expanding, widget.sizePolicy().verticalPolicy())
    return widget


def section(title):
    box = QgsCollapsibleGroupBox(title)
    box.setCollapsed(False)
    lay = QVBoxLayout(box)
    lay.setContentsMargins(6, 4, 6, 6)
    lay.setSpacing(4)
    return box, lay


class CsvVnDock(QgsDockWidget):

    def __init__(self, iface, parent=None):
        super().__init__(u"CSV toạ độ Việt Nam", parent)
        self.setObjectName("Csv2ShpVnDock")
        self.iface = iface
        self.analysis = None
        self._layer = None
        self._task = None
        self._generation = 0
        self._run = None
        self._added = []
        self._loading = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(250)
        self._timer.timeout.connect(self.start_analysis)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_main(), u"Chuyển đổi")
        self.report = QTextBrowser()
        self.report.setOpenExternalLinks(False)
        self.report.setHtml(self._empty_report())
        self.tabs.addTab(self.report, u"Báo cáo")
        self.log = QTextBrowser()
        self.tabs.addTab(self.log, u"Nhật ký")
        holder = QWidget()
        lay = QVBoxLayout(holder)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.addWidget(self.tabs)
        self.setWidget(holder)
        self.setMinimumWidth(360)

        hub.subscribe(self._on_hub)
        QgsProject.instance().layerWasAdded.connect(self._layer_added)
        self._restore()
        self._on_layer_changed(self.cb_layer.currentLayer())

    # ================================================================ giao dien
    def _build_main(self):
        page = QWidget()
        col = QVBoxLayout(page)
        col.setContentsMargins(4, 4, 4, 4)
        col.setSpacing(6)

        # ---------------------------------------------------------- 1. nguon
        box, lay = section(u"1. Nguồn dữ liệu")
        row = QHBoxLayout()
        self.cb_layer = QgsMapLayerComboBox()
        self.cb_layer.setFilters(compat.LAYER_FILTER_VECTOR)
        try:
            self.cb_layer.setAllowEmptyLayer(True, u"— chọn lớp hoặc mở file CSV —")
        except TypeError:
            self.cb_layer.setAllowEmptyLayer(True)
        self.cb_layer.setLayer(None)
        self.cb_layer.layerChanged.connect(self._on_layer_changed)
        row.addWidget(self.cb_layer, 1)
        row.addWidget(tool("/mActionAddDelimitedTextLayer.svg", u"Mở file CSV/TXT…",
                           self.open_csv, u"CSV"))
        row.addWidget(tool("/mActionRefresh.svg", u"Phân tích lại", self.start_analysis, u"↻"))
        row.addWidget(tool("/mActionOpenTable.svg", u"Mở bảng thuộc tính",
                           self._open_table, u"▦"))
        lay.addLayout(row)
        self.lbl_source = QLabel()
        self.lbl_source.setWordWrap(True)
        self.lbl_source.setTextFormat(Qt.RichText)
        lay.addWidget(self.lbl_source)

        self.csv_row = QWidget()
        cr = QHBoxLayout(self.csv_row)
        cr.setContentsMargins(0, 0, 0, 0)
        cr.addWidget(QLabel(u"Bảng mã"))
        self.cb_enc = QComboBox()
        for label, value in srcmod.ENCODING_CHOICES:
            self.cb_enc.addItem(label, value)
        cr.addWidget(self.cb_enc, 1)
        cr.addWidget(QLabel(u"Phân cách"))
        self.cb_dlm = QComboBox()
        for label, value in srcmod.DELIMITER_CHOICES:
            self.cb_dlm.addItem(label, value)
        cr.addWidget(self.cb_dlm, 1)
        btn = QPushButton(u"Đọc lại")
        btn.setToolTip(u"Mở lại file CSV với bảng mã / dấu phân cách đã chọn")
        btn.clicked.connect(self._reopen_csv)
        cr.addWidget(btn)
        lay.addWidget(self.csv_row)

        self.ogr_row = QWidget()
        orow = QHBoxLayout(self.ogr_row)
        orow.setContentsMargins(0, 0, 0, 0)
        warn = QLabel(u"<span style='color:#7a5200'>⚠ Lớp CSV kéo–thả (GDAL): mọi cột là "
                      u"chuỗi, bảng mã có thể sai.</span>")
        warn.setWordWrap(True)
        orow.addWidget(warn, 1)
        btn = QPushButton(u"Mở lại đúng cách")
        btn.setToolTip(u"Mở file này bằng trình đọc CSV của QGIS với bảng mã tự dò")
        btn.clicked.connect(self._reopen_ogr_csv)
        orow.addWidget(btn)
        lay.addWidget(self.ogr_row)
        col.addWidget(box)

        # ------------------------------------------------------- 2. phan tich
        box, lay = section(u"2. Phân tích")
        self.lbl_analysis = QLabel(u"<i>Chọn một bảng toạ độ để bắt đầu.</i>")
        self.lbl_analysis.setWordWrap(True)
        self.lbl_analysis.setTextFormat(Qt.RichText)
        lay.addWidget(self.lbl_analysis)
        row = QHBoxLayout()
        self.cb_pair = QComboBox()
        self.cb_pair.setToolTip(u"Cặp cột toạ độ dò được")
        self.cb_pair.activated.connect(self._pair_chosen)
        row.addWidget(self.cb_pair, 1)
        btn = QPushButton(u"Xem báo cáo")
        btn.clicked.connect(lambda: self.tabs.setCurrentWidget(self.report))
        row.addWidget(btn)
        lay.addLayout(row)
        col.addWidget(box)

        # --------------------------------------------------------- 3. toa do
        box, lay = section(u"3. Toạ độ")
        grid = QGridLayout()
        grid.setColumnStretch(1, 1)
        self.fx = QgsFieldComboBox()
        self.fy = QgsFieldComboBox()
        for w in (self.fx, self.fy):
            w.fieldChanged.connect(self._schedule_checks)
        grid.addWidget(QLabel(u"Cột X / kinh độ"), 0, 0)
        grid.addWidget(self.fx, 0, 1, 1, 2)
        grid.addWidget(QLabel(u"Cột Y / vĩ độ"), 1, 0)
        grid.addWidget(self.fy, 1, 1, 1, 2)
        self.src = QgsProjectionSelectionWidget()
        self.src.setOptionVisible(QgsProjectionSelectionWidget.CrsNotSet, True)
        try:
            self.src.setNotSetText(u"Tự dò từ dữ liệu")
        except AttributeError:
            pass
        self.src.crsChanged.connect(self._schedule_checks)
        grid.addWidget(QLabel(u"Hệ NGUỒN"), 2, 0)
        grid.addWidget(self.src, 2, 1)
        grid.addWidget(crsmenu.attach(self.src, self), 2, 2)
        self.dst = QgsProjectionSelectionWidget()
        self.dst.crsChanged.connect(self._schedule_checks)
        grid.addWidget(QLabel(u"Hệ ĐÍCH"), 3, 0)
        grid.addWidget(self.dst, 3, 1)
        grid.addWidget(crsmenu.attach(self.dst, self), 3, 2)
        lay.addLayout(grid)
        self.lbl_crs = QLabel()
        self.lbl_crs.setWordWrap(True)
        self.lbl_crs.setTextFormat(Qt.RichText)
        lay.addWidget(self.lbl_crs)
        self._check_timer = QTimer(self)
        self._check_timer.setSingleShot(True)
        self._check_timer.setInterval(150)
        self._check_timer.timeout.connect(self._update_checks)
        col.addWidget(box)

        # ---------------------------------------------------------- 4. truong
        box, lay = section(u"4. Trường thuộc tính")
        self.fmap = QgsFieldMappingWidget()
        self.fmap.setDestinationEditable(True)
        self.fmap.setMinimumHeight(220)
        self.fmap.setMinimumWidth(120)
        self.fmap.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        lay.addWidget(self.fmap)
        row = QHBoxLayout()
        row.addWidget(tool("/mActionNewAttribute.svg", u"Thêm trường (hằng số hoặc biểu thức)",
                           self._add_field, u"+"))
        row.addWidget(tool("/mActionDeleteAttribute.svg", u"Xoá trường đang chọn",
                           self.fmap.removeSelectedFields, u"−"))
        row.addWidget(tool("/mActionArrowUp.svg", u"Lên", self.fmap.moveSelectedFieldsUp, u"↑"))
        row.addWidget(tool("/mActionArrowDown.svg", u"Xuống",
                           self.fmap.moveSelectedFieldsDown, u"↓"))
        row.addStretch(1)
        btn = QPushButton(u"Chuẩn hoá tên SHP")
        btn.setToolTip(u"Đổi tên theo chuẩn DBF: ≤10 ký tự, không dấu, không trùng")
        btn.clicked.connect(self._dbf_names)
        row.addWidget(btn)
        btn = QPushButton(u"Đặt lại")
        btn.setToolTip(u"Mọi cột nguồn, kiểu tự suy từ dữ liệu")
        btn.clicked.connect(self._reset_fields)
        row.addWidget(btn)
        lay.addLayout(row)
        self.chk_xy = QCheckBox(u"Thêm 2 trường toạ độ theo hệ đích (x, y hoặc lon, lat)")
        lay.addWidget(self.chk_xy)
        col.addWidget(box)

        # ----------------------------------------------------------- 5. dau ra
        box, lay = section(u"5. Đầu ra")
        alg = QgsApplication.processingRegistry().algorithmById(ALG_CONVERT)
        self.out = None
        if alg is not None:
            self.out = QgsProcessingLayerOutputDestinationWidget(
                alg.parameterDefinition("OUTPUT"), False)
            try:
                self.out.addOpenAfterRunningOption()
            except AttributeError:
                pass
            wctx = QgsProcessingParameterWidgetContext()
            wctx.setProject(QgsProject.instance())
            if self.iface is not None:
                wctx.setMapCanvas(self.iface.mapCanvas())
                wctx.setMessageBar(self.iface.messageBar())
            self.out.setWidgetContext(wctx)
            self.out.destinationChanged.connect(self._schedule_checks)
            shrink(self.out)
            lay.addWidget(self.out)
        self.chk_zoom = QCheckBox(u"Phóng tới lớp kết quả")
        self.chk_strict = QCheckBox(u"Dừng nếu kiểm tra hệ toạ độ báo lỗi")
        lay.addWidget(self.chk_zoom)
        lay.addWidget(self.chk_strict)
        row = QHBoxLayout()
        self.btn_run = QPushButton(icon("/mActionStart.svg", "/processingAlgorithm.svg"),
                                   u"Chạy")
        self.btn_run.setDefault(True)
        f = self.btn_run.font()
        f.setBold(True)
        self.btn_run.setFont(f)
        self.btn_run.clicked.connect(self.run)
        row.addWidget(self.btn_run, 1)
        self.btn_cancel = QPushButton(u"Huỷ")
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self._cancel)
        row.addWidget(self.btn_cancel)
        more = QToolButton()
        more.setText(u"Thêm")
        more.setPopupMode(QToolButton.InstantPopup)
        menu = QMenu(more)
        menu.addAction(icon("/processingAlgorithm.svg"), u"Mở trong hộp thoại Processing…",
                       self._open_dialog)
        menu.addAction(icon("/mIconProcessingBatch.svg", "/processingAlgorithm.svg"),
                       u"Chạy hàng loạt nhiều file…", self._open_batch)
        menu.addSeparator()
        menu.addAction(u"Sao chép lệnh Python", lambda: self._copy_command(False))
        menu.addAction(u"Sao chép lệnh qgis_process", lambda: self._copy_command(True))
        more.setMenu(menu)
        row.addWidget(more)
        lay.addLayout(row)
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        self.bar.setTextVisible(True)
        lay.addWidget(self.bar)
        self.lbl_status = QLabel()
        self.lbl_status.setWordWrap(True)
        self.lbl_status.setTextFormat(Qt.RichText)
        lay.addWidget(self.lbl_status)
        col.addWidget(box)
        col.addStretch(1)

        for w in (self.cb_layer, self.cb_pair, self.fx, self.fy, self.src, self.dst,
                  self.cb_enc, self.cb_dlm):
            shrink(w)
        area = QgsScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        area.setWidget(page)
        return area

    def _empty_report(self):
        rep = R.Report(u"Báo cáo phân tích", u"Chưa có")
        rep.p(u"Chọn một bảng toạ độ ở thẻ <b>Chuyển đổi</b>; báo cáo phân tích sẽ hiện ở "
              u"đây. Báo cáo của thuật toán <i>1. Phân tích</i> và <i>3. Giải kinh tuyến "
              u"trục</i> chạy từ Processing Toolbox cũng hiện ở đây.")
        return rep.html()

    # ================================================================ trang thai
    def _restore(self):
        s = QgsSettings()
        crs = QgsCoordinateReferenceSystem(s.value(KEY + "dst", "", type=str) or "")
        if not crs.isValid():
            d = vncrs.tm(vncrs.DATUM_VN2000, 105.75, 3)
            crs = crsreg.crs_for(d)
        self.dst.setCrs(crs)
        self.chk_xy.setChecked(s.value(KEY + "add_xy", False, type=bool))
        self.chk_zoom.setChecked(s.value(KEY + "zoom", True, type=bool))
        self.chk_strict.setChecked(s.value(KEY + "strict", False, type=bool))

    def _save(self):
        s = QgsSettings()
        crs = self.dst.crs()
        if crs.isValid():
            s.setValue(KEY + "dst", crs.authid() or crs.toWkt(compat.WKT2_2019))
        s.setValue(KEY + "add_xy", self.chk_xy.isChecked())
        s.setValue(KEY + "zoom", self.chk_zoom.isChecked())
        s.setValue(KEY + "strict", self.chk_strict.isChecked())

    def closeEvent(self, event):
        self._save()
        super().closeEvent(event)

    def cleanup(self):
        """Goi khi go plugin."""
        self._save()
        hub.unsubscribe(self._on_hub)
        try:
            QgsProject.instance().layerWasAdded.disconnect(self._layer_added)
        except TypeError:
            pass
        if self._task is not None:
            self._task.cancel()
        if self._run is not None:
            self._run.cancel()

    # ================================================================== nguon
    def open_csv(self, path=None):
        if not path:
            start = QgsSettings().value(KEY + "last_dir", "", type=str)
            path, _ = QFileDialog.getOpenFileName(
                self, u"Mở file toạ độ", start,
                u"CSV / TXT (*.csv *.txt *.tsv *.tab *.dat);;Mọi file (*.*)")
            if not path:
                return None
            QgsSettings().setValue(KEY + "last_dir", os.path.dirname(path))
        layer = srcmod.project_layer_by_source(path)
        if layer is None:
            try:
                opened = srcmod.open_csv(path)
            except (OSError, ValueError) as e:
                self._message("bad", u"%s" % e)
                return None
            layer = opened.layer
            QgsProject.instance().addMapLayer(layer)
        self.cb_layer.setLayer(layer)
        return layer

    def _reopen_csv(self):
        layer = self._layer
        if srcmod.csv_info_of(layer) is None:
            return
        try:
            srcmod.reopen_csv(layer, self.cb_enc.currentData(), self.cb_dlm.currentData())
        except (OSError, ValueError) as e:
            self._message("bad", u"%s" % e)
            return
        layer.reload()
        self._on_layer_changed(layer)

    def _reopen_ogr_csv(self):
        layer = self._layer
        if layer is None or not srcmod.is_ogr_csv(layer):
            return
        path = layer.source().split("|")[0]
        new = self.open_csv(path)
        if new is not None:
            self._message("info", u"Đã mở lại %s bằng trình đọc CSV của QGIS (lớp cũ vẫn giữ "
                                  u"trong dự án)." % os.path.basename(path))

    def _open_table(self):
        if self._layer is not None and self.iface is not None:
            self.iface.showAttributeTable(self._layer)

    def select_layer(self, layer):
        self.cb_layer.setLayer(layer)

    def _on_layer_changed(self, layer):
        self._layer = layer if isinstance(layer, QgsVectorLayer) else None
        layer = self._layer
        for w in (self.fx, self.fy):
            w.setLayer(layer)
        self.fmap.setSourceLayer(layer)
        self.fmap.setSourceFields(layer.fields() if layer is not None else QgsFields())
        self.fmap.setDestinationFields(QgsFields())
        self.cb_pair.clear()
        self.analysis = None
        csv = srcmod.csv_info_of(layer)
        self.csv_row.setVisible(csv is not None)
        self.ogr_row.setVisible(layer is not None and srcmod.is_ogr_csv(layer))
        if csv is not None:
            self._select_data(self.cb_enc, csv.encoding if csv.encoding else None)
            self._select_data(self.cb_dlm, csv.delimiter)
        if layer is None:
            self.lbl_source.setText(u"")
            self.lbl_analysis.setText(u"<i>Chọn một bảng toạ độ để bắt đầu.</i>")
            self.lbl_crs.setText(u"")
            return
        self._show_source_info(layer, csv)
        self.lbl_analysis.setText(u"<i>Đang phân tích…</i>")
        self._timer.start()

    @staticmethod
    def _select_data(combo, value):
        for i in range(combo.count()):
            data = combo.itemData(i)
            if data == value or (value == "utf-8-sig" and data == "utf-8"):
                combo.setCurrentIndex(i)
                return

    def _show_source_info(self, layer, csv):
        parts = [u"<b>%s</b>" % R.esc(layer.name())]
        if csv is not None:
            parts.append(u"%s · phân cách %s%s" % (R.esc(srcmod.encoding_label(csv.encoding)),
                                                   R.esc(csv.delimiter_label),
                                                   u" · phẩy thập phân" if csv.decimal_comma else u""))
        else:
            parts.append(R.esc(layer.providerType()))
        parts.append(u"%d cột · %s dòng" % (layer.fields().count(),
                                           R.num(max(0, layer.featureCount()))))
        if layer.isSpatial():
            parts.append(R.esc(layer.crs().authid() or layer.crs().description()))
        self.lbl_source.setText(u" · ".join(parts))

    # =============================================================== phan tich
    def start_analysis(self):
        layer = self._layer
        if layer is None:
            return
        if self._task is not None:
            self._task.cancel()
        self._generation += 1
        gen = self._generation
        source = QgsVectorLayerFeatureSource(layer)
        fields = QgsFields(layer.fields())
        total = layer.featureCount()
        csv = srcmod.csv_info_of(layer)
        if csv is not None:
            csv = srcmod.CsvOpen(csv.path, csv.encoding, csv.delimiter, csv.decimal_comma, None)
        name = layer.name()
        tctx = QgsProject.instance().transformContext()

        def work(task):
            return AN.run(source, name, csv, 50000, task.isCanceled, tctx, fields, total)

        def done(exception, result=None):
            if gen != self._generation:
                return
            self._task = None
            if exception is not None:
                self.lbl_analysis.setText(lines_html([("bad", u"Phân tích lỗi: %s" % exception)]))
                return
            if result is None:
                return
            self._analysis_ready(result)

        self.lbl_analysis.setText(u"<i>Đang phân tích…</i>")
        task = QgsTask.fromFunction(u"Phân tích %s" % name, work, on_finished=done,
                                    flags=QgsTask.CanCancel | QgsTask.Silent)
        self._task = task
        QgsApplication.taskManager().addTask(task)

    def _analysis_ready(self, a):
        self.analysis = a
        self.report.setHtml(a.report.html())
        self.lbl_analysis.setText(lines_html(AN.summary_lines(a)))
        self.cb_pair.clear()
        pairs = []
        for g in (a.proj, a.geo):
            if g is None:
                continue
            kind = u"toạ độ mét" if g.mode == "projected" else u"kinh/vĩ độ"
            label = u"%s / %s – %s" % (g.x_col.name, g.y_col.name, kind)
            if g.mode == "projected" and g.crs is not None:
                label += u" · " + g.crs.short_label
            pairs.append((label, g))
        for label, g in pairs:
            self.cb_pair.addItem(label, g.mode)
        chosen = a.chosen
        if chosen is not None:
            self.cb_pair.setCurrentIndex(0 if chosen is a.proj else self.cb_pair.count() - 1)
            self._apply_pair(chosen)
        self._reset_fields()

    def _pair_chosen(self, index):
        if self.analysis is None:
            return
        mode = self.cb_pair.itemData(index)
        g = self.analysis.proj if mode == "projected" else self.analysis.geo
        if g is not None:
            self._apply_pair(g)

    def _apply_pair(self, g):
        fields = self._layer.fields() if self._layer is not None else QgsFields()
        self.fx.setField(fields.at(g.x_col.index).name())
        self.fy.setField(fields.at(g.y_col.index).name())
        if g.mode == "geographic":
            self.src.setCrs(QgsCoordinateReferenceSystem("EPSG:4326"))
        elif g.crs is not None:
            self.src.setCrs(crsreg.ensure(g.crs))
        else:
            self._clear_src()
        self._schedule_checks()

    def _clear_src(self):
        try:
            self.src.setCrs(QgsCoordinateReferenceSystem())
        except TypeError:
            pass

    # ================================================================ kiem tra
    def _schedule_checks(self, *args):
        self._check_timer.start()

    def _current_dbf(self):
        return O.is_dbf_output(self.out.value()) if self.out is not None else False

    def _update_checks(self):
        lines = []
        a = self.analysis
        src, dst = self.src.crs(), self.dst.crs()
        dsrc = crsreg.identify(src) if src.isValid() else None
        ddst = crsreg.identify(dst) if dst.isValid() else None
        if not src.isValid():
            lines.append(("info", u"Hệ nguồn để trống: thuật toán sẽ tự dò khi chạy."))
        if a is not None and self._layer is not None and src.isValid():
            fields = self._layer.fields()
            xi, yi = fields.lookupField(self.fx.currentField()), fields.lookupField(self.fy.currentField())
            if xi >= 0 and yi >= 0 and xi != yi:
                xs = [v for v in a.column_values(xi) if v is not None]
                ys = [v for v in a.column_values(yi) if v is not None]
                if xs and ys:
                    if dsrc is not None:
                        warns = detect.validate_projected(dsrc, xs, ys)
                    elif src.isGeographic():
                        warns = detect.check_lonlat(xs, ys)
                    else:
                        lons, lats = _lonlat_sample(src, xs, ys)
                        warns = detect.check_lonlat(lons, lats)
                    if warns:
                        lines += [("bad", w) for w in warns]
                    else:
                        lines.append(("ok", u"Kiểm tra ngược: X/Y với hệ nguồn này rơi đúng vào "
                                            u"Việt Nam."))
                    center = self._center_lonlat(src, dsrc, xs, ys)
                    shift = self._datum_shift(src, dst, dsrc, ddst, center)
                    if shift is not None:
                        lines.append(("warn", u"Có dịch datum giữa hai hệ: toạ độ thay đổi "
                                              u"khoảng %.1f m (đúng như mong đợi)." % shift))
            elif xi == yi and xi >= 0:
                lines.append(("bad", u"Cột X và cột Y đang trùng nhau."))
        for note in filter(None, (crsreg.epsg_vn2000_note(src), crsreg.epsg_vn2000_note(dst))):
            lines.append(("info", note))
        if not dst.isValid():
            lines.append(("bad", u"Chưa chọn hệ đích."))
        if self._current_dbf():
            lines.append(("info", u"Đầu ra Shapefile: tên trường tự rút gọn ≤10 ký tự, ghi "
                                  u"UTF-8 và .prj giữ 7 tham số."))
        self.lbl_crs.setText(lines_html(lines))

    @staticmethod
    def _center_lonlat(src, dsrc, xs, ys):
        mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
        if dsrc is not None:
            return dsrc.inverse(mx, my)
        if src.authid() == "EPSG:4326":
            return mx, my
        return None

    @staticmethod
    def _datum_shift(src, dst, dsrc, ddst, center):
        if center is None:
            return None

        def datum(crs, d):
            if d is not None:
                return d.datum
            if crs.authid() == "EPSG:4326":
                return vncrs.DATUM_WGS84
            return None
        a, b = datum(src, dsrc), datum(dst, ddst)
        if not a or not b or a == b:
            return None
        lon, lat = center
        vl, vb = vncrs.VnCrs("geog", vncrs.DATUM_VN2000).forward(lon, lat)
        return geodesy.metres_between(lon, lat, vl, vb)

    # ================================================================== truong
    def _reset_fields(self):
        a = self.analysis
        if a is None or self._layer is None:
            return
        plans = F.inferred_plans(a.info, self._layer.fields(), self._current_dbf())
        if self._current_dbf():
            F.finalize(plans, True)
        self._set_plans(plans)

    def _set_plans(self, plans):
        self.fmap.setDestinationFields(F.qgs_fields(plans),
                                       {p.name: p.expression for p in plans})

    def _mapping(self):
        out = []
        for m in self.fmap.mapping():
            f = m.field
            out.append({"expression": m.expression, "name": f.name(),
                        "type": int(getattr(f.type(), "value", f.type())),
                        "type_name": f.typeName(), "length": f.length(),
                        "precision": f.precision(),
                        "sub_type": int(getattr(f.subType(), "value", f.subType())),
                        "alias": f.alias(), "comment": f.comment()})
        return out

    def _dbf_names(self):
        if self.analysis is None or self._layer is None:
            return
        plans = F.plans_from_mapping(self._mapping(), self.analysis.info,
                                     self._layer.fields(), False, True)
        renamed = F.finalize(plans, True)
        self._set_plans(plans)
        if renamed:
            self._message("info", u"Đổi tên %d trường: %s" % (
                len(renamed), u", ".join(u"%s → %s" % r for r in renamed)))

    def _add_field(self):
        n = self.fmap.mapping()
        name = u"truong_%d" % (len(n) + 1)
        self.fmap.appendField(QgsField(name, QVariant.String, "string", 50), u"''")

    # ==================================================================== chay
    def _output_value(self):
        if self.out is None:
            return "TEMPORARY_OUTPUT"
        value = self.out.value()
        if not isinstance(value, QgsProcessingOutputLayerDefinition):
            value = QgsProcessingOutputLayerDefinition(u"%s" % value)
        try:
            load = self.out.openAfterRunning()
        except AttributeError:
            load = True
        value.destinationProject = QgsProject.instance() if load else None
        return value

    def params(self):
        layer = self._layer
        if layer is None:
            raise ValueError(u"Chưa chọn bảng toạ độ.")
        dst = self.dst.crs()
        if not dst.isValid():
            raise ValueError(u"Chưa chọn hệ đích.")
        src = self.src.crs()
        return {
            "INPUT": layer.id(),
            "X_FIELD": self.fx.currentField() or None,
            "Y_FIELD": self.fy.currentField() or None,
            "SRC_CRS": src if src.isValid() else None,
            "DST_CRS": dst,
            "FIELD_MAPPING": self._mapping() or None,
            "OUTPUT": self._output_value(),
            "ADD_XY": self.chk_xy.isChecked(),
            "NAME_MODE": 0,
            "SHP_ENCODING": 0,
            "AUTO_TYPES": False,
            "STRICT": self.chk_strict.isChecked(),
            "VERIFY": True,
        }

    def run(self):
        if self._run is not None:
            return
        try:
            params = self.params()
        except ValueError as e:
            self._message("bad", u"%s" % e)
            return
        self._save()
        self.log.append(u"<hr><b>%s</b>" % R.esc(self._layer.name()))
        self._added = []
        self._run = runner.Run(ALG_CONVERT, params, self)
        self._run.message.connect(self._message)
        self._run.progress.connect(lambda v: self.bar.setValue(int(v)))
        self._run.finished.connect(self._run_done)
        self.bar.setValue(0)
        self.lbl_status.setText(u"<i>Đang chạy…</i>")
        if not self._run.start():
            self._run = None
            self.lbl_status.setText(lines_html([("bad", u"Không chạy được – xem nhật ký.")]))
            return
        self.btn_run.setEnabled(False)
        self.btn_cancel.setEnabled(True)

    def _cancel(self):
        if self._run is not None:
            self._run.cancel()

    def _layer_added(self, layer):
        if self._run is not None:
            self._added.append(layer.id())

    def _run_done(self, ok, results):
        self.btn_run.setEnabled(True)
        self.btn_cancel.setEnabled(False)
        self._run = None
        if not ok:
            self.lbl_status.setText(lines_html([("bad", u"Chuyển đổi thất bại – xem thẻ "
                                                        u"Nhật ký.")]))
            self.tabs.setCurrentWidget(self.log)
            return
        self.bar.setValue(100)
        lines = [("ok", u"Đã ghi %d điểm." % int(results.get("N_WRITTEN", 0)))]
        skipped = int(results.get("N_SKIPPED", 0) or 0)
        if skipped:
            lines.append(("warn", u"Bỏ %d dòng không có toạ độ hợp lệ." % skipped))
        v, d = results.get("VALUE_ERROR", -1), results.get("DISPLAY_ERROR", -1)
        parts = []
        if v is not None and v >= 0:
            parts.append(u"giá trị %s" % R.metres(v))
        if d is not None and d >= 0:
            parts.append(u"hiển thị %s" % R.metres(d))
        if parts:
            bad = any(x is not None and x > 0.01 for x in (v, d))
            lines.append(("bad" if bad else "ok", u"Tự kiểm tra: sai số %s." % u", ".join(parts)))
        attr = results.get("ATTR_ERRORS", -1)
        if attr is not None and attr > 0:
            lines.append(("bad", u"%d giá trị thuộc tính đọc lại khác giá trị đã ghi – xem "
                                 u"thẻ Nhật ký." % int(attr)))
        elif attr == 0:
            lines.append(("ok", u"Giá trị thuộc tính đọc lại khớp."))
        self.lbl_status.setText(lines_html(lines))
        if self.chk_zoom.isChecked() and self.iface is not None:
            for lid in reversed(self._added):
                layer = QgsProject.instance().mapLayer(lid)
                if layer is not None and layer.isSpatial():
                    self._zoom_to(layer)
                    break
        self._added = []

    def _zoom_to(self, layer):
        canvas = self.iface.mapCanvas()
        try:
            from qgis.core import QgsCoordinateTransform
            ext = layer.extent()
            if ext.isEmpty():
                ext = ext.buffered(50)
            xf = QgsCoordinateTransform(layer.crs(), canvas.mapSettings().destinationCrs(),
                                        QgsProject.instance())
            rect = xf.transformBoundingBox(ext)
            canvas.setExtent(rect.buffered(max(rect.width(), rect.height(), 1e-6) * 0.1))
            canvas.refresh()
        except Exception:
            pass

    def _open_dialog(self):
        try:
            params = self.params()
        except ValueError as e:
            self._message("bad", u"%s" % e)
            return
        import processing
        dlg = processing.createAlgorithmDialog(ALG_CONVERT, params)
        if dlg is not None:
            dlg.show()
            dlg.raise_()
            self._dialog = dlg

    def _open_batch(self):
        alg = QgsApplication.processingRegistry().algorithmById(ALG_CONVERT)
        try:
            from processing.gui.BatchAlgorithmDialog import BatchAlgorithmDialog
            dlg = BatchAlgorithmDialog(alg.create(),
                                       parent=self.iface.mainWindow() if self.iface else None)
        except Exception as e:
            self._message("bad", u"Không mở được hộp thoại chạy hàng loạt: %s" % e)
            return
        dlg.show()
        self._batch = dlg

    def _copy_command(self, qgis_process):
        try:
            params = self.params()
        except ValueError as e:
            self._message("bad", u"%s" % e)
            return
        r = runner.Run(ALG_CONVERT, params, self)
        text = r.qgis_process_command() if qgis_process else r.python_command()
        QApplication.clipboard().setText(text)
        self._message("info", u"Đã sao chép lệnh vào bộ nhớ tạm.")
        self.log.append(u"<pre>%s</pre>" % R.esc(text))

    # ================================================================ thong tin
    def _message(self, level, text):
        color, mark = COLORS.get(level, COLORS["info"])
        if level == "cmd":
            self.log.append(u'<div style="color:%s;font-family:Consolas,monospace;">%s</div>'
                            % (color, R.esc(text)))
            return
        self.log.append(u'<div style="color:%s;">%s %s</div>' % (color, mark, R.esc(text)))
        if level in ("bad",) and self.iface is not None:
            self.iface.messageBar().pushMessage(u"CSV toạ độ VN", text, Qgis.Warning, 8)

    def _on_hub(self, kind, payload):
        if kind == "report" and payload.get("html"):
            self.report.setHtml(payload["html"])
            if self.isUserVisible():
                self.tabs.setCurrentWidget(self.report)
        elif kind == "crs":
            crsreg.invalidate()


def _lonlat_sample(crs, xs, ys, limit=200):
    """Mau X/Y -> kinh/vi do WGS84 bang QGIS (he toa do bat ky)."""
    from qgis.core import QgsCoordinateTransform, QgsPointXY
    pairs = list(zip(xs, ys))
    if len(pairs) > limit:
        step = len(pairs) / float(limit)
        pairs = [pairs[int(i * step)] for i in range(limit)]
    xf = QgsCoordinateTransform(crs, QgsCoordinateReferenceSystem("EPSG:4326"),
                                QgsProject.instance().transformContext())
    lons, lats = [], []
    for x, y in pairs:
        try:
            p = xf.transform(QgsPointXY(x, y))
        except Exception:
            continue
        lons.append(p.x())
        lats.append(p.y())
    return lons, lats




