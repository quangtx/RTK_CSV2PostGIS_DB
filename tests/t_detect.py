# -*- coding: utf-8 -*-
"""Do cot toa do va giai kinh tuyen truc bang lop loi cua plugin.

Lop loi khong import qgis.*, chi can pyproj hoac osgeo, nen chay duoc bang
Python cua QGIS ma khong mo QGIS:
    "C:\\Program Files\\QGIS 3.36.0\\bin\\python-qgis.bat" tests\\t_detect.py [file.csv]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "qgis_plugin"))

from csv2shp_vn.core import detect, sniff  # noqa: E402

CSV = sys.argv[1] if len(sys.argv) > 1 else \
    os.path.join(os.path.dirname(ROOT), "RTK_HP_demo3000.csv")

info = sniff.scan(CSV, max_rows=3000)
rows = list(sniff.iter_rows(info))[:3000]
guesses, _ = detect.guess(info, rows)
for g in guesses:
    print("=== %-11s X=%-6s Y=%-6s diem=%.2f"
          % (g.mode, g.x_col.name, g.y_col.name, g.confidence))
    print("    CRS:", g.crs.label if g.crs else "(chua xac dinh)")
    for n in g.notes:
        print("     -", n)
    for rms, sp in g.alternatives[:2]:
        print("     alt: rms=%10.3f m  %s" % (rms, sp.label))

best = guesses[0]
ok = (best.x_col.name, best.y_col.name) == ("lon1", "lat1") and \
    best.crs is not None and best.crs.lon0 == 107.75
print("\n[OK]  do dung lon1/lat1, KTT 107.75" if ok else "\n[LOI] ket qua do khac mong doi")
sys.exit(0 if ok or len(sys.argv) > 1 else 1)
