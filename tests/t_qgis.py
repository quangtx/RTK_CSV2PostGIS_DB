# -*- coding: utf-8 -*-
"""Kiem thu plugin 3.x trong QGIS chay nen - khong dung profile that cua nguoi dung.

    "C:\\Program Files\\QGIS 3.36.0\\bin\\python-qgis.bat" -u tests\\t_qgis.py

Profile tam: %TEMP%\\csv2shp_vn_test_profile (xoa moi lan chay). Plugin nap thang
tu ma nguon. Moi phep do so voi "su that" tinh bang pyproj - doc lap voi QGIS:

  value_err   toa do GHI trong file so voi pyproj chieu lat/lon goc cua CSV
  display_err nap lai lop, QGIS chieu ve WGS84, so voi lat/lon goc

Ban 2.1.0 dat 7/15 o ma tran nay (xem _luu_tru_2.1.0).
"""
import csv
import glob
import io
import math
import os
import shutil
import sys
import tempfile
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CSV = os.path.join(os.path.dirname(ROOT), "RTK_HP_demo3000.csv")
PROFILE = os.path.join(tempfile.gettempdir(), "csv2shp_vn_test_profile")
OUT = os.path.join(tempfile.gettempdir(), "csv2shp_vn_test_out")
for d in (PROFILE, OUT):
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
os.environ["QGIS_CUSTOM_CONFIG_PATH"] = PROFILE
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(ROOT, "qgis_plugin"))

from qgis.core import (QgsApplication, QgsCoordinateReferenceSystem,  # noqa: E402
                       QgsCoordinateTransform, QgsCoordinateTransformContext,
                       QgsProcessingOutputLayerDefinition, QgsProject,
                       QgsVectorLayer, QgsWkbTypes)

QGS = QgsApplication([], False)
QGS.initQgis()
assert PROFILE.lower().replace("\\", "/") in \
    QgsApplication.qgisSettingsDirPath().lower().replace("\\", "/"), \
    QgsApplication.qgisSettingsDirPath()

sys.path.append(os.path.join(QgsApplication.pkgDataPath(), "python", "plugins"))
from processing.core.Processing import Processing  # noqa: E402
import processing  # noqa: E402
Processing.initialize()

import pyproj  # noqa: E402
from csv2shp_vn.core import vncrs, sniff  # noqa: E402
from csv2shp_vn.provider import Csv2ShpProvider  # noqa: E402
from csv2shp_vn.qgisutil import crsreg  # noqa: E402

PROVIDER = Csv2ShpProvider()
QgsApplication.processingRegistry().addProvider(PROVIDER)

FAIL = []
TOW = ",".join(repr(v) for v in vncrs.TOWGS84_VN2000)


def check(ok, text):
    print(("[OK]  " if ok else "[LOI] ") + text)
    sys.stdout.flush()
    if not ok:
        FAIL.append(text)
    return ok


def hav(lo1, la1, lo2, la2):
    R = 6371008.8
    p1, p2 = math.radians(la1), math.radians(la2)
    a = (math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2)
         * math.sin(math.radians(lo2 - lo1) / 2) ** 2)
    return 2 * R * math.asin(math.sqrt(a))


with io.open(CSV, encoding="utf-8-sig", newline="") as f:
    ROWS = list(csv.DictReader(f))
TRUTH = [(float(r["lon"]), float(r["lat"])) for r in ROWS]

TRUE_CRS = {
    "wgs84tm": pyproj.CRS.from_proj4(
        "+proj=tmerc +lat_0=0 +lon_0=107.75 +k=0.9999 +x_0=500000 +y_0=0 +ellps=WGS84 "
        "+towgs84=0,0,0,0,0,0,0 +units=m +no_defs"),
    "vn2000": pyproj.CRS.from_proj4(
        "+proj=tmerc +lat_0=0 +lon_0=107.75 +k=0.9999 +x_0=500000 +y_0=0 +ellps=WGS84 "
        "+towgs84=%s +units=m +no_defs" % TOW),
    "4326": pyproj.CRS.from_epsg(4326),
    "5899": pyproj.CRS.from_epsg(5899),
}
CTX = QgsCoordinateTransformContext()
W84 = QgsCoordinateReferenceSystem("EPSG:4326")


