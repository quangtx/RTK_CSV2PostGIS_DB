# -*- coding: utf-8 -*-
"""Dong goi plugin QGIS:  python build.py [all | zip | exe | icon]

  zip   (mac dinh) nen qgis_plugin/csv2shp_vn thanh dist/csv2shp_vn.zip va sinh
        dist/plugins.xml - kho plugin rieng cho QGIS:
          * cai tay: Plugins > Manage and Install Plugins > Install from ZIP
          * hoac them kho: Plugins > Manage and Install Plugins > Settings >
            Add... > URL = duong dan file:///.../dist/plugins.xml
            (co the de tren o mang dung chung) -> QGIS tu bao khi co ban moi.
  exe   dist/CaiDat_CSV2SHP_VN_<ban>.exe - trinh cai mot file cho nguoi dung
        khong ranh ky thuat: bam dup, bam mot nut, xong (xem installer/).
  icon  ve lai qgis_plugin/csv2shp_vn/icon.png
  all   zip + exe

San pham la plugin QGIS; ban .exe chi la trinh CAI DAT, khong phai chuong trinh
chay rieng. Chay bang Python co PyQt5 + Pillow + PyInstaller (vi du
C:\\Python312\\python.exe), khong can Python cua QGIS.
"""
from __future__ import annotations
import configparser, datetime, io, os, shutil, subprocess, sys, zipfile
from xml.sax.saxutils import escape

ROOT = os.path.dirname(os.path.abspath(__file__))
PLUGIN_NAME = "csv2shp_vn"
PLUGIN_DIR = os.path.join(ROOT, "qgis_plugin", PLUGIN_NAME)
INSTALLER = os.path.join(ROOT, "installer")
DIST = os.path.join(ROOT, "dist")
WORK = os.path.join(ROOT, "_build")
SKIP_DIRS = {"__pycache__", ".git", ".idea", ".vscode"}
SKIP_EXT = (".pyc", ".pyo", ".bak", ".orig")


def log(msg):
    print("[build] " + msg)


