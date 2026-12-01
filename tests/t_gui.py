# -*- coding: utf-8 -*-
"""Kiem thu bang dieu khien (dock) o che do offscreen, profile tam.

    "C:\\Program Files\\QGIS 3.36.0\\bin\\python-qgis.bat" -u tests\\t_gui.py [thu_muc_anh]

Mo CSV mau, cho phan tich chay nen, kiem cac o duoc dien san, roi chay chuyen
doi qua Task Manager va kiem lop ket qua duoc nap vao du an.
"""
import os
import shutil
import sys
import tempfile
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CSV = os.path.join(os.path.dirname(ROOT), "RTK_HP_demo3000.csv")
SHOTS = sys.argv[1] if len(sys.argv) > 1 else None
PROFILE = os.path.join(tempfile.gettempdir(), "csv2shp_vn_gui_profile")
OUT = os.path.join(tempfile.gettempdir(), "csv2shp_vn_gui_out")
for d in (PROFILE, OUT):
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
os.environ["QGIS_CUSTOM_CONFIG_PATH"] = PROFILE
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(ROOT, "qgis_plugin"))

from qgis.core import QgsApplication, QgsProject, QgsVectorLayer  # noqa: E402
from qgis.PyQt.QtCore import QCoreApplication  # noqa: E402

QGS = QgsApplication([], True)
QGS.initQgis()
sys.path.append(os.path.join(QgsApplication.pkgDataPath(), "python", "plugins"))
from processing.core.Processing import Processing  # noqa: E402
Processing.initialize()

from csv2shp_vn.core import vncrs  # noqa: E402
from csv2shp_vn.provider import Csv2ShpProvider  # noqa: E402
from csv2shp_vn.qgisutil import crsreg  # noqa: E402

PROVIDER = Csv2ShpProvider()          # phai giu tham chieu (xem provider.py)
QgsApplication.processingRegistry().addProvider(PROVIDER)
FAIL = []


def check(ok, text):
    print(("[OK]  " if ok else "[LOI] ") + text)
    sys.stdout.flush()
    if not ok:
        FAIL.append(text)


def wait(cond, timeout=60):
    end = time.time() + timeout
    while time.time() < end:
        QCoreApplication.processEvents()
        if cond():
            return True
        time.sleep(0.02)
    return False


def shot(widget, name):
    if SHOTS:
        os.makedirs(SHOTS, exist_ok=True)
        widget.grab().save(os.path.join(SHOTS, name))