def layer_of(result):
    out = result["OUTPUT"]
    if isinstance(out, QgsVectorLayer):
        return out
    lyr = QgsProject.instance().mapLayer(out)
    if lyr is not None:
        return lyr
    return QgsVectorLayer(out, "kq", "ogr")


def measure(tag, params, target, n=300, expect=None):
    """Chay csvtopoints, tra ve (value_err, display_err, result, layer)."""
    t0 = time.time()
    res = processing.run("csv2shp_vn:csvtopoints", dict(params))
    lyr = layer_of(res)
    tf = pyproj.Transformer.from_crs("EPSG:4326", TRUE_CRS[target], always_xy=True)
    xf = QgsCoordinateTransform(lyr.crs(), W84, CTX)
    val = disp = 0.0
    for i, ft in enumerate(lyr.getFeatures()):
        if i >= n:
            break
        p = ft.geometry().asPoint()
        tx, ty = tf.transform(*TRUTH[i])
        val = max(val, hav(tx, ty, p.x(), p.y()) if target == "4326"
                  else math.hypot(p.x() - tx, p.y() - ty))
        q = xf.transform(p)
        disp = max(disp, hav(TRUTH[i][0], TRUTH[i][1], q.x(), q.y()))
    ok = (val < 0.005 and disp < 0.005 and lyr.featureCount() == (expect or len(ROWS))
          and res.get("ATTR_ERRORS", 0) == 0)
    check(ok, "%-34s gia tri %8.4f m  hien thi %8.4f m  (tu do: %s / %s)  %d diem  %.1fs  crs=%s"
          % (tag, val, disp, _f(res.get("VALUE_ERROR")), _f(res.get("DISPLAY_ERROR")),
             lyr.featureCount(), time.time() - t0, lyr.crs().description()))
    return val, disp, res, lyr


def _f(v):
    return "—" if v is None or v < 0 else "%.4f" % v


def out_path(name):
    for f in glob.glob(os.path.join(OUT, name + ".*")):
        os.remove(f)
    return os.path.join(OUT, name)


