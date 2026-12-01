# -*- coding: utf-8 -*-
"""Cai plugin thang vao QGIS, khong qua Plugin Manager.

QGIS nap plugin Python tu:
    %APPDATA%\\QGIS\\QGIS3\\profiles\\<ho so>\\python\\plugins\\<ten plugin>\\
va chi BAT plugin khi trong file
    %APPDATA%\\QGIS\\QGIS3\\profiles\\<ho so>\\QGIS\\QGIS3.ini
co dong  <ten plugin>=true  duoi muc [PythonPlugins].

Chep thu muc thoi thi plugin hien trong Plugin Manager nhung o trang thai TAT,
nguoi dung van phai tich tay. Nen module nay lam ca hai viec.

HAI DIEU PHAI CAN THAN
  1. QGIS3.ini la file cau hinh that cua nguoi dung, thuong vai tram KB. Tuyet
     doi khong doc ra roi ghi de ca file (configparser se sap xep lai va lam
     mat dinh dang QSettings). O day sua dung dong can sua, giu nguyen phan con
     lai tung byte, va luon sao luu truoc.
  2. QGIS GHI DE QGIS3.ini KHI THOAT. Sua file luc QGIS dang chay thi thay doi
     bi xoa sach. Bat buoc phai dong QGIS truoc.

Module nay khong dung gi ngoai thu vien chuan (khong Qt, khong QGIS) de dong
goi thanh .exe cho nho.
"""
from __future__ import annotations
import io, os, re, shutil, subprocess, sys

PLUGIN_NAME = "csv2shp_vn"
QGIS_PROCESSES = ("qgis-bin.exe", "qgis.exe", "qgis-ltr-bin.exe", "qgis-bin-g7.exe")

# Dat duong dan khac de thu nghiem hoac khi QGIS de ho so o cho la.
PROFILES_ROOT_OVERRIDE = None


# ------------------------------------------------------------ tim QGIS
def profiles_root():
    """Thu muc chua cac ho so QGIS cua nguoi dung hien tai."""
    if PROFILES_ROOT_OVERRIDE:
        return PROFILES_ROOT_OVERRIDE
    if os.name == "nt":
        base = os.environ.get("APPDATA")
        return os.path.join(base, "QGIS", "QGIS3", "profiles") if base else None
    mac = os.path.expanduser("~/Library/Application Support/QGIS/QGIS3/profiles")
    if os.path.isdir(mac):
        return mac
    return os.path.expanduser("~/.local/share/QGIS/QGIS3/profiles")


class Profile(object):
    """Mot ho so (profile) QGIS."""

    def __init__(self, name, path):
        self.name, self.path = name, path

    @property
    def plugin_root(self):
        return os.path.join(self.path, "python", "plugins")

    @property
    def plugin_dir(self):
        return os.path.join(self.plugin_root, PLUGIN_NAME)

    @property
    def ini_path(self):
        return os.path.join(self.path, "QGIS", "QGIS3.ini")

    @property
    def installed(self):
        return os.path.isfile(os.path.join(self.plugin_dir, "metadata.txt"))

    @property
    def installed_version(self):
        return _version_in(self.plugin_dir)

    @property
    def enabled(self):
        return read_ini_plugin_state(self.ini_path, PLUGIN_NAME) is True

    def __repr__(self):
        return "<Profile %s%s>" % (self.name, " [da cai]" if self.installed else "")


def _version_in(folder):
    meta = os.path.join(folder, "metadata.txt")
    if not os.path.isfile(meta):
        return None
    try:
        for line in io.open(meta, encoding="utf-8", errors="replace"):
            if line.strip().lower().startswith("version="):
                return line.split("=", 1)[1].strip()
    except OSError:
        pass
    return u"?"


def find_profiles():
    """Liet ke ho so QGIS. Ho so 'default' luon dung dau neu co."""
    root = profiles_root()
    if not root or not os.path.isdir(root):
        return []
    out = []
    for name in sorted(os.listdir(root)):
        p = os.path.join(root, name)
        if os.path.isdir(p):
            out.append(Profile(name, p))
    out.sort(key=lambda pr: (pr.name != "default", pr.name.lower()))
    return out


def find_qgis_apps():
    """Cac ban QGIS da cai: [(ten, thu muc, duong dan chay)]."""
    found = []
    if os.name != "nt":
        return found
    roots = [os.environ.get("ProgramFiles", r"C:\Program Files"),
             os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
             "C:\\"]
    seen = set()
    for base in roots:
        if not base or not os.path.isdir(base):
            continue
        try:
            entries = os.listdir(base)
        except OSError:
            continue
        for name in entries:
            low = name.lower()
            if not (low.startswith("qgis") or low.startswith("osgeo4w")):
                continue
            full = os.path.join(base, name)
            if not os.path.isdir(full) or full.lower() in seen:
                continue
            for cand in ("bin\\qgis-bin.exe", "bin\\qgis-ltr-bin.exe", "bin\\qgis.bat"):
                exe = os.path.join(full, cand)
                if os.path.isfile(exe):
                    seen.add(full.lower())
                    found.append((name, full, exe))
                    break
    return found


