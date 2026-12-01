# -*- coding: utf-8 -*-
"""Do tung duong chuyen doi cua csv2shp_vn:csvtopoints bang so.

Chay TRONG QGIS (Python Console hoac qua QGIS MCP), plugin da cai:
    exec(open(r"D:/9 claude/rtk-gnss/csv2shp_vn/tests/t_datum_matrix.py", encoding="utf-8").read())

Moi dong in ra hai sai so, deu tinh bang met:
  value_err   - toa do DA GHI so voi toa do dung (pyproj chieu lat/lon goc cua CSV)
  display_err - nap lai lop, QGIS chieu ve EPSG:4326, so voi lat/lon goc

tests/t_in_qgis.py chi do display_err. Khi toa do ghi sai va file .prj cung
sai theo cung mot cach, hai loi triet tieu nhau: display_err ~ 0 trong khi
value_err ~ 224 m. Vi vay phai do ca hai.

Cuoi cung kiem tra bang ma khi ghi Shapefile TU HOP THOAI (duong nguoi dung
hay dung), vi processing.run voi duong dan chuoi khong tai hien duoc loi do.
"""
import csv, glob, math, os
import processing
import pyproj
from qgis.core import (QgsVectorLayer, QgsCoordinateReferenceSystem,
                       QgsCoordinateTransform, QgsCoordinateTransformContext)

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() \
    else r"D:/9 claude/rtk-gnss/csv2shp_vn/tests"
CSV = os.path.join(os.path.dirname(os.path.dirname(HERE)), "RTK_HP_demo3000.csv")
TMP = os.path.join(os.environ.get("TEMP", "."), "t_datum_matrix")
os.makedirs(TMP, exist_ok=True)

TOW = ("-191.90441429,-39.30318279,-111.45032835,"
       "-0.00928836,0.01975479,-0.00427372,0.252906278")
TM = ("+proj=tmerc +lat_0=0 +lon_0=107.75 +k=0.9999 +x_0=500000 +y_0=0 "
      "+ellps=WGS84 %s+units=m +no_defs")
TRUE_CRS = {
    "wgs84tm": pyproj.CRS.from_proj4(TM % "+towgs84=0,0,0,0,0,0,0 "),
    "vn2000": pyproj.CRS.from_proj4(TM % ("+towgs84=%s " % TOW)),
    "4326": pyproj.CRS.from_epsg(4326),
    "5899": pyproj.CRS.from_epsg(5899),
}

with open(CSV, encoding="utf-8-sig", newline="") as f:
    TRUTH = [(float(r["lon"]), float(r["lat"])) for r in list(csv.DictReader(f))[:300]]


def _hav(lo1, la1, lo2, la2):
    R = 6378137.0
    p1, p2 = math.radians(la1), math.radians(la2)
    a = (math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2)
         * math.sin(math.radians(lo2 - lo1) / 2) ** 2)
    return 2 * R * math.asin(math.sqrt(a))


def measure(tag, params, target, ext):
    out = os.path.join(TMP, tag + ext)
    for f in glob.glob(os.path.join(TMP, tag + ".*")):
        os.remove(f)
    processing.run("csv2shp_vn:csvtopoints", dict(params, INPUT=CSV, OUTPUT=out))
    lyr = QgsVectorLayer(out, tag, "ogr")
    t = pyproj.Transformer.from_crs("EPSG:4326", TRUE_CRS[target], always_xy=True)
    xf = QgsCoordinateTransform(lyr.crs(), QgsCoordinateReferenceSystem.fromEpsgId(4326),
                                QgsCoordinateTransformContext())
    val = disp = 0.0
    for i, ft in enumerate(lyr.getFeatures()):
        if i >= len(TRUTH):
            break
        p = ft.geometry().asPoint()
        tx, ty = t.transform(*TRUTH[i])
        val = max(val, _hav(tx, ty, p.x(), p.y()) if target == "4326"
                  else math.hypot(p.x() - tx, p.y() - ty))
        q = xf.transform(p)
        disp = max(disp, _hav(TRUTH[i][0], TRUTH[i][1], q.x(), q.y()))
    ok = val < 0.01 and disp < 0.01
    print("%s %-26s value_err=%9.3f m  display_err=%9.3f m  towgs84_sau_khi_nap=%s"
          % ("[OK] " if ok else "[LOI]", tag, val, disp, "towgs84" in lyr.crs().toProj()))
    return ok


