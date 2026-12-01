# -*- coding: utf-8 -*-
"""Doi chieu lop trac dia thuan Python (core/geodesy.py) voi pyproj.

Khong can mo QGIS, chi can Python co pyproj (Python cua QGIS co san):
    "C:\\Program Files\\QGIS 3.36.0\\bin\\python-qgis.bat" tests\\t_geodesy.py

Chuan dat: lech duoi 0,1 mm o moi diem thu, ca hai chieu, ca hai kieu datum.
"""
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "qgis_plugin"))

import pyproj  # noqa: E402

from csv2shp_vn.core import geodesy, vncrs  # noqa: E402

TOL = 1e-4          # m
random.seed(7)

worst = {"tm_fwd": 0.0, "tm_inv": 0.0, "vn_fwd": 0.0, "vn_inv": 0.0}
n = 0
for d in vncrs.catalog():
    if d.kind != "tm":
        continue
    ref = pyproj.CRS.from_proj4(d.proj4())
    fwd = pyproj.Transformer.from_crs("EPSG:4326", ref, always_xy=True)
    inv = pyproj.Transformer.from_crs(ref, "EPSG:4326", always_xy=True)
    for _ in range(40):
        lon = d.lon0 + random.uniform(-1.6 if d.zone == 3 else -3.2,
                                      1.6 if d.zone == 3 else 3.2)
        lat = random.uniform(8.3, 23.4)
        ex, ey = fwd.transform(lon, lat)
        gx, gy = d.forward(lon, lat)
        err = ((ex - gx) ** 2 + (ey - gy) ** 2) ** 0.5
        key = "vn_fwd" if d.datum == vncrs.DATUM_VN2000 else "tm_fwd"
        worst[key] = max(worst[key], err)
        rl, rb = inv.transform(ex, ey)
        gl, gb = d.inverse(ex, ey)
        err = geodesy.metres_between(rl, rb, gl, gb)
        key = "vn_inv" if d.datum == vncrs.DATUM_VN2000 else "tm_inv"
        worst[key] = max(worst[key], err)
        n += 1

# kinh/vi do VN-2000
geo = vncrs.by_key("VN2000:geog")
ref = pyproj.CRS.from_proj4(geo.proj4())
fwd = pyproj.Transformer.from_crs("EPSG:4326", ref, always_xy=True)
for _ in range(200):
    lon, lat = random.uniform(102.1, 109.5), random.uniform(8.3, 23.4)
    el, eb = fwd.transform(lon, lat)
    gl, gb = geo.forward(lon, lat)
    worst["vn_fwd"] = max(worst["vn_fwd"], geodesy.metres_between(el, eb, gl, gb))

ok = all(v < TOL for v in worst.values())
for k, v in sorted(worst.items()):
    print("  %-7s lech lon nhat %.3e m" % (k, v))
print("%s %d diem x %d he toa do" % ("[OK] " if ok else "[LOI]", n, len(vncrs.catalog())))
sys.exit(0 if ok else 1)
