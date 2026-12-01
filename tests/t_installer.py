# -*- coding: utf-8 -*-
"""Kiem thu trinh cai .exe - khong can QGIS, khong dung toi ho so that.

    python tests\\t_installer.py

Diem quan trong nhat: QGIS3.ini la file cau hinh that cua nguoi dung. Bai test
so sanh TUNG BYTE phan khong lien quan truoc va sau khi cai.
"""
from __future__ import annotations
import io
import os
import shutil
import sys
import tempfile
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "installer"))
import qgis_install as qi                                          # noqa: E402

FAIL = []

INI_MAU = (u"[General]\r\n"
           u"showTips=false\r\n"
           u"locale\\userLocale=vi\r\n"
           u"\r\n"
           u"[PythonPlugins]\r\n"
           u"processing=true\r\n"
           u"db_manager=true\r\n"
           u"\r\n"
           u"[Map]\r\n"
           u"highlight\\color=#ff0000\r\n")


def check(ok, text):
    print(("[OK]  " if ok else "[LOI] ") + text)
    sys.stdout.flush()
    if not ok:
        FAIL.append(text)
    return ok


def read(path, enc="utf-8"):
    with io.open(path, encoding=enc, newline="") as f:      # giu nguyen \r\n de so byte
        return f.read()


def write(path, text, enc="utf-8"):
    d = os.path.dirname(path)
    if not os.path.isdir(d):
        os.makedirs(d)
    with io.open(path, "w", encoding=enc, newline="") as f:
        f.write(text)


def count_files(folder):
    """Dem nhu trinh cai chep: bo qua __pycache__ va file .pyc."""
    n = 0
    for base, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        n += sum(1 for f in files if not f.endswith((".pyc", ".pyo")))
    return n


def profile_in(root, name="default"):
    return qi.Profile(name, os.path.join(root, name))


def main():
    src = qi.payload_dir()
    check(bool(src) and os.path.isfile(os.path.join(src, "metadata.txt")),
          "tim thay ma plugin di kem: %s" % src)
    check(bool(qi.payload_version()), "ban plugin trong goi cai: %s" % qi.payload_version())
    n_src = count_files(src)

    tmp = tempfile.mkdtemp(prefix="csv2shp_inst_")
    try:
        # ------------------------------------------------ 1. may chua co gi
        root = os.path.join(tmp, "moi")
        qi.PROFILES_ROOT_OVERRIDE = root
        p = profile_in(root)
        qi.install(p)
        check(p.installed and p.installed_version == qi.payload_version(),
              "cai vao ho so chua ton tai: co metadata.txt, ban %s" % p.installed_version)
        check(count_files(p.plugin_dir) == n_src,
              "chep du %d file" % count_files(p.plugin_dir))
        check(p.enabled, "QGIS3.ini moi: plugin duoc BAT")
        check("\r\r" not in read(p.ini_path), "QGIS3.ini moi: khong co dong trong thua")

        # ------------------------------------------------ 2. giu nguyen ini cu
        root = os.path.join(tmp, "cu")
        p = profile_in(root)
        write(p.ini_path, INI_MAU)
        qi.install(p)
        after = read(p.ini_path)
        check(qi.read_ini_plugin_state(p.ini_path, "csv2shp_vn") is True,
              "ini co san: da them dong csv2shp_vn=true")
        check(after.count("csv2shp_vn=") == 1, "chi them dung MOT dong")
        giu = [ln for ln in INI_MAU.split("\r\n") if ln and "csv2shp_vn" not in ln]
        con = [ln for ln in after.split("\r\n") if ln and "csv2shp_vn" not in ln]
        check(giu == con, "moi dong khac giu nguyen tung byte (%d dong)" % len(giu))
        check(after.index("csv2shp_vn=true") > after.index("[PythonPlugins]")
              and after.index("csv2shp_vn=true") < after.index("[Map]"),
              "dong moi nam trong muc [PythonPlugins]")
        check(os.path.isfile(p.ini_path + ".csv2shp.bak"), "co sao luu ini truoc khi sua")

        # ------------------------------------------------ 3. cai de len ban cu
        rac = os.path.join(p.plugin_dir, "file_thua_cua_ban_cu.py")
        write(rac, u"# ban cu\n")
        qi.install(p)
        check(not os.path.exists(rac) and count_files(p.plugin_dir) == n_src,
              "cai de: xoa sach ban cu roi chep lai (%d file)" % count_files(p.plugin_dir))
        check(read(p.ini_path).count("csv2shp_vn=") == 1, "cai de: khong nhan doi dong ini")

        # ------------------------------------------------ 4. dang bi TAT
        write(p.ini_path, INI_MAU.replace("[PythonPlugins]\r\n",
                                          "[PythonPlugins]\r\ncsv2shp_vn=false\r\n"))
        check(qi.read_ini_plugin_state(p.ini_path, "csv2shp_vn") is False, "doc duoc trang thai TAT")
        qi.install(p)
        check(qi.read_ini_plugin_state(p.ini_path, "csv2shp_vn") is True
              and read(p.ini_path).count("csv2shp_vn=") == 1, "cai lai: bat len tai cho")

        # ------------------------------------------------ 5. ini bang ma UTF-16
        root = os.path.join(tmp, "utf16")
        p16 = profile_in(root)
        write(p16.ini_path, INI_MAU, enc="utf-16")
        qi.install(p16)
        raw = open(p16.ini_path, "rb").read()
        check(raw[:2] in (b"\xff\xfe", b"\xfe\xff"), "ini UTF-16 van la UTF-16 sau khi sua")
        check(qi.read_ini_plugin_state(p16.ini_path, "csv2shp_vn") is True,
              "ini UTF-16: doc lai thay plugin duoc bat")

        # ------------------------------------------------ 6. go cai dat
        qi.uninstall(p)
        check(not os.path.isdir(p.plugin_dir), "go: da xoa thu muc plugin")
        check(qi.read_ini_plugin_state(p.ini_path, "csv2shp_vn") is False, "go: ini ghi false")
        con = [ln for ln in read(p.ini_path).split("\r\n") if ln and "csv2shp_vn" not in ln]
        check(giu == con, "go: cac dong khac van nguyen")
        qi.uninstall(p)
        check(True, "go lan hai: khong loi")

        # ------------------------------------------------ 7. nhieu ho so
        root = os.path.join(tmp, "nhieu")
        qi.PROFILES_ROOT_OVERRIDE = root
        for name in ("default", "do_dac", "Z_cuoi"):
            os.makedirs(os.path.join(root, name))
        names = [pr.name for pr in qi.find_profiles()]
        check(names[0] == "default" and len(names) == 3, "liet ke ho so: %s" % names)
    finally:
        qi.PROFILES_ROOT_OVERRIDE = None
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        FAIL.append("ngoai le")
    print("\n" + ("[OK]  TAT CA DAT" if not FAIL else "[LOI] %d muc sai:\n  - %s"
                  % (len(FAIL), "\n  - ".join(FAIL))))
    sys.exit(1 if FAIL else 0)
