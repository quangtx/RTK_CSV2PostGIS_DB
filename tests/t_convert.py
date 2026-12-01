# -*- coding: utf-8 -*-
"""Doc CSV -> ban ghi da chuyen he toa do bang lop loi (khong ghi file).

Viec ghi lop thuoc ve trinh ghi cua QGIS, da kiem o t_in_qgis.py. O day chi
kiem phan loi: do cot, dung truong, doi ten/them truong, chuyen he toa do.
    "C:\\Program Files\\QGIS 3.36.0\\bin\\python-qgis.bat" tests\\t_convert.py [file.csv]
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "qgis_plugin"))

from csv2shp_vn.core import convert, detect, schema, sniff, vncrs  # noqa: E402

CSV = sys.argv[1] if len(sys.argv) > 1 else \
    os.path.join(os.path.dirname(ROOT), "RTK_HP_demo3000.csv")

info = sniff.scan(CSV, max_rows=5000)
rows = list(sniff.iter_rows(info))[:2000]
guesses, _ = detect.guess(info, rows)
g = guesses[0]
print("Do duoc: %s  X=%s Y=%s  -> %s" % (g.mode, g.x_col.name, g.y_col.name, g.crs.label))

fields = schema.build(info, fold=True)
by_name = {f.src_name: f for f in fields}
if "Fiexed" in by_name:
    by_name["Fiexed"].name = "trang_thai"
fields.append(schema.FieldDef(None, None, "nguon", "C", 30, 0, True, u"Máy RTK cầm tay"))
fields.append(schema.FieldDef(None, None, "ngay_nhap", "D", 8, 0, True, "20260916"))
schema.apply_dedupe(fields)
errs = schema.validate(fields)
if errs:
    print("[LOI] cau hinh truong:", errs)
    sys.exit(1)
print("Truong ra:", ", ".join("%s:%s" % (f.name, f.dbf_type) for f in fields if f.include))

failed = False
for label, dst in [("EPSG:4326", vncrs.CrsSpec.from_epsg(4326)),
                   ("WGS84 TM 107.75/3", vncrs.CrsSpec.vn_tm(107.75, 3, vncrs.DATUM_WGS84TM))]:
    result = convert.Result()
    t0 = time.time()
    recs = list(convert.iter_records(info, fields, g.x_col.index, g.y_col.index,
                                     g.crs, dst, result))
    result.written = len(recs)
    result.out_path = "(khong ghi file)"
    print("\n--- %s (%.2fs) ---" % (label, time.time() - t0))
    print(result.summary())
    gx, gy, rec = recs[0]
    print("    diem dau: x=%.6f y=%.6f  nguon=%r ngay_nhap=%r" % (gx, gy, rec[-2], rec[-1]))
    if result.written != info.n_rows or rec[-2] != u"Máy RTK cầm tay":
        failed = True
        print("[LOI] so ban ghi hoac gia tri truong moi sai")

print("\n[LOI]" if failed else "\n[OK]  lop loi doc va chuyen du %d ban ghi" % info.n_rows)
sys.exit(1 if failed else 0)
