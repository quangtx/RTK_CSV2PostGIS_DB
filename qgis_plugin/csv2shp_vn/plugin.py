# -*- coding: utf-8 -*-
"""Vo plugin: moi thu nam trong QGIS.

  * Processing: 4 thuat toan (Toolbox, Model, Batch, Python, qgis_process).
  * Bang dieu khien (dock) ngay trong cua so QGIS - menu Vector va nut tren
    thanh cong cu.
  * Danh sach he toa do cua QGIS: tu dang ky VN-2000 (QD05/2007) va WGS 84 TM
    (o luong chinh, tung he mot, ~7 s lan dau, cac lan sau khong ton gi).
  * Chuot phai o bang Layers (lop vector) va o Browser (file CSV).
"""
from __future__ import annotations
import os
from functools import partial

from qgis.core import Qgis, QgsApplication, QgsMapLayer
from qgis.PyQt.QtCore import QTimer
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction

from .provider import Csv2ShpProvider

MENU = u"CSV toạ độ Việt Nam"
HERE = os.path.dirname(os.path.abspath(__file__))

ALGS = (
    ("csv2shp_vn:analyzecsv", u"1. Phân tích bảng toạ độ…"),
    ("csv2shp_vn:csvtopoints", u"2. Bảng toạ độ → lớp điểm…"),
    ("csv2shp_vn:solvemeridian", u"3. Giải kinh tuyến trục từ lớp có sẵn…"),
)