# --------------------------------------------------------------- icon
def make_icon(size=64, path=None):
    """Ve icon bang QPainter: luoi ban do + ghim toa do + chu VN."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt5.QtCore import Qt, QPointF, QRectF
    from PyQt5.QtGui import QBrush, QColor, QFont, QImage, QPainter, QPen, QPolygonF
    from PyQt5.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])  # noqa: F841

    s = int(size)
    img = QImage(s, s, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    r = s / 256.0
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(QColor("#1b6ca8")))
    p.drawRoundedRect(QRectF(2 * r, 2 * r, s - 4 * r, s - 4 * r), 40 * r, 40 * r)
    p.setPen(QPen(QColor(255, 255, 255, 70), max(1.0, 3 * r)))
    for i in range(1, 4):
        v = 2 * r + (s - 4 * r) * i / 4.0
        p.drawLine(int(v), int(14 * r), int(v), int(s - 14 * r))
        p.drawLine(int(14 * r), int(v), int(s - 14 * r), int(v))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(QColor("#ffd166")))
    cx, cy, rad = s / 2.0, s * 0.40, s * 0.155
    p.drawEllipse(QPointF(cx, cy), rad, rad)
    p.drawPolygon(QPolygonF([QPointF(cx - rad * 0.72, cy + rad * 0.72),
                             QPointF(cx + rad * 0.72, cy + rad * 0.72),
                             QPointF(cx, cy + rad * 2.35)]))
    p.setBrush(QBrush(QColor("#1b6ca8")))
    p.drawEllipse(QPointF(cx, cy), rad * 0.40, rad * 0.40)
    p.setPen(QPen(QColor("#ffffff")))
    f = QFont("Arial", int(s * 0.145))
    f.setBold(True)
    p.setFont(f)
    p.drawText(0, int(s * 0.70), s, int(s * 0.26), Qt.AlignCenter, "VN")
    p.end()

    png = path or os.path.join(PLUGIN_DIR, "icon.png")
    img.save(png, "PNG")
    log("icon %d px -> %s" % (s, png))
    return png


def make_ico():
    """icon.ico cho trinh cai: ve o 256 px roi gop nhieu co vao mot file."""
    from PIL import Image
    os.makedirs(INSTALLER, exist_ok=True)
    big = os.path.join(INSTALLER, "icon_256.png")
    make_icon(256, big)
    ico = os.path.join(INSTALLER, "icon.ico")
    Image.open(big).save(ico, sizes=[(16, 16), (24, 24), (32, 32), (48, 48),
                                     (64, 64), (128, 128), (256, 256)])
    log("icon.ico -> " + ico)
    return ico


# ---------------------------------------------------------------- zip
def metadata():
    cfg = configparser.ConfigParser(interpolation=None)
    with io.open(os.path.join(PLUGIN_DIR, "metadata.txt"), encoding="utf-8") as f:
        cfg.read_file(f)
    return dict(cfg.items("general"))


def build_zip():
    if not os.path.isfile(os.path.join(PLUGIN_DIR, "metadata.txt")):
        raise SystemExit("khong thay plugin o " + PLUGIN_DIR)
    os.makedirs(DIST, exist_ok=True)
    zip_path = os.path.join(DIST, PLUGIN_NAME + ".zip")
    if os.path.exists(zip_path):
        os.remove(zip_path)
    n = 0
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for base, dirs, files in os.walk(PLUGIN_DIR):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            for fn in sorted(files):
                if fn.endswith(SKIP_EXT):
                    continue
                full = os.path.join(base, fn)
                rel = os.path.relpath(full, os.path.dirname(PLUGIN_DIR))
                z.write(full, rel.replace(os.sep, "/"))
                n += 1
    meta = metadata()
    log("plugin %s: %d file, %.1f KB -> %s"
        % (meta.get("version"), n, os.path.getsize(zip_path) / 1024.0, zip_path))
    write_repo_xml(meta, zip_path)
    return zip_path


def _file_url(path):
    from urllib.parse import quote
    p = os.path.abspath(path).replace(os.sep, "/")
    return "file:///" + quote(p, safe="/:")


def write_repo_xml(meta, zip_path):
    """Kho plugin QGIS 1 muc (plugins.xml) tro toi file zip canh no."""
    today = datetime.date.today().isoformat()
    fields = [
        ("description", meta.get("description", "")),
        ("about", meta.get("about", "")),
        ("version", meta.get("version", "")),
        ("qgis_minimum_version", meta.get("qgisminimumversion", "3.22")),
        ("homepage", meta.get("homepage", "")),
        ("file_name", os.path.basename(zip_path)),
        ("icon", ""),
        ("author_name", meta.get("author", "")),
        ("download_url", _file_url(zip_path)),
        ("uploaded_by", meta.get("author", "")),
        ("create_date", today),
        ("update_date", today),
        ("experimental", meta.get("experimental", "False")),
        ("deprecated", meta.get("deprecated", "False")),
        ("tracker", meta.get("tracker", "")),
        ("repository", meta.get("repository", "")),
        ("tags", meta.get("tags", "")),
        ("downloads", "0"),
        ("average_vote", "0"),
        ("rating_votes", "0"),
        ("external_dependencies", ""),
        ("server", "False"),
    ]
    body = "\n".join("    <%s>%s</%s>" % (k, escape(v), k) for k, v in fields)
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<plugins>\n'
           '  <pyqgis_plugin name="%s" version="%s" plugin_id="%s">\n%s\n'
           '  </pyqgis_plugin>\n</plugins>\n'
           % (escape(meta.get("name", PLUGIN_NAME)), escape(meta.get("version", "")),
              PLUGIN_NAME, body))
    path = os.path.join(DIST, "plugins.xml")
    with io.open(path, "w", encoding="utf-8") as f:
        f.write(xml)
    log("kho plugin -> %s  (URL: %s)" % (path, _file_url(path)))
    return path


# ---------------------------------------------------------------- exe
def clean_pycache(folder):
    for base, dirs, _ in os.walk(folder):
        for d in list(dirs):
            if d in SKIP_DIRS:
                shutil.rmtree(os.path.join(base, d), ignore_errors=True)
                dirs.remove(d)


def build_exe():
    """Trinh cai mot file: giao dien tkinter + ca thu muc plugin nam ben trong."""
    entry = os.path.join(INSTALLER, "installer_app.py")
    if not os.path.isfile(entry):
        raise SystemExit("khong thay " + entry)
    clean_pycache(PLUGIN_DIR)              # dung dong goi file .pyc vao goi cai
    clean_pycache(INSTALLER)
    name = "CaiDat_CSV2SHP_VN_%s" % metadata().get("version", "0")
    ico = make_ico()
    os.makedirs(DIST, exist_ok=True)
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--onefile", "--windowed",
           "--name", name,
           "--distpath", DIST, "--workpath", WORK, "--specpath", WORK,
           "--paths", INSTALLER,                       # de PyInstaller thay qgis_install
           "--add-data", PLUGIN_DIR + os.pathsep + "plugin_payload",
           "--add-data", ico + os.pathsep + ".",
           "--icon", ico,
           entry]
    log("PyInstaller… (khoang 1 phut)")
    subprocess.check_call(cmd)
    exe = os.path.join(DIST, name + ".exe")
    log("trinh cai -> %s  (%.1f MB)" % (exe, os.path.getsize(exe) / 1048576.0))

    # To huong dan mot trang di kem file .exe. Ghi kem BOM cho Notepad khoi doan sai.
    src_txt = os.path.join(INSTALLER, "CACH_CAI.txt")
    if os.path.isfile(src_txt):
        dst_txt = os.path.join(DIST, "CACH_CAI.txt")
        with io.open(src_txt, encoding="utf-8") as f:
            text = f.read()
        with io.open(dst_txt, "w", encoding="utf-8-sig", newline="\r\n") as f:
            f.write(text)
        log("huong dan -> " + dst_txt)
    return exe


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "zip"
    if cmd in ("zip", "plugin"):
        build_zip()
    elif cmd == "exe":
        build_exe()
    elif cmd == "all":
        build_zip()
        build_exe()
    elif cmd == "icon":
        make_icon()
    else:
        raise SystemExit(__doc__)