def main():
    t0 = time.time()
    res = crsreg.sync()
    check(len(res["added"]) == len(vncrs.catalog()), "dang ky %d he (%.1fs)"
          % (len(res["added"]), time.time() - t0))

    from csv2shp_vn.gui.dock import CsvVnDock
    dock = CsvVnDock(None)
    dock.resize(460, 1100)
    dock.show()
    wait(lambda: False, 0.3)

    layer = dock.open_csv(CSV)
    check(layer is not None and layer.providerType() == "delimitedtext",
          "mo CSV bang delimitedtext: %s" % (layer and layer.source()[:60]))
    check(QgsProject.instance().mapLayer(layer.id()) is not None, "lop CSV nap vao du an")
    ok = wait(lambda: dock.analysis is not None, 60)
    check(ok, "phan tich nen xong")
    a = dock.analysis
    check((dock.fx.currentField(), dock.fy.currentField()) == ("lon1", "lat1"),
          "dien san cot X/Y = %s/%s" % (dock.fx.currentField(), dock.fy.currentField()))
    d = crsreg.identify(dock.src.crs())
    check(d == vncrs.tm(vncrs.DATUM_WGS84, 107.75, 3),
          "dien san he nguon = %s (%s)" % (d and d.key, dock.src.crs().authid()))
    check(len(dock.fmap.mapping()) == 12, "bang truong co %d dong" % len(dock.fmap.mapping()))
    check(dock.cb_pair.count() == 2, "2 cap cot de chon: %s"
          % [dock.cb_pair.itemText(i) for i in range(dock.cb_pair.count())])
    html = dock.report.toHtml()
    check(u"Xếp hạng" in html and u"Hồ sơ từng cột" in html, "bao cao hien trong the Bao cao")
    wait(lambda: False, 0.5)
    text = dock.lbl_crs.text()
    check(u"Kiểm tra ngược" in text, "nhan kiem tra he toa do: %s" % text[:80])

    # doi he dich sang VN-2000 107-45, ghi GeoPackage
    vn = vncrs.tm(vncrs.DATUM_VN2000, 107.75, 3)
    dock.dst.setCrs(crsreg.crs_for(vn))
    wait(lambda: False, 0.5)
    check(u"dịch datum" in dock.lbl_crs.text(), "bao co dich datum ~224 m")
    shot(dock, "dock_phan_tich.png")
    gpkg = os.path.join(OUT, "kq_dock.gpkg")
    dock.out.setValue(gpkg)
    dock.chk_xy.setChecked(True)
    params = dock.params()
    check(params["X_FIELD"] == "lon1" and params["AUTO_TYPES"] is False,
          "tham so tu bang dieu khien")
    dock.run()
    ok = wait(lambda: dock._run is None, 120)
    check(ok, "chuyen doi chay xong trong Task Manager")
    status = dock.lbl_status.text()
    check(u"Đã ghi 3000 điểm" in status, "trang thai: %s" % _plain(status))
    check(u"Tự kiểm tra" in status and u"✖" not in status, "tu kiem tra dat")
    out_layers = [l for l in QgsProject.instance().mapLayers().values()
                  if l.source().split("|")[0].replace("\\", "/").lower()
                  == gpkg.replace("\\", "/").lower()]
    check(len(out_layers) == 1, "lop ket qua da nap vao du an (%d)" % len(out_layers))
    if out_layers:
        lyr = out_layers[0]
        check(lyr.featureCount() == 3000 and crsreg.identify(lyr.crs()) == vn,
              "lop ket qua: %d diem, he %s" % (lyr.featureCount(), lyr.crs().description()))
        names = [f.name() for f in lyr.fields()]
        check("x" in names and "y" in names, "co truong x/y")
    log = dock.log.toPlainText()
    check("processing.run" in log, "nhat ky co lenh Python")
    shot(dock, "dock_ket_qua.png")

    # doi sang cap lon/lat, Shapefile, chuan hoa ten
    dock.cb_pair.setCurrentIndex(1)
    dock._pair_chosen(1)
    wait(lambda: False, 0.3)
    check((dock.fx.currentField(), dock.fy.currentField()) == ("lon", "lat")
          and dock.src.crs().authid() == "EPSG:4326", "chon cap lon/lat -> EPSG:4326")
    shp = os.path.join(OUT, "kq_dock.shp")
    dock.out.setValue(shp)
    dock.fmap.appendField(_field(u"Ghi chú công trình"), u"'Nhà văn hoá'")
    dock._dbf_names()
    names = [m.field.name() for m in dock.fmap.mapping()]
    check(u"Ghi_chu_co" in names, "chuan hoa ten SHP: %s" % names[-1])
    dock.run()
    ok = wait(lambda: dock._run is None, 120)
    lyr = QgsVectorLayer(shp, "s", "ogr")
    f0 = next(lyr.getFeatures()) if lyr.isValid() else None
    check(ok and f0 is not None and f0["Ghi_chu_co"] == u"Nhà văn hoá",
          "Shapefile tu bang dieu khien giu dau: %r" % (f0 and f0["Ghi_chu_co"]))
    import csv as _csv, io as _io
    with _io.open(CSV, encoding="utf-8-sig") as fh:
        r0 = next(_csv.DictReader(fh))
    bad = [n for n in ("lat", "lon", "elev", "lat1", "lon1", "err")
           if f0 is None or f0[n] is None or abs(float(f0[n]) - float(r0[n])) > 1e-6]
    check(not bad, "truong so trong Shapefile doc lai dung (sai: %s)" % bad)
    status = _plain(dock.lbl_status.text())
    check(u"khớp" in status and u"khác" not in status, "tu kiem tra thuoc tinh: %s" % status)
    shot(dock, "dock_shp.png")
    dock.cleanup()
    print("\nThoi gian: %.1f s" % (time.time() - t0))


def _field(name):
    from qgis.core import QgsField
    from qgis.PyQt.QtCore import QVariant
    return QgsField(name, QVariant.String, "string", 40)


def _plain(html):
    import re
    return re.sub(r"<[^>]+>", " ", html).strip()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        FAIL.append("ngoai le")
    print("\n" + ("[OK]  TAT CA DAT" if not FAIL else "[LOI] %d muc sai:\n  - %s"
                  % (len(FAIL), "\n  - ".join(FAIL))))
    sys.stdout.flush()
    os._exit(1 if FAIL else 0)