class Csv2ShpPlugin(object):

    def __init__(self, iface):
        self.iface = iface
        self.provider = None
        self.actions = []
        self.toolbar_action = None
        self.layer_action = None
        self.dock = None
        self.dialog = None
        self.browser_provider = None
        self._reg_busy = False

    # ---------------------------------------------------------------- nap
    def initProcessing(self):
        if self.provider is None:
            self.provider = Csv2ShpProvider()
            QgsApplication.processingRegistry().addProvider(self.provider)

    def initGui(self):
        self.initProcessing()
        icon = QIcon(os.path.join(HERE, "icon.png"))
        mw = self.iface.mainWindow()

        act = QAction(icon, u"Bảng điều khiển CSV toạ độ Việt Nam", mw)
        act.setObjectName("csv2shp_vn_dock")
        act.setCheckable(True)
        act.setToolTip(u"CSV toạ độ Việt Nam: đọc bảng toạ độ, dò hệ toạ độ, xuất lớp điểm")
        act.toggled.connect(self._toggle_dock)
        self.iface.addPluginToVectorMenu(MENU, act)
        self.iface.addVectorToolBarIcon(act)
        self.actions.append(act)
        self.toolbar_action = act

        for alg_id, text in ALGS:
            a = QAction(icon, text, mw)
            a.setObjectName(alg_id.replace(":", "_"))
            a.triggered.connect(partial(self.open_algorithm, alg_id))
            self.iface.addPluginToVectorMenu(MENU, a)
            self.actions.append(a)

        self._add_menu_separator()
        a = QAction(u"Đăng ký lại hệ toạ độ VN-2000 / WGS 84 TM", mw)
        a.triggered.connect(self.reregister_crs)
        self.iface.addPluginToVectorMenu(MENU, a)
        self.actions.append(a)
        a = QAction(u"Gỡ các hệ toạ độ do plugin đã thêm…", mw)
        a.triggered.connect(self.unregister_crs)
        self.iface.addPluginToVectorMenu(MENU, a)
        self.actions.append(a)
        self._add_menu_separator()
        a = QAction(QgsApplication.getThemeIcon("/mActionHelpContents.svg"),
                    u"Hướng dẫn sử dụng", mw)
        a.triggered.connect(self.show_help)
        self.iface.addPluginToVectorMenu(MENU, a)
        self.actions.append(a)

        # chuot phai tren lop vector trong bang Layers
        self.layer_action = QAction(icon, u"Chuyển sang lớp điểm (CSV toạ độ VN)…", mw)
        self.layer_action.triggered.connect(self._from_layer_tree)
        try:
            self.iface.addCustomActionForLayerType(
                self.layer_action, u"", _vector_type(), True)
        except Exception:
            self.layer_action = None

        # chuot phai tren file CSV trong Browser
        try:
            from .gui.browser import CsvBrowserProvider
            from qgis.gui import QgsGui
            self.browser_provider = CsvBrowserProvider(self)
            QgsGui.dataItemGuiProviderRegistry().addProvider(self.browser_provider)
        except Exception:
            self.browser_provider = None

        reg = QgsApplication.coordinateReferenceSystemRegistry()
        for sig in (reg.userCrsAdded, reg.userCrsChanged, reg.userCrsRemoved):
            sig.connect(self._crs_changed)

        # Bo tao he toa do o luong chinh: phai dung ngay khi nap plugin, truoc moi
        # thuat toan chay nen (xem dau qgisutil/crsreg.py).
        from .qgisutil import crsreg
        crsreg.install_main_thread_runner()

        QTimer.singleShot(1500, lambda: self.register_crs(force=False, quiet=True))

    def _add_menu_separator(self):
        sep = QAction(self.iface.mainWindow())
        sep.setSeparator(True)
        self.iface.addPluginToVectorMenu(MENU, sep)
        self.actions.append(sep)

    # --------------------------------------------------------------- go
    def unload(self):
        self._reg_busy = False            # dung vong dang ky he toa do neu dang chay
        reg = QgsApplication.coordinateReferenceSystemRegistry()
        for sig in (reg.userCrsAdded, reg.userCrsChanged, reg.userCrsRemoved):
            try:
                sig.disconnect(self._crs_changed)
            except TypeError:
                pass
        for act in self.actions:
            self.iface.removePluginVectorMenu(MENU, act)
        if self.toolbar_action is not None:
            self.iface.removeVectorToolBarIcon(self.toolbar_action)
        for act in self.actions:
            act.deleteLater()
        self.actions = []
        self.toolbar_action = None
        if self.layer_action is not None:
            self.iface.removeCustomActionForLayerType(self.layer_action)
            self.layer_action = None
        if self.browser_provider is not None:
            try:
                from qgis.gui import QgsGui
                QgsGui.dataItemGuiProviderRegistry().removeProvider(self.browser_provider)
            except Exception:
                pass
            self.browser_provider = None
        if self.dock is not None:
            self.dock.cleanup()
            self.iface.removeDockWidget(self.dock)
            self.dock.deleteLater()
            self.dock = None
        if self.dialog is not None:
            self.dialog.close()
            self.dialog = None
        if self.provider is not None:
            QgsApplication.processingRegistry().removeProvider(self.provider)
            self.provider = None

    # -------------------------------------------------------- dock
    def ensure_dock(self):
        if self.dock is None:
            from .gui.dock import CsvVnDock
            self.dock = CsvVnDock(self.iface, self.iface.mainWindow())
            try:
                # xep thanh tab canh Processing Toolbox: du chieu cao, khong chen
                self.iface.addTabifiedDockWidget(_right_area(), self.dock,
                                                 ["ProcessingToolbox"], True)
            except (AttributeError, TypeError):
                self.iface.addDockWidget(_right_area(), self.dock)
            self.dock.setToggleVisibilityAction(self.toolbar_action)
        return self.dock

    def _toggle_dock(self, checked):
        if checked and self.dock is None:
            self.ensure_dock()
            self.dock.setUserVisible(True)

    def show_dock(self, layer=None, csv_path=None):
        dock = self.ensure_dock()
        dock.setUserVisible(True)
        dock.raise_()
        if csv_path:
            dock.open_csv(csv_path)
        elif layer is not None:
            dock.select_layer(layer)
        return dock

    def _from_layer_tree(self):
        layer = self.iface.activeLayer()
        self.show_dock(layer=layer)

    # ---------------------------------------------------- Processing
    def open_algorithm(self, alg_id, checked=False):
        """Mo hop thoai Processing (khong chan cua so QGIS)."""
        import processing
        if self.dialog is not None:
            self.dialog.close()
        params = {}
        layer = self.iface.activeLayer()
        if layer is not None and layer.type() == _vector_type():
            params["INPUT"] = layer.id()
        self.dialog = processing.createAlgorithmDialog(alg_id, params)
        if self.dialog is None:
            self.iface.messageBar().pushWarning(
                MENU, u"Không tìm thấy thuật toán %s trong Processing." % alg_id)
            return
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()

    # --------------------------------------------------- he toa do
    def _crs_changed(self, *args):
        from .qgisutil import crsreg
        crsreg.invalidate()

    def register_crs(self, force=False, quiet=True):
        """Dang ky danh muc he VN - chay o LUONG CHINH, moi nhip QTimer mot he.

        Khong dung QgsTask: he toa do tao lan dau o luong nen se mat dinh nghia
        PROJ khi luong do het han (~30 s), moi phep chuyen sau do hong ma khong
        bao loi - xem dau qgisutil/crsreg.py. Moi he mat ~0,2 s nen chia nho de
        QGIS van bam duoc trong luc dang ky.
        """
        from .core import vncrs
        from .qgisutil import crsreg
        if quiet and (not crsreg.auto_register_enabled() or crsreg.is_up_to_date()):
            return
        if self._reg_busy:
            return
        crsreg.install_main_thread_runner()
        todo = [d for d in vncrs.catalog() if crsreg.needs_registration(d)]
        if not todo:
            return
        if not quiet:
            self.iface.messageBar().pushInfo(
                MENU, u"Đang dựng và kiểm chứng %d hệ toạ độ VN…" % len(todo))
        self._reg_busy = True
        prepared = []

        def step(i):
            if not self._reg_busy:                   # plugin bi go giua chung
                return
            try:
                if i >= len(todo):
                    self._reg_busy = False
                    self._apply_crs(prepared, force, quiet)
                    return
                prepared.extend(crsreg.prepare([todo[i]]))
            except Exception as e:
                self._reg_busy = False
                self.iface.messageBar().pushWarning(
                    MENU, u"Không dựng được hệ toạ độ: %s" % e)
                return
            QTimer.singleShot(0, lambda: step(i + 1))

        QTimer.singleShot(0, lambda: step(0))

    def _apply_crs(self, prepared, force, quiet):
        """Ghi cac he vua dung duoc vao danh sach he toa do nguoi dung cua QGIS."""
        from qgis.core import QgsMessageLog
        from .qgisutil import crsreg
        bar = self.iface.messageBar()
        res = crsreg.apply(prepared, force=force)
        n_add, n_upd = len(res["added"]), len(res["updated"])
        if res["failed"]:
            bar.pushWarning(MENU, u"%d hệ toạ độ không đạt kiểm chứng nên không được thêm "
                                  u"(xem nhật ký)." % len(res["failed"]))
            for d, err in res["failed"]:
                QgsMessageLog.logMessage(u"%s: %s" % (d.name, err), MENU, Qgis.Warning)
        if n_add or n_upd or not quiet:
            bar.pushSuccess(MENU, u"Hệ toạ độ Việt Nam: thêm %d, cập nhật %d, giữ nguyên %d. "
                                  u"Gõ “VN-2000” hoặc “107-45” trong hộp chọn hệ toạ độ để "
                                  u"tìm." % (n_add, n_upd, len(res["same"])))

    def reregister_crs(self):
        from .qgisutil import crsreg
        crsreg.set_auto_register(True)
        self.register_crs(force=True, quiet=False)

    def unregister_crs(self):
        from qgis.PyQt.QtWidgets import QMessageBox
        from .qgisutil import crsreg
        n = len(crsreg.registered_ids())
        if not n:
            self.iface.messageBar().pushInfo(MENU, u"Không có hệ toạ độ nào do plugin thêm.")
            return
        ans = QMessageBox.question(
            self.iface.mainWindow(), MENU,
            u"Gỡ %d hệ toạ độ VN-2000 / WGS 84 TM do plugin đã thêm?\n\n"
            u"Lớp đang dùng các hệ này vẫn giữ định nghĩa đầy đủ trong dự án. Plugin sẽ "
            u"không tự thêm lại khi khởi động cho tới khi bạn chọn “Đăng ký lại”." % n,
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if ans != QMessageBox.Yes:
            return
        removed = crsreg.remove_all()
        crsreg.set_auto_register(False)
        self.iface.messageBar().pushInfo(MENU, u"Đã gỡ %d hệ toạ độ." % removed)

    # --------------------------------------------------------- tro giup
    def show_help(self):
        from .gui.helpview import show_help
        self.dialog_help = show_help(self.iface.mainWindow())


def _vector_type():
    try:
        return Qgis.LayerType.Vector
    except AttributeError:
        return QgsMapLayer.VectorLayer


def _right_area():
    from qgis.PyQt.QtCore import Qt
    return Qt.RightDockWidgetArea
