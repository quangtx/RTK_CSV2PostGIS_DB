# -*- coding: utf-8 -*-
"""Trinh cai dat "CSV toa do Viet Nam" vao QGIS - mot cua so, mot nut bam.

Nguoi dung chi can: bam dup file .exe  ->  bam CAI DAT  ->  mo QGIS.
Khong can biet Plugin Manager, khong can giai nen, khong can quyen admin
(plugin nam trong ho so nguoi dung, khong dung toi Program Files).

Chay tu dong (khong hien cua so):
    CaiDat_CSV2SHP_VN.exe --silent            cai vao moi ho so QGIS
    CaiDat_CSV2SHP_VN.exe --silent --uninstall
    ... --profiles-root <thu muc>             chi dinh cho khac (de kiem thu)
Nhat ky cua che do nay ghi o %TEMP%\\csv2shp_vn_install.log (ban .exe khong co
console nen khong in ra man hinh duoc).

Chi dung thu vien chuan (tkinter) -> goi .exe khoang 10 MB.
"""
from __future__ import annotations
import io, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import qgis_install as qi                                          # noqa: E402

APP_TITLE = u"CSV toạ độ Việt Nam"
SUBTITLE = u"Cài plugin vào QGIS"
BLUE, DARK, GREEN, RED, GREY = "#1b6ca8", "#0f3f63", "#1e7d32", "#b3261e", "#5f6368"
OK, WARN, BAD = u"✔", u"⚠", u"✖"


# ------------------------------------------------------------------ chung
def profile_list():
    """Ho so QGIS. Chua co cai nao (QGIS chua mo lan nao) -> de nghi tao 'default'."""
    found = qi.find_profiles()
    if found:
        return found, False
    root = qi.profiles_root()
    if not root:
        return [], False
    return [qi.Profile("default", os.path.join(root, "default"))], True


def qgis_exe():
    apps = qi.find_qgis_apps()
    return apps[0][2] if apps else None