def main():
    print("QGIS %s · profile %s" % (QgsApplication.applicationVersion() if hasattr(
        QgsApplication, "applicationVersion") else "", QgsApplication.qgisSettingsDirPath()))

    # ------------------------------------------------ 1. dang ky he toa do
    print("\n--- 1. Dang ky he toa do vao QGIS ---")
    t0 = time.time()
    res = processing.run("csv2shp_vn:registercrs", {"ACTION": 0})
    check(res["N_ADDED"] == len(vncrs.catalog()) and res["N_FAILED"] == 0,
          "them %d he, loi %d (%.1fs)" % (res["N_ADDED"], res["N_FAILED"], time.time() - t0))
    res = processing.run("csv2shp_vn:registercrs", {"ACTION": 0})
    check(res["N_SAME"] == len(vncrs.catalog()), "chay lai: giu nguyen %d" % res["N_SAME"])
    reg = crsreg.registered()
    worst = 0.0
    for d in vncrs.catalog():
        det = reg[d.name]
        for lon, lat in ((d.lon0 or 106.0) - 1.4, 9.0), ((d.lon0 or 106.0) + 1.4, 23.0):
            ok, err = crsreg.check(d, det.crs, lon, lat)
            worst = max(worst, err if err is not None else 99)
    check(worst < 1e-6, "moi he dang ky: QGIS = cong thuc, lech lon nhat %.2e m" % worst)
    vn = vncrs.tm(vncrs.DATUM_VN2000, 107.75, 3)
    tm = vncrs.tm(vncrs.DATUM_WGS84, 107.75, 3)
    u_vn = QgsCoordinateReferenceSystem(reg[vn.name].crs.authid())
    check(crsreg.identify(u_vn) == vn, "nhan dien %s -> %s" % (u_vn.authid(), vn.key))
    check(crsreg.identify(QgsCoordinateReferenceSystem("EPSG:5899")) is None,
          "EPSG:5899 KHONG bi coi la VN-2000 (QD05)")
    check(crsreg.identify(QgsCoordinateReferenceSystem("EPSG:32648")) ==
          vncrs.tm(vncrs.DATUM_WGS84, 105.0, 6), "EPSG:32648 = WGS84 TM-6 105")
    c = QgsCoordinateReferenceSystem(crsreg.crs_token(tm))
    check(c.authid().startswith("USER:") and crsreg.identify(c) == tm,
          "WKT2 cua WGS84 TM khop sang %s, khong bi ghep EPSG:5899" % c.authid())
    old = QgsCoordinateReferenceSystem.fromProj(
        "+proj=tmerc +lat_0=0 +lon_0=107.75 +k=0.9999 +x_0=500000 +y_0=0 +ellps=WGS84 +units=m +no_defs")
    print("        (doi chung: QGIS tu ghep chuoi PROJ cu thanh %s)" % old.authid())

    # ------------------------------------ 1b. he toa do dung o luong chay nen
    print("\n--- 1b. He toa do sau khi luong nen ket thuc ---")
    lost, wkt_len, ok_after = _crs_after_worker(vncrs.tm(vncrs.DATUM_VN2000, 104.13, 3), vn)
    print("        (doi chung: tao thang o luong nen thi %s)"
          % ("MAT dinh nghia" if lost else "van con - QGIS da sua loi nay"))
    check(wkt_len > 0 and ok_after,
          "qua bo tao o luong chinh: con du dinh nghia (%d ky tu) va QGIS tinh dung" % wkt_len)

    # ------------------------------------------------ 2. phan tich
    print("\n--- 2. Phan tich ---")
    html = os.path.join(OUT, "phan_tich.html")
    a = processing.run("csv2shp_vn:analyzecsv", {"INPUT": CSV, "OUTPUT_HTML_FILE": html})
    check((a["X_COL"], a["Y_COL"]) == ("lon1", "lat1"), "cot X/Y = %s/%s" % (a["X_COL"], a["Y_COL"]))
    check(a["SRC_CRS_KEY"] == tm.key and a["MATCH_RMS"] < 0.001,
          "he nguon %s, khop %.5f m" % (a["SRC_CRS_KEY"], a["MATCH_RMS"]))
    check((a["LON_COL"], a["LAT_COL"]) == ("lon", "lat"), "cot kinh/vi do = lon/lat")
    check(os.path.getsize(html) > 3000, "bao cao HTML %d byte" % os.path.getsize(html))
    token = a["SRC_CRS"]

    # ------------------------------------------------ 3. ma tran datum
    print("\n--- 3. Ma tran he toa do (so voi pyproj) ---")
    vn_tok = crsreg.crs_token(vn)
    tm_tok = crsreg.crs_token(tm)
    sources = {
        "tu do": {},
        "lat/lon": {"X_FIELD": "lon", "Y_FIELD": "lat", "SRC_CRS": "EPSG:4326"},
        "WGS84TM dang ky": {"X_FIELD": "lon1", "Y_FIELD": "lat1",
                            "SRC_CRS": reg[tm.name].crs.authid()},
        "chuoi PROJ README 2.x": {
            "X_FIELD": "lon1", "Y_FIELD": "lat1",
            "SRC_CRS": "PROJ4:+proj=tmerc +lat_0=0 +lon_0=107.75 +k=0.9999 "
                       "+x_0=500000.0 +y_0=0.0 +ellps=WGS84 +units=m +no_defs"},
        "noi Model (WKT2 buoc 1)": {"X_FIELD": a["X_COL"], "Y_FIELD": a["Y_COL"],
                                    "SRC_CRS": token},
    }
    targets = [("WGS84 TM", tm_tok, "wgs84tm"), ("VN-2000 QD05", vn_tok, "vn2000"),
               ("EPSG:4326", "EPSG:4326", "4326"), ("EPSG:5899", "EPSG:5899", "5899")]
    n = 0
    for fmt in (".shp", ".gpkg", "mem"):
        for sname, sp in sources.items():
            for tname, tp, truth in targets:
                if sname not in ("tu do", "lat/lon") and tname in ("EPSG:4326", "EPSG:5899"):
                    continue
                n += 1
                params = dict(sp, INPUT=CSV, DST_CRS=tp)
                params["OUTPUT"] = "TEMPORARY_OUTPUT" if fmt == "mem" else \
                    out_path("m%02d" % n) + fmt
                measure("%s %s -> %s" % (fmt, sname, tname), params, truth)
    # khoa he kieu may RTK
    measure(".gpkg khoa WGS84:107.75:3 -> VN2000:107-45:3", {
        "INPUT": CSV, "X_FIELD": "lon1", "Y_FIELD": "lat1", "SRC_CRS": "WGS84:107.75:3",
        "DST_CRS": "VN2000:107-45:3", "OUTPUT": out_path("khoa") + ".gpkg"}, "vn2000")
    # tham so kieu 2.x
    measure(".shp tham so 2.x (DST_MODE=1)", {
        "INPUT": CSV, "SRC_MODE": 0, "DST_MODE": 1, "DST_MERIDIAN": 16, "DST_ZONE": 0,
        "DST_DATUM": 1, "OUTPUT": out_path("legacy") + ".shp"}, "vn2000")
    measure(".gpkg VN-2000 -> WGS84 TM (chieu nguoc)", {
        "INPUT": _vn_csv(), "X_FIELD": "x", "Y_FIELD": "y", "SRC_CRS": vn_tok,
        "DST_CRS": tm_tok, "OUTPUT": out_path("nguoc") + ".gpkg"}, "wgs84tm")

    # ------------------------------------------------ 4. truong + bang ma
    print("\n--- 4. Truong thuoc tinh, bang ma, ten DBF ---")
    shp = out_path("truong") + ".shp"
    definition = QgsProcessingOutputLayerDefinition(shp)
    definition.createOptions = {"fileEncoding": "windows-1252"}     # nhu hop thoai
    mapping = [
        {"expression": '"lat"', "name": "lat", "type": 6, "length": 0, "precision": 0},
        {"expression": '"lon"', "name": "lon", "type": 10, "length": 0, "precision": 0},
        {"expression": '"Fiexed"', "name": "Trạng thái nghiệm", "type": 10, "length": 12,
         "precision": 0},
        {"expression": "'Máy RTK cầm tay'", "name": "nguon", "type": 10, "length": 30,
         "precision": 0},
        {"expression": "'2026-09-16'", "name": "ngay_nhap", "type": 14, "length": 0,
         "precision": 0},
        {"expression": '"elev" + 100', "name": "cao_do_tuyet_doi", "type": 6, "length": 12,
         "precision": 3},
        {"expression": '"h"', "name": "gio_do", "type": 10, "length": 0, "precision": 0},
    ]
    res = processing.run("csv2shp_vn:csvtopoints", {
        "INPUT": CSV, "DST_CRS": vn_tok, "FIELD_MAPPING": mapping, "ADD_XY": True,
        "OUTPUT": definition})
    lyr = QgsVectorLayer(res["OUTPUT"], "t", "ogr")
    names = [f.name() for f in lyr.fields()]
    check(names == ["lat", "lon", "Trang_thai", "nguon", "ngay_nhap", "cao_do_tuy",
                    "gio_do", "x", "y"], "ten DBF: %s" % names)
    with open(shp[:-4] + ".cpg") as fh:
        cpg = fh.read().strip()
    f0 = next(lyr.getFeatures())
    check(cpg.upper() in ("UTF-8", "UTF8") and f0["nguon"] == u"Máy RTK cầm tay",
          "cpg=%s, nguon=%r (o dau ra dat windows-1252)" % (cpg, f0["nguon"]))
    kinds = {f.name(): f.typeName() for f in lyr.fields()}
    check(kinds["lon"].lower() in ("real", "double") and kinds["ngay_nhap"].lower() == "date",
          "kieu: lon=%s (AUTO_TYPES), ngay_nhap=%s" % (kinds["lon"], kinds["ngay_nhap"]))
    check(abs(f0["cao_do_tuy"] - (float(ROWS[0]["elev"]) + 100)) < 0.001,
          "truong bieu thuc = %s" % f0["cao_do_tuy"])
    check(f0["gio_do"] == ROWS[0]["h"], "gio do giu nguyen chuoi %r" % f0["gio_do"])
    with open(shp[:-4] + ".prj") as fh:
        prj = fh.read()
    check("TOWGS84" in prj, ".prj giu TOWGS84")
    tf = pyproj.Transformer.from_crs("EPSG:4326", TRUE_CRS["vn2000"], always_xy=True)
    ex, ey = tf.transform(*TRUTH[0])
    check(abs(f0["x"] - ex) < 0.001 and abs(f0["y"] - ey) < 0.001,
          "truong x/y = toa do VN-2000 dung (%.3f, %.3f)" % (f0["x"], f0["y"]))
    del lyr

    gpkg = out_path("truong_gpkg") + ".gpkg"
    res = processing.run("csv2shp_vn:csvtopoints", {
        "INPUT": CSV, "DST_CRS": vn_tok, "FIELD_MAPPING": mapping, "OUTPUT": gpkg})
    lyr = QgsVectorLayer(res["OUTPUT"], "g", "ogr")
    names = [f.name() for f in lyr.fields() if f.name() != "fid"]
    check(u"Trạng thái nghiệm" in names and "cao_do_tuyet_doi" in names,
          "GPKG giu ten goc co dau: %s" % names)
    del lyr

    # ------------------------------------------------ 5. dau vao kho
    print("\n--- 5. Dau vao: cp1258, phay thap phan, chi X/Y, lop GDAL ---")
    src_1258 = os.path.join(OUT, "vn1258.csv")
    with io.open(src_1258, "wb") as fh:
        body = u"Tên điểm;Vĩ độ;Kinh độ;Ghi chú\r\n"
        for i, (lo, la) in enumerate(TRUTH[:50]):
            body += u"Điểm đo số %d;%s;%s;Nhà văn hoá thôn Đông\r\n" % (
                i + 1, repr(la).replace(".", ","), repr(lo).replace(".", ","))
        fh.write(sniff.encode_cp1258(body))
    res = processing.run("csv2shp_vn:csvtopoints", {
        "INPUT": src_1258, "DST_CRS": vn_tok, "OUTPUT": out_path("kq_vn1258") + ".gpkg"})
    lyr = QgsVectorLayer(res["OUTPUT"], "c", "ogr")
    f0 = next(lyr.getFeatures())
    check(lyr.featureCount() == 50 and f0[u"Ghi chú"] == u"Nhà văn hoá thôn Đông"
          and f0[u"Tên điểm"] == u"Điểm đo số 1",
          "cp1258 + ';' + phay thap phan: %d diem, %r" % (lyr.featureCount(), f0[u"Ghi chú"]))
    p = f0.geometry().asPoint()
    ex, ey = tf.transform(*TRUTH[0])
    check(math.hypot(p.x() - ex, p.y() - ey) < 0.001, "toa do tu phay thap phan dung")
    del lyr

    only = os.path.join(OUT, "chi_xy.csv")
    with io.open(only, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["STT", "X", "Y", "may"])
        for i, r in enumerate(ROWS[:200]):
            w.writerow([i + 1, r["lat1"], r["lon1"], r["wgs"]])
    val, disp, res, lyr = measure(".gpkg chi X/Y + cot may ghi -> 4326", {
        "INPUT": only, "DST_CRS": "EPSG:4326", "OUTPUT": out_path("kq_chi_xy") + ".gpkg"},
        "4326", n=200, expect=200)
    del lyr

    ogr = QgsVectorLayer(CSV, "keo_tha", "ogr")
    QgsProject.instance().addMapLayer(ogr)
    check(ogr.fields().field("lat").typeName().lower() == "string",
          "lop keo-tha (GDAL): cot lat la chuoi")
    res = processing.run("csv2shp_vn:csvtopoints", {
        "INPUT": ogr.id(), "DST_CRS": vn_tok, "OUTPUT": out_path("ogr") + ".gpkg"})
    lyr = QgsVectorLayer(res["OUTPUT"], "o", "ogr")
    kinds = {f.name(): f.typeName().lower() for f in lyr.fields()}
    check(kinds.get("lat1") in ("real", "double") and kinds.get("Fiexed") in ("string", "text"),
          "tu nhan kieu tu lop chuoi: lat1=%s Fiexed=%s" % (kinds.get("lat1"), kinds.get("Fiexed")))
    check(res["VALUE_ERROR"] < 0.001 and 0 <= res["DISPLAY_ERROR"] < 0.001,
          "tu kiem: gia tri %.4f, hien thi %.4f" % (res["VALUE_ERROR"], res["DISPLAY_ERROR"]))
    del lyr

    # ------------------------------------------------ 6. giai kinh tuyen truc
    print("\n--- 6. Giai kinh tuyen truc tu lop ---")
    gp = out_path("giai") + ".gpkg"
    processing.run("csv2shp_vn:csvtopoints", {
        "INPUT": CSV, "DST_CRS": vn_tok, "ADD_XY": True, "OUTPUT": gp})
    s = processing.run("csv2shp_vn:solvemeridian", {
        "INPUT": gp, "X_FIELD": "x", "Y_FIELD": "y", "LON_FIELD": "lon", "LAT_FIELD": "lat"})
    check(s["BEST_CRS_KEY"] == vn.key and s["RMS"] < 0.001 and 0 <= s["QGIS_RMS"] < 0.001,
          "lop VN-2000 -> %s rms %.5f / QGIS %.5f" % (s["BEST_CRS_KEY"], s["RMS"], s["QGIS_RMS"]))
    s = processing.run("csv2shp_vn:solvemeridian", {
        "INPUT": gp, "X_FIELD": "lon1", "Y_FIELD": "lat1"})
    check(s["BEST_CRS_KEY"] == tm.key and s["RMS"] < 0.002,
          "X/Y may ghi, kinh/vi do tu hinh hoc -> %s rms %.5f" % (s["BEST_CRS_KEY"], s["RMS"]))

    # ------------------------------------------------ 7. go dang ky
    print("\n--- 7. Go he toa do ---")
    r = processing.run("csv2shp_vn:registercrs", {"ACTION": 1})
    check(r["N_REMOVED"] == len(vncrs.catalog()) and not crsreg.registered(),
          "go %d he" % r["N_REMOVED"])
    measure(".gpkg khi CHUA dang ky: tu do -> VN-2000", {
        "INPUT": CSV, "DST_CRS": vn_tok, "OUTPUT": out_path("khong_dk") + ".gpkg"}, "vn2000")


