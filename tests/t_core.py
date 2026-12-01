# -*- coding: utf-8 -*-
"""Lop loi (khong QGIS): do cot, giai kinh tuyen truc, goi y tu cot may ghi, ten truong.

    "C:\\Program Files\\QGIS 3.36.0\\bin\\python-qgis.bat" tests\\t_core.py [file.csv]
"""
import csv
import io
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "qgis_plugin"))

from csv2shp_vn.core import detect, schema, sniff, vncrs  # noqa: E402

CSV = sys.argv[1] if len(sys.argv) > 1 else \
    os.path.join(os.path.dirname(ROOT), "RTK_HP_demo3000.csv")
FAIL = []


def check(ok, text):
    print(("[OK]  " if ok else "[LOI] ") + text)
    if not ok:
        FAIL.append(text)


# 1. do cot + giai kinh tuyen truc tren file mau
t0 = time.time()
info, sample = sniff.scan(CSV, max_rows=50000)
guesses, _ = detect.guess(info, sample)
dt = time.time() - t0
g = guesses[0]
print("    %s X=%s Y=%s  -> %s  (%.2f s)" % (g.mode, g.x_col.name, g.y_col.name,
                                            g.crs.label if g.crs else "?", dt))
for level, note in g.notes:
    print("      [%s] %s" % (level, note))
check((g.x_col.name, g.y_col.name) == ("lon1", "lat1"), "chon dung cot lon1/lat1")
check(g.crs == vncrs.tm(vncrs.DATUM_WGS84, 107.75, 3), "giai ra WGS84 TM 107.75 mui 3")
check(g.best is not None and g.best.rms < 0.001, "sai so khop < 1 mm (%.5f)" % g.best.rms)
second = g.solutions[1]
check(second.crs == vncrs.tm(vncrs.DATUM_VN2000, 107.75, 3)
      and 223.0 < second.rms < 225.0 and second.centered < 0.01,
      "phuong an 2 la VN-2000 cung KTT, lech deu ~224 m (%.3f m)" % second.rms)
check(g.hint is not None and g.hint.column.name == "wgs", "nhan ra cot wgs do may ghi")
check(dt < 5.0, "thoi gian do + giai < 5 s")

# 2. file chi co X/Y + cot wgs -> dung goi y, co kiem tra nguoc
tmp = tempfile.mkdtemp()
only_xy = os.path.join(tmp, "only_xy.csv")
with io.open(CSV, encoding="utf-8-sig", newline="") as f, \
        io.open(only_xy, "w", encoding="utf-8", newline="") as o:
    rows = list(csv.DictReader(f))
    w = csv.writer(o, delimiter=";")
    w.writerow(["STT", "X (m)", "Y (m)", "may"])
    for i, r in enumerate(rows[:500]):
        w.writerow([i + 1, r["lat1"], r["lon1"], r["wgs"]])
info2, sample2 = sniff.scan(only_xy)
check(info2.delimiter == ";", "do dau phan cach ';'")
g2 = detect.guess(info2, sample2)[0][0]
check((g2.x_col.name, g2.y_col.name) == ("Y (m)", "X (m)"),
      "dao dung cap cot khi X la huong Bac (%s/%s)" % (g2.x_col.name, g2.y_col.name))
check(g2.source == "hint" and g2.crs == vncrs.tm(vncrs.DATUM_WGS84, 107.75, 3),
      "dung goi y tu cot 'may' khi khong giai duoc")

# 3. doc cp1258 + ten cot tieng Viet
p1258 = os.path.join(tmp, "vn1258.csv")
with io.open(p1258, "wb") as fh:
    fh.write(sniff.encode_cp1258(
        u"Tên điểm,Vĩ độ,Kinh độ,Ngày đo\r\n"
        u"Nhà văn hoá,21.1047,107.4872,16/09/2026\r\n"
        u"Điểm đo số 2,21.1048,107.4873,17/09/2026\r\n"))
info3, sample3 = sniff.scan(p1258)
check(info3.encoding == "cp1258", "do bang ma cp1258 (%s)" % info3.encoding)
g3 = detect.guess(info3, sample3)[0][0]
check(g3.mode == "geographic" and g3.x_col.name == u"Kinh độ", "nhan cot kinh/vi do co dau")
check(info3.column(u"Ngày đo").dtype == sniff.T_DATE, "nhan ngay dd/mm/yyyy")

# 4. ten truong
names = schema.normalize_names([u"Ghi chú chi tiết", u"Ghi chú chi tiết 2", u"1abc", u"lat"], dbf=True)
check(names == [u"Ghi_chu_ch", u"Ghi_chu__1", u"f_1abc", u"lat"], "ten DBF: %s" % names)
names = schema.normalize_names([u"Ghi chú", u"ghi chú"], dbf=False)
check(names == [u"Ghi chú", u"ghi chú_1"], "ten GPKG giu dau, khu trung: %s" % names)
k, w_, d = schema.infer(info.column("lat"), dbf=True)
check((k, d) == (schema.K_DOUBLE, 10) and w_ <= 19, "kieu lat: %s(%d,%d)" % (k, w_, d))

# 5. khoa he toa do
for text, key in [("WGS84:107.75:3", "WGS84:107.75:3"), ("vn-2000:105-45:3", "VN2000:105.75:3"),
                  ("VN2000:geog", "VN2000:geog"), ("VN2000 / 108.5 / 6", "VN2000:108.5:6")]:
    d_ = vncrs.parse_key(text)
    check(d_ is not None and d_.key == key, "parse_key(%r) -> %s" % (text, d_ and d_.key))
check(vncrs.parse_key("Fixed") is None, "khong nham chuoi thuong la khoa he toa do")
check(len(vncrs.catalog()) == 39, "danh muc 39 he (%d)" % len(vncrs.catalog()))
check(vncrs.meridian_hint(105.5).find(u"Thái Bình") >= 0, "goi y Thai Binh = 105°30'")

print("\n" + ("[OK]  TAT CA DAT" if not FAIL else "[LOI] %d muc sai" % len(FAIL)))
sys.exit(1 if FAIL else 0)