def _process_names_winapi():
    """Liet ke ten tien trinh bang CreateToolhelp32Snapshot.

    Khong dung `tasklist` qua subprocess: ban .exe dong goi che do --windowed
    khong co console, stdin/stdout deu la None, va subprocess co the TREO vo han
    thay vi bao loi. Goi thang Win32 API thi khong vuong van de do, lai nhanh hon.
    """
    import ctypes
    from ctypes import wintypes

    TH32CS_SNAPPROCESS = 0x00000002
    INVALID = ctypes.c_void_p(-1).value

    class PROCESSENTRY32(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD),
                    ("cntUsage", wintypes.DWORD),
                    ("th32ProcessID", wintypes.DWORD),
                    ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)),
                    ("th32ModuleID", wintypes.DWORD),
                    ("cntThreads", wintypes.DWORD),
                    ("th32ParentProcessID", wintypes.DWORD),
                    ("pcPriClassBase", ctypes.c_long),
                    ("dwFlags", wintypes.DWORD),
                    ("szExeFile", ctypes.c_char * 260)]

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k32.Process32First.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32)]
    k32.Process32Next.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32)]

    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if not snap or snap == INVALID:
        return None
    names = []
    try:
        entry = PROCESSENTRY32()
        entry.dwSize = ctypes.sizeof(PROCESSENTRY32)
        ok = k32.Process32First(snap, ctypes.byref(entry))
        while ok:
            names.append(entry.szExeFile.decode("mbcs", "replace").lower())
            ok = k32.Process32Next(snap, ctypes.byref(entry))
    finally:
        k32.CloseHandle(snap)
    return names


def _process_names_tasklist():
    """Du phong khi Win32 API khong dung duoc."""
    try:
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        out = subprocess.check_output(
            ["tasklist", "/FO", "CSV", "/NH"],
            startupinfo=si,
            stdin=subprocess.DEVNULL,        # bat buoc: khong co console thi treo
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            timeout=15)
        return out.decode("utf-8", "replace").lower()
    except Exception:
        return None


def running_qgis():
    """Ten cac tien trinh QGIS dang chay. Rong = khong chay (hoac khong biet)."""
    if os.name != "nt":
        return []
    try:
        names = _process_names_winapi()
    except Exception:
        names = None
    if names is not None:
        return [p for p in QGIS_PROCESSES if p in names]
    text = _process_names_tasklist()
    if text is None:
        return []
    return [p for p in QGIS_PROCESSES if ('"%s"' % p) in text]


# --------------------------------------------------------- nguon plugin
def payload_dir():
    """Thu muc chua ma plugin de chep di.

    Da dong goi .exe -> nam trong goi tam cua PyInstaller (plugin_payload).
    Chay tu ma nguon -> <goc du an>/qgis_plugin/csv2shp_vn.
    """
    if getattr(sys, "frozen", False):
        base = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
        cand = os.path.join(base, "plugin_payload")
        return cand if os.path.isdir(cand) else None
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cand = os.path.join(root, "qgis_plugin", PLUGIN_NAME)
    return cand if os.path.isdir(cand) else None


def payload_version():
    src = payload_dir()
    return _version_in(src) if src else None


# ------------------------------------------------------------- sua ini
_SECTION = "PythonPlugins"


