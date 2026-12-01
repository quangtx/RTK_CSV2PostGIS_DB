# -*- coding: utf-8 -*-
"""Kiem chung bo thuat toan Processing bang chinh API cua QGIS.

Chay bang Python cua QGIS:
    "C:\\Program Files\\QGIS 3.36.0\\bin\\python-qgis.bat" tests\\t_in_qgis.py [file.csv]

Phep do quan trong nhat nam o buoc 5: ghi lop ra ca hai kieu datum, nap lai
bang QGIS, chieu nguoc ve WGS84 roi so voi kinh/vi do goc trong CSV. Neu he
toa do ghi kem lop bi sai thi cho nay se lech 190-230 m - loi ma nhin ban do
khong the phat hien duoc.
"""
import os, sys, math, io, csv, traceback

OK = "[OK]  "
NO = "[LOI] "
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DEFAULT_CSV = os.path.join(os.path.dirname(ROOT), "RTK_HP_demo3000.csv")


def haversine_m(lon1, lat1, lon2, lat2):
    R = 6378137.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin((p2 - p1) / 2) ** 2 +
         math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 2 * R * math.asin(math.sqrt(a))


def main():
    from qgis.core import (QgsApplication, QgsVectorLayer, QgsProcessingContext,
                           QgsProcessingFeedback, QgsCoordinateReferenceSystem,
                           QgsCoordinateTransform, QgsCoordinateTransformContext,
                           QgsPointXY)

    csv_path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_CSV
    if not os.path.isfile(csv_path):
        print("[BO QUA] khong thay file CSV: %s" % csv_path)
        return 0

    QgsApplication.setPrefixPath(os.environ.get("QGIS_PREFIX_PATH", ""), True)
    qgs = QgsApplication([], False)
    qgs.initQgis()
    print(OK + "QGIS khoi tao")

    # Nap plugin thang tu thu muc ma nguon, khong phu thuoc da cai hay chua.
    plugin_parent = os.path.join(ROOT, "qgis_plugin")
    if plugin_parent not in sys.path:
        sys.path.insert(0, plugin_parent)
    from csv2shp_vn.provider import Csv2ShpProvider
    print(OK + "Nap plugin tu %s" % plugin_parent)

    # 1. Provider dang ky duoc
    prov = Csv2ShpProvider()
    reg = QgsApplication.processingRegistry()
    reg.addProvider(prov)
    print(OK + "Provider id=%r  ten=%r" % (prov.id(), prov.name()))

    # 2. Du ba thuat toan, va moi thuat toan dung duoc tham so cua no
    want = {"analyzecsv", "csvtopoints", "solvemeridian"}
    have = set()
    for a in prov.algorithms():
        have.add(a.name())
        print("        %s:%-14s %d tham so  -> %s"
              % (prov.id(), a.name(), len(a.parameterDefinitions()), a.displayName()))
    if want - have:
        print(NO + "Thieu thuat toan: %s" % ", ".join(sorted(want - have)))
        return 1

    # 3. Tim lai qua registry chung, dung nhu Processing Toolbox lam
    for name in sorted(want):
        if reg.algorithmById("csv2shp_vn:" + name) is None:
            print(NO + "Khong tim thay csv2shp_vn:%s qua registry chung" % name)
            return 1
    print(OK + "Ca ba thuat toan deu tim thay qua registry chung")

    class Fb(QgsProcessingFeedback):
        def __init__(self):
            super(Fb, self).__init__()
            self.errors = []

        def pushInfo(self, m):
            print("        | %s" % m)

        def reportError(self, m, fatalError=False):
            self.errors.append(m)
            print("        ! %s" % m)

    def run(alg_id, params):
        # Khong dung Processing.initialize(): no nap MOI plugin trong profile,
        # mot plugin hong la sap ca tien trinh. Goi thang alg.run() tuong duong.
        alg = reg.algorithmById(alg_id).create()
        alg.initAlgorithm()
        fb = Fb()
        res, ok = alg.run(params, QgsProcessingContext(), fb)
        if not ok:
            raise RuntimeError("%s chay that bai" % alg_id)
        return res

    # 4. Phan tich CSV
    print("\n--- 1. Phan tich CSV ---")
    tmp = os.path.join(os.environ.get("TEMP", "."), "t_in_qgis_out")
    res = run("csv2shp_vn:analyzecsv", {
        "INPUT": csv_path,
        "OUTPUT_HTML_FILE": os.path.join(tmp, "bao_cao.html")})
    print(OK + "Cot X=%s (#%s)  Cot Y=%s (#%s)"
          % (res["X_COL"], res["X_INDEX"], res["Y_COL"], res["Y_INDEX"]))
    print(OK + "He toa do nguon: %s" % res["SRC_CRS_LABEL"])
    print(OK + "Sai so khop: %s m" % res["MATCH_RMS"])
    html = res["OUTPUT_HTML_FILE"]
    if not (html and os.path.isfile(html) and os.path.getsize(html) > 500):
        print(NO + "Khong ghi duoc bao cao HTML: %r" % html)
        return 1
    print(OK + "Bao cao: %s (%d byte)" % (html, os.path.getsize(html)))
    if not res["SRC_CRS"]:
        print(NO + "Khong giai duoc he toa do nguon")
        return 1

    # 5. Chuyen doi + do lai bang cach chieu nguoc ve WGS84
    with io.open(csv_path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    truth = None
    for lon_key, lat_key in (("lon", "lat"), ("Lon", "Lat")):
        if rows and lon_key in rows[0] and lat_key in rows[0]:
            truth = [(float(r[lon_key]), float(r[lat_key])) for r in rows[:300]]
            break

    wgs84 = QgsCoordinateReferenceSystem.fromEpsgId(4326)
    ctx4326 = QgsCoordinateTransformContext()

    print("\n--- 2. CSV sang lop diem ---")
    for tag, datum_index in ((u"WGS84 TM", 0), (u"VN-2000 quoc gia", 1)):
        out = os.path.join(tmp, "kq_%d.shp" % datum_index)
        res = run("csv2shp_vn:csvtopoints", {
            "INPUT": csv_path, "SRC_MODE": 0,
            "DST_MODE": 1, "DST_MERIDIAN": 16, "DST_ZONE": 0,
            "DST_DATUM": datum_index, "OUTPUT": out})
        lyr = QgsVectorLayer(res["OUTPUT"], "kq", "ogr")
        if not lyr.isValid():
            print(NO + "Khong nap lai duoc %s" % res["OUTPUT"])
            return 1
        print(OK + "%s: %d diem, CRS=%s"
              % (tag, lyr.featureCount(),
                 lyr.crs().authid() or lyr.crs().description()))
        if truth is None:
            print("        (file khong co cot lon/lat, bo qua phep do nguoc)")
            continue
        xform = QgsCoordinateTransform(lyr.crs(), wgs84, ctx4326)
        worst = 0.0
        for i, feat in enumerate(lyr.getFeatures()):
            if i >= len(truth):
                break
            p = xform.transform(feat.geometry().asPoint())
            worst = max(worst, haversine_m(truth[i][0], truth[i][1], p.x(), p.y()))
        verdict = OK if worst < 0.01 else NO
        print(verdict + "%s: chieu nguoc ve WGS84 lech lon nhat %.4f m"
              % (tag, worst))
        if worst >= 0.01:
            print("        He toa do ghi kem lop KHONG khop toa do da ghi.")
            return 1

    # 6. Giai kinh tuyen truc tu lop vua tao (dung hinh hoc cua lop)
    print("\n--- 3. Giai kinh tuyen truc ---")
    src_layer = os.path.join(tmp, "kq_1.shp")
    if truth is not None:
        res = run("csv2shp_vn:solvemeridian", {
            "INPUT": src_layer, "X_FIELD": "lon1", "Y_FIELD": "lat1"})
        print(OK + "Khop nhat: %s" % res["BEST_CRS_LABEL"])
        print(OK + "Sai so: %.6f m tren %d diem" % (res["RMS"], res["N_POINTS"]))
        if res["RMS"] > 0.01:
            print(NO + "Sai so qua lon, dang le phai tai lap dung X/Y trong bang")
            return 1

    print("\n" + OK + "TAT CA DAT")
    return 0


if __name__ == "__main__":
    try:
        code = main()
    except Exception:
        traceback.print_exc()
        code = 1
    sys.stdout.flush()
    sys.stderr.flush()
    # QGIS chay ngoai giao dien hay sap luc don dep (cac lop van con tham chieu),
    # lam ma thoat thanh 0xC0000005 du bai do da chay xong. Thoat thang de ma
    # thoat phan anh dung ket qua kiem tra.
    os._exit(code)