# --------------------------------------------------------------- giao dien
def run_gui():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    try:                                   # chu net tren man hinh do phan giai cao
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

    root = tk.Tk()
    root.title(u"%s %s – cài đặt" % (APP_TITLE, qi.payload_version() or ""))
    root.minsize(640, 560)
    try:
        root.iconbitmap(os.path.join(getattr(sys, "_MEIPASS", HERE), "icon.ico"))
    except Exception:
        pass
    style = ttk.Style()
    if "vista" in style.theme_names():
        style.theme_use("vista")
    style.configure("Big.TButton", font=("Segoe UI", 13, "bold"), padding=(10, 12))
    style.configure("TCheckbutton", font=("Segoe UI", 10))

    state = {"profiles": [], "new": False, "running": [], "apps": [], "busy": False}

    # ---- dau trang
    head = tk.Frame(root, bg=BLUE)
    head.pack(fill="x")
    tk.Label(head, text=APP_TITLE, bg=BLUE, fg="white",
             font=("Segoe UI", 18, "bold")).pack(anchor="w", padx=18, pady=(14, 0))
    tk.Label(head, text=u"%s · bản %s" % (SUBTITLE, qi.payload_version() or u"?"),
             bg=BLUE, fg="#cfe4f5", font=("Segoe UI", 10)).pack(anchor="w", padx=18,
                                                                pady=(2, 14))

    body = tk.Frame(root, bg="white")
    body.pack(fill="both", expand=True)

    # ---- tinh trang
    tk.Label(body, text=u"Tình trạng máy này", bg="white", fg=DARK,
             font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=18, pady=(16, 6))
    status = tk.Frame(body, bg="white")
    status.pack(fill="x", padx=18)
    lines = []
    for _ in range(3):
        lb = tk.Label(status, text="", bg="white", font=("Segoe UI", 10),
                      justify="left", anchor="w", wraplength=580)
        lb.pack(fill="x", pady=1)
        lines.append(lb)

    # ---- ho so
    prof_box = tk.Frame(body, bg="white")
    prof_box.pack(fill="x", padx=18, pady=(10, 0))
    sel = {}

    # ---- nut
    btns = tk.Frame(body, bg="white")
    btns.pack(fill="x", padx=18, pady=(16, 6))
    b_install = ttk.Button(btns, text=u"CÀI ĐẶT VÀO QGIS", style="Big.TButton")
    b_install.pack(side="left", fill="x", expand=True)
    b_recheck = ttk.Button(btns, text=u"Kiểm tra lại")
    b_recheck.pack(side="left", padx=(10, 0))

    # ---- nhat ky
    tk.Label(body, text=u"Diễn biến", bg="white", fg=GREY,
             font=("Segoe UI", 9)).pack(anchor="w", padx=18, pady=(10, 2))
    logf = tk.Frame(body, bg="white")
    logf.pack(fill="both", expand=True, padx=18)
    text = tk.Text(logf, height=8, wrap="word", font=("Segoe UI", 9),
                   bg="#f6f8fa", relief="flat", padx=8, pady=6)
    bar = ttk.Scrollbar(logf, command=text.yview)
    text.configure(yscrollcommand=bar.set, state="disabled")
    text.pack(side="left", fill="both", expand=True)
    bar.pack(side="right", fill="y")

    # ---- chan trang
    foot = tk.Frame(root, bg="#eef2f5")
    foot.pack(fill="x")
    ttk.Button(foot, text=u"Đóng", command=root.destroy).pack(side="right", padx=12, pady=10)
    b_uninstall = ttk.Button(foot, text=u"Gỡ cài đặt")
    b_uninstall.pack(side="right", pady=10)
    b_folder = ttk.Button(foot, text=u"Chọn thư mục hồ sơ QGIS…")
    b_folder.pack(side="left", padx=12, pady=10)

    def log(msg, color=None):
        text.configure(state="normal")
        text.insert("end", msg + "\n")
        if color:
            text.tag_add(color, "end-2l", "end-1c")
            text.tag_config(color, foreground=color)
        text.see("end")
        text.configure(state="disabled")
        root.update_idletasks()

    def set_line(i, mark, msg, color=DARK):
        lines[i].configure(text=u"  %s   %s" % (mark, msg), fg=color)

    def refresh(auto=True):
        if state["busy"]:
            root.after(2500, refresh)
            return
        state["apps"] = qi.find_qgis_apps()
        state["profiles"], state["new"] = profile_list()
        state["running"] = qi.running_qgis()

        if state["apps"]:
            names = ", ".join(a[0] for a in state["apps"][:2])
            set_line(0, OK, u"Đã tìm thấy QGIS trên máy: %s" % names, GREEN)
        else:
            set_line(0, BAD, u"Không tìm thấy QGIS. Hãy cài QGIS trước (qgis.org), "
                             u"rồi mở file này lại.", RED)

        if not state["profiles"]:
            set_line(1, BAD, u"Không tìm thấy thư mục hồ sơ của QGIS.", RED)
        elif state["new"]:
            set_line(1, WARN, u"QGIS chưa từng mở lần nào — sẽ tạo hồ sơ “default” "
                              u"để cài vào.", "#8a6d00")
        else:
            done = [p for p in state["profiles"] if p.installed]
            if done:
                set_line(1, OK, u"Đã cài sẵn bản %s ở hồ sơ: %s (cài đè sẽ cập nhật)"
                         % (done[0].installed_version or u"?",
                            ", ".join(p.name for p in done)), GREEN)
            else:
                set_line(1, OK, u"Hồ sơ QGIS: %s — chưa cài plugin"
                         % ", ".join(p.name for p in state["profiles"]), DARK)

        if state["running"]:
            set_line(2, WARN, u"QGIS ĐANG MỞ. Hãy đóng QGIS lại rồi cài "
                              u"(cửa sổ này tự nhận ra).", RED)
        else:
            set_line(2, OK, u"QGIS đang đóng — cài được ngay.", GREEN)

        for w in prof_box.winfo_children():
            w.destroy()
        sel.clear()
        if len(state["profiles"]) > 1:
            tk.Label(prof_box, text=u"Cài vào hồ sơ:", bg="white", fg=DARK,
                     font=("Segoe UI", 10, "bold")).pack(anchor="w")
            for p in state["profiles"]:
                v = tk.BooleanVar(value=True)
                sel[p.name] = v
                tk.Checkbutton(prof_box, text=u"%s%s" % (
                    p.name, u"  (đang có bản %s)" % p.installed_version
                    if p.installed else u""), variable=v, bg="white",
                    font=("Segoe UI", 10), anchor="w").pack(fill="x")
        else:
            for p in state["profiles"]:
                sel[p.name] = tk.BooleanVar(value=True)

        can = bool(state["profiles"]) and not state["running"] and qi.payload_dir()
        b_install.configure(state="normal" if can else "disabled")
        b_uninstall.configure(state="normal" if (
            not state["running"] and any(p.installed for p in state["profiles"])) else "disabled")
        if auto:
            root.after(2500, refresh)

    def targets():
        return [p for p in state["profiles"] if sel.get(p.name) and sel[p.name].get()]

    def do_install():
        picked = targets()
        if not picked:
            messagebox.showwarning(APP_TITLE, u"Hãy chọn ít nhất một hồ sơ để cài.")
            return
        if qi.running_qgis():
            messagebox.showwarning(APP_TITLE, u"QGIS đang mở. Hãy đóng QGIS rồi cài.")
            refresh(auto=False)
            return
        state["busy"] = True
        try:
            for p in picked:
                log(u"— Hồ sơ “%s”" % p.name, BLUE)
                qi.install(p, log=log)
        except qi.InstallError as e:
            log(u"LỖI: %s" % e, RED)
            messagebox.showerror(APP_TITLE, u"%s" % e)
            return
        finally:
            state["busy"] = False
            refresh(auto=False)
        log(u"XONG. Mở QGIS, vào menu Vector → “%s”." % APP_TITLE, GREEN)
        done_window()

    def do_uninstall():
        picked = [p for p in targets() if p.installed]
        if not picked:
            messagebox.showinfo(APP_TITLE, u"Chưa có bản nào được cài.")
            return
        if not messagebox.askyesno(APP_TITLE, u"Gỡ plugin khỏi %d hồ sơ QGIS?\n"
                                              u"(dữ liệu và bản đồ của bạn không bị ảnh hưởng)"
                                   % len(picked)):
            return
        state["busy"] = True
        try:
            for p in picked:
                qi.uninstall(p, log=log)
        except qi.InstallError as e:
            log(u"LỖI: %s" % e, RED)
            messagebox.showerror(APP_TITLE, u"%s" % e)
        finally:
            state["busy"] = False
            refresh(auto=False)

    def pick_folder():
        d = filedialog.askdirectory(title=u"Chọn thư mục 'profiles' của QGIS")
        if d:
            qi.PROFILES_ROOT_OVERRIDE = d
            log(u"Dùng thư mục hồ sơ: %s" % d)
            refresh(auto=False)

    def done_window():
        win = tk.Toplevel(root)
        win.title(u"Cài đặt xong")
        win.configure(bg="white")
        win.transient(root)
        win.grab_set()
        tk.Label(win, text=u"✔  Đã cài xong!", bg="white", fg=GREEN,
                 font=("Segoe UI", 16, "bold")).pack(padx=30, pady=(24, 8))
        tk.Label(win, text=u"Mở QGIS, rồi vào thanh menu:\n\n"
                           u"Vector  →  %s  →  Bảng điều khiển\n\n"
                           u"Lần đầu chạy, plugin tự thêm các hệ toạ độ\nVN-2000 "
                           u"và WGS 84 TM vào QGIS (khoảng 7 giây)." % APP_TITLE,
                 bg="white", fg=DARK, font=("Segoe UI", 10), justify="center").pack(padx=30)
        row = tk.Frame(win, bg="white")
        row.pack(pady=20)
        exe = qgis_exe()
        if exe:
            def open_qgis():
                try:
                    subprocess.Popen([exe], cwd=os.path.dirname(exe))
                except OSError as e:
                    messagebox.showerror(APP_TITLE, u"Không mở được QGIS: %s" % e)
                win.destroy()
                root.destroy()
            ttk.Button(row, text=u"Mở QGIS ngay", command=open_qgis).pack(side="left", padx=6)
        ttk.Button(row, text=u"Đóng", command=lambda: (win.destroy(), root.destroy())
                   ).pack(side="left", padx=6)
        win.update_idletasks()
        win.geometry("+%d+%d" % (root.winfo_rootx() + 60, root.winfo_rooty() + 90))

    b_install.configure(command=do_install)
    b_uninstall.configure(command=do_uninstall)
    b_recheck.configure(command=lambda: refresh(auto=False))
    b_folder.configure(command=pick_folder)

    if not qi.payload_dir():
        log(u"LỖI: gói cài thiếu mã plugin.", RED)
    else:
        log(u"Sẵn sàng cài bản %s. Bấm “CÀI ĐẶT VÀO QGIS”." % qi.payload_version())
    refresh()

    root.update_idletasks()
    w, h = root.winfo_width(), root.winfo_height()
    root.geometry("+%d+%d" % ((root.winfo_screenwidth() - w) // 2,
                              max(0, (root.winfo_screenheight() - h) // 2 - 40)))
    root.mainloop()


# ------------------------------------------------------- chay khong giao dien
def run_cli(uninstall=False):
    log_path = os.path.join(tempfile.gettempdir(), "csv2shp_vn_install.log")
    out = io.open(log_path, "w", encoding="utf-8")

    def say(msg):
        print(msg)
        out.write(msg + u"\n")
        out.flush()

    profiles, new = profile_list()
    say(u"Hồ sơ QGIS: %s" % (", ".join(p.name for p in profiles) or u"(không có)"))
    if not profiles:
        say(u"LỖI: không tìm thấy thư mục hồ sơ QGIS.")
        return 2
    running = qi.running_qgis()
    if running:
        say(u"CẢNH BÁO: QGIS đang chạy (%s) — QGIS3.ini có thể bị ghi đè khi thoát."
            % ", ".join(running))
    rc = 0
    for p in profiles:
        try:
            qi.uninstall(p, log=say) if uninstall else qi.install(p, log=say)
        except qi.InstallError as e:
            say(u"LỖI: %s" % e)
            rc = 1
    say(u"Xong." if rc == 0 else u"Có lỗi, xem ở trên.")
    out.close()
    return rc


def main():
    args = [a.lower() for a in sys.argv[1:]]
    if "--profiles-root" in args:
        qi.PROFILES_ROOT_OVERRIDE = sys.argv[1:][args.index("--profiles-root") + 1]
    if "--help" in args or "/?" in args:
        print(__doc__)
        return 0
    if "--silent" in args or "/s" in args:
        return run_cli(uninstall="--uninstall" in args)
    run_gui()
    return 0


if __name__ == "__main__":
    sys.exit(main())