def _read_lines(path):
    """Doc ini, tra ve (danh sach dong, ket thuc dong, bang ma)."""
    with open(path, "rb") as f:
        raw = f.read()
    for enc in ("utf-8", "utf-16", "cp1252", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        text, enc = raw.decode("latin-1"), "latin-1"
    newline = "\r\n" if "\r\n" in text else "\n"
    return text.split(newline), newline, enc


def read_ini_plugin_state(ini_path, plugin):
    """True / False / None (chua co dong nao)."""
    if not os.path.isfile(ini_path):
        return None
    try:
        lines, _, _ = _read_lines(ini_path)
    except OSError:
        return None
    in_sec = False
    pat = re.compile(r"^\s*%s\s*=\s*(.+?)\s*$" % re.escape(plugin), re.I)
    for ln in lines:
        s = ln.strip()
        if s.startswith("[") and s.endswith("]"):
            in_sec = s[1:-1].strip().lower() == _SECTION.lower()
            continue
        if in_sec:
            m = pat.match(ln)
            if m:
                return m.group(1).strip().lower() in ("true", "1", "yes")
    return None


def set_ini_plugin_enabled(ini_path, plugin, enabled=True, backup=True):
    """Bat/tat plugin trong QGIS3.ini, chi dong toi dong can sua."""
    value = "true" if enabled else "false"
    if not os.path.isfile(ini_path):
        d = os.path.dirname(ini_path)
        if not os.path.isdir(d):
            os.makedirs(d)
        # newline="" : giu nguyen \r\n viet tay, khong de Python doi \n -> \r\r\n
        with io.open(ini_path, "w", encoding="utf-8", newline="") as f:
            f.write(u"[%s]\r\n%s=%s\r\n" % (_SECTION, plugin, value))
        return u"Đã tạo mới QGIS3.ini và bật plugin."

    lines, newline, enc = _read_lines(ini_path)
    if backup:
        try:
            shutil.copy2(ini_path, ini_path + ".csv2shp.bak")
        except OSError:
            pass

    pat = re.compile(r"^(\s*)%s(\s*)=\s*.*$" % re.escape(plugin), re.I)
    sec_start = sec_end = -1
    in_sec = False
    for i, ln in enumerate(lines):
        s = ln.strip()
        if s.startswith("[") and s.endswith("]"):
            if in_sec:                      # gap muc ke tiep -> het muc cua ta
                sec_end = i
                in_sec = False
            if s[1:-1].strip().lower() == _SECTION.lower():
                in_sec = True
                sec_start = i
            continue
        if in_sec and pat.match(ln):        # da co dong -> sua tai cho
            lines[i] = "%s=%s" % (plugin, value)
            _write_lines(ini_path, lines, newline, enc)
            return u"Đã đổi trạng thái plugin trong QGIS3.ini thành %s." % value
    if in_sec:
        sec_end = len(lines)

    if sec_start < 0:                       # chua co muc [PythonPlugins]
        while lines and not lines[-1].strip():
            lines.pop()
        lines += ["", "[%s]" % _SECTION, "%s=%s" % (plugin, value), ""]
        _write_lines(ini_path, lines, newline, enc)
        return u"Đã thêm mục [PythonPlugins] và bật plugin."

    insert = sec_end                        # chen cuoi muc, bo dong trong thua
    while insert > sec_start + 1 and not lines[insert - 1].strip():
        insert -= 1
    lines.insert(insert, "%s=%s" % (plugin, value))
    _write_lines(ini_path, lines, newline, enc)
    return u"Đã thêm dòng %s=%s vào mục [PythonPlugins]." % (plugin, value)


def _write_lines(path, lines, newline, enc):
    tmp = path + ".csv2shp.tmp"
    with io.open(tmp, "w", encoding=enc, newline="") as f:
        f.write(newline.join(lines))
    os.replace(tmp, path)


# ----------------------------------------------------------- cai / go
class InstallError(Exception):
    pass


def install(profile, enable=True, log=None):
    """Chep plugin vao ho so va bat no len."""
    say = log or (lambda m: None)
    src = payload_dir()
    if not src:
        raise InstallError(u"Không tìm thấy mã plugin đi kèm để cài.")

    running = running_qgis()
    dest = profile.plugin_dir
    if os.path.isdir(dest):
        say(u"Xoá bản cũ (%s)…" % (_version_in(dest) or u"?"))
        try:
            shutil.rmtree(dest)
        except OSError as e:
            raise InstallError(
                u"Không xoá được thư mục plugin cũ (%s).\n"
                u"Nhiều khả năng QGIS đang mở — hãy đóng QGIS rồi thử lại." % e)

    if not os.path.isdir(profile.plugin_root):
        os.makedirs(profile.plugin_root)
    try:
        shutil.copytree(src, dest,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"))
    except OSError as e:
        raise InstallError(u"Chép file thất bại: %s" % e)
    n = sum(len(fs) for _, _, fs in os.walk(dest))
    say(u"Đã chép %d file vào hồ sơ “%s”." % (n, profile.name))

    if enable:
        say(set_ini_plugin_enabled(profile.ini_path, PLUGIN_NAME, True))
        if running:
            say(u"CẢNH BÁO: QGIS đang chạy (%s). QGIS ghi đè QGIS3.ini khi thoát "
                u"nên dòng vừa thêm sẽ mất. Hãy đóng QGIS rồi cài lại."
                % ", ".join(running))
    return dest


def uninstall(profile, log=None):
    say = log or (lambda m: None)
    if os.path.isdir(profile.plugin_dir):
        try:
            shutil.rmtree(profile.plugin_dir)
            say(u"Đã xoá plugin khỏi hồ sơ “%s”." % profile.name)
        except OSError as e:
            raise InstallError(u"Không xoá được (%s). Hãy đóng QGIS rồi thử lại." % e)
    else:
        say(u"Hồ sơ “%s”: không có gì để xoá." % profile.name)
    say(set_ini_plugin_enabled(profile.ini_path, PLUGIN_NAME, False))