def encoding_from_dialog():
    """Shapefile ghi tu hop thoai co giu duoc dau tieng Viet khong."""
    try:
        from qgis.PyQt.QtWidgets import QApplication, QPushButton
    except ImportError:
        return None
    out = os.path.join(TMP, "enc_dialog.shp")
    for f in glob.glob(os.path.join(TMP, "enc_dialog.*")):
        os.remove(f)
    dlg = processing.createAlgorithmDialog("csv2shp_vn:csvtopoints", {
        "INPUT": CSV, "SRC_MODE": 0, "DST_MODE": 1, "DST_MERIDIAN": 16,
        "DST_ZONE": 0, "DST_DATUM": 0, "OUTPUT": out,
        "FIELD_OVERRIDES": ["", "nguon", "C", "30", "0", u"Máy RTK cầm tay"]})
    dlg.show()
    [b for b in dlg.findChildren(QPushButton) if b.isVisible() and b.text() == "Run"][0].click()
    import time
    end = time.time() + 15
    while time.time() < end and not os.path.exists(out.replace(".shp", ".cpg")):
        QApplication.processEvents()
        time.sleep(0.05)
    for _ in range(20):
        QApplication.processEvents()
        time.sleep(0.05)
    dlg.close()
    lyr = QgsVectorLayer(out, "enc", "ogr")
    value = next(lyr.getFeatures())["nguon"]
    ok = value == u"Máy RTK cầm tay"
    print("%s %-26s cpg=%s  nguon=%r"
          % ("[OK] " if ok else "[LOI]", "shp tu hop thoai",
             open(out.replace(".shp", ".cpg")).read().strip(), value))
    for layer in list(QgsProject.instance().mapLayers().values()):
        if os.path.normcase(layer.source()).startswith(os.path.normcase(TMP)):
            QgsProject.instance().removeMapLayer(layer.id())
    return ok


AUTO = {"SRC_MODE": 0}
LATLON = {"X_FIELD": "lon", "Y_FIELD": "lat", "SRC_MODE": 1, "SRC_CRS": "EPSG:4326"}
VN = {"DST_MODE": 1, "DST_MERIDIAN": 16, "DST_ZONE": 0, "DST_DATUM": 1}
WT = {"DST_MODE": 1, "DST_MERIDIAN": 16, "DST_ZONE": 0, "DST_DATUM": 0}
E4326 = {"DST_MODE": 0, "DST_CRS": "EPSG:4326"}
E5899 = {"DST_MODE": 0, "DST_CRS": "EPSG:5899"}
README5 = {"X_FIELD": "lon1", "Y_FIELD": "lat1", "SRC_MODE": 1,
           "SRC_CRS": "PROJ4:+proj=tmerc +lat_0=0 +lon_0=107.75 +k=0.9999 "
                      "+x_0=500000.0 +y_0=0.0 +ellps=WGS84 +units=m +no_defs"}

from qgis.core import QgsProject  # noqa: E402  (dung trong encoding_from_dialog)

results = []
for ext in (".shp", ".gpkg"):
    k = ext[1:]
    results += [
        measure("auto_wgs84tm_" + k, dict(AUTO, **WT), "wgs84tm", ext),
        measure("auto_4326_" + k, dict(AUTO, **E4326), "4326", ext),
        measure("auto_vn2000_" + k, dict(AUTO, **VN), "vn2000", ext),
        measure("latlon_vn2000_" + k, dict(LATLON, **VN), "vn2000", ext),
        measure("auto_epsg5899_" + k, dict(AUTO, **E5899), "5899", ext),
        measure("latlon_epsg5899_" + k, dict(LATLON, **E5899), "5899", ext),
        measure("readme5_4326_" + k, dict(README5, **E4326), "4326", ext),
    ]
results.append(encoding_from_dialog())
print("\nTONG: %d/%d dat" % (sum(1 for r in results if r), len(results)))