def _crs_after_worker(poison, live):
    """Loi QGIS 3.36: CRS tao lan DAU o luong phu mat dinh nghia PROJ khi luong
    do ket thuc - isValid() van True nhung toWkt() rong, moi phep chuyen va moi
    file ghi ra sau do deu hong ma khong bao loi. Plugin phai tao CRS o luong
    chinh (crsreg.call_main), luong nen chi dung ban sao.

    Tra ve (cach cu co mat dinh nghia khong, do dai WKT qua bo tao, QGIS tinh dung khong).
    """
    import threading
    from qgis.PyQt.QtCore import QEventLoop

    def wait_for(cond, limit=5.0):
        end = time.time() + limit
        while time.time() < end:
            if cond():
                return True
            time.sleep(0.05)
        return False

    # 1. Cach cu. He ngoai danh muc: co hong cung khong anh huong muc kiem thu khac.
    wkt = crsreg.wkt_for(poison)
    t = threading.Thread(target=lambda: QgsCoordinateReferenceSystem.fromWkt(wkt).toWkt())
    t.start()
    t.join()
    # join() ve ngay khi ham Python xong, con luong cua he dieu hanh tat sau do
    # vai chuc ms - bo nho dem QGIS chi hong khi luong tat han.
    lost = wait_for(lambda: len(QgsCoordinateReferenceSystem.fromWkt(wkt).toWkt()) == 0)

    # 2. Ban va: luong nen nho luong chinh dung ho.
    crsreg.install_main_thread_runner()
    loop = QEventLoop()

    def work():                       # dung duong di cua thuat toan khi chay nen
        try:
            crsreg.crs_for(live).toWkt()
        finally:
            loop.quit()

    w = threading.Thread(target=work)
    w.start()
    loop.exec_()                      # luong chinh phai ranh de dung CRS ho luong nen
    w.join()
    time.sleep(1.5)                   # cho luong nen tat han roi moi kiem tra
    crs = crsreg.crs_for(live)
    ok, _ = crsreg.check(live, crs)
    return lost, len(crs.toWkt()), ok


def _vn_csv():
    """CSV toa do VN-2000 (tinh bang pyproj) de thu chieu nguoc."""
    path = os.path.join(OUT, "vn2000_xy.csv")
    tf = pyproj.Transformer.from_crs("EPSG:4326", TRUE_CRS["vn2000"], always_xy=True)
    with io.open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["x", "y"])
        for lo, la in TRUTH:
            x, y = tf.transform(lo, la)
            w.writerow(["%.4f" % x, "%.4f" % y])
    return path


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



