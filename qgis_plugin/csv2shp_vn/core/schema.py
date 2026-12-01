# -*- coding: utf-8 -*-
"""Quy tac ten va kieu truong cho dau ra.

Shapefile dung DBF nen co 3 gioi han chet nguoi ma trinh ghi chi bao SAU khi da
ghi:
  1. Ten truong toi da 10 ky tu -> bi cat, de trung ten nhau.
  2. Ten truong nen la ASCII -> "Ghi_chu" an toan, "Ghi chú" thi nhieu phan mem hong.
  3. Chuoi toi da 254 ky tu.
Module nay xu ly ca ba TRUOC khi ghi va bao lai cai gi bi doi. Voi GeoPackage/
PostGIS thi giu nguyen ten goc.
"""
from __future__ import annotations
import re, unicodedata

from .sniff import T_INT, T_FLOAT, T_DATE

DBF_NAME_LEN = 10
DBF_STR_MAX = 254
DBF_NUM_WIDTH_MAX = 18      # gioi han an toan cho truong so DBF
DBF_NUM_DEC_MAX = 10        # ~0,01 mm o kinh/vi do

# Kieu truong dung trong plugin (doc lap voi QVariant)
K_INT, K_INT64, K_DOUBLE, K_STRING, K_DATE, K_BOOL = (
    "int", "int64", "double", "string", "date", "bool")

_VN_MAP = {u"đ": u"d", u"Đ": u"D"}


def ascii_fold(text):
    """Bỏ dấu tiếng Việt: 'Ghi chú' -> 'Ghi chu'. Giu nguyen chu cai ASCII."""
    if not text:
        return text
    out = []
    for ch in text:
        if ch in _VN_MAP:
            out.append(_VN_MAP[ch])
            continue
        d = unicodedata.normalize("NFD", ch)
        out.append(u"".join(c for c in d if unicodedata.category(c) != "Mn"))
    return unicodedata.normalize("NFC", u"".join(out))


def sanitize_name(name, fold=True, max_len=DBF_NAME_LEN):
    """Ep ve ten truong DBF hop le (chua xu ly trung ten)."""
    n = ascii_fold(name) if fold else (name or u"")
    n = re.sub(r"\s+", u"_", n.strip())
    n = re.sub(r"[^0-9A-Za-z_]", u"_", n)
    n = re.sub(r"_+", u"_", n).strip(u"_")
    if not n:
        n = u"field"
    if n[0].isdigit():
        n = u"f_" + n
    return n if max_len is None else n[:max_len]


def keep_name(name):
    """Giu nguyen ten goc, chi bo ky tu pha vo file (xuong dong, nhay, tab)."""
    n = re.sub(r"[\r\n\t\"']+", u" ", u"" if name is None else u"%s" % name).strip()
    n = re.sub(r"\s+", u" ", n)
    return n or u"field"


def dedupe(names, max_len=DBF_NAME_LEN):
    """Giai quyet trung ten (khong phan biet hoa thuong): ten, ten_1, ten_2..."""
    seen, out = set(), []
    for n in names:
        if n.lower() not in seen:
            seen.add(n.lower())
            out.append(n)
            continue
        i = 1
        while True:
            suffix = u"_%d" % i
            base = n if max_len is None else n[:max_len - len(suffix)]
            cand = base + suffix
            if cand.lower() not in seen:
                break
            i += 1
        seen.add(cand.lower())
        out.append(cand)
    return out


def normalize_names(names, dbf):
    """Ten dau ra theo dinh dang: DBF -> ASCII <= 10 ky tu; con lai giu goc."""
    if dbf:
        return dedupe([sanitize_name(n) for n in names])
    return dedupe([keep_name(n) for n in names], max_len=None)


def infer(profile, dbf, truncated=False):
    """(kieu, do rong, so thap phan) mac dinh cho mot cot da lap ho so.

    Do rong 0 = de trinh ghi tu chon. Voi DBF phai dat do rong that, va neu chi
    quet mot phan file thi noi chuoi len 254 de khong cat am tham cac dong sau.
    """
    t = profile.dtype
    if t == T_INT:
        digits = profile.max_int_digits or profile.max_len or 1
        if digits > 9:
            return K_INT64, (min(DBF_NUM_WIDTH_MAX, digits + 1) if dbf else 0), 0
        return K_INT, (max(2, digits + 1) if dbf else 0), 0
    if t == T_FLOAT:
        # Toi da 10 chu so thap phan: voi kinh/vi do la ~0,01 mm, thua cho moi
        # phep do dia chinh. Giu 15-17 chu so nhu Python in ra chi la nhieu cua
        # so thuc, lai de tran gioi han truong N cua DBF.
        dec = min(DBF_NUM_DEC_MAX, max(profile.max_decimals, 1))
        if not dbf:
            return K_DOUBLE, 0, dec
        width = profile.max_int_digits + dec + 2          # dau + dau cham
        return K_DOUBLE, max(dec + 3, min(DBF_NUM_WIDTH_MAX + 1, width)), dec
    if t == T_DATE:
        return K_DATE, (8 if dbf else 0), 0
    if not dbf:
        return K_STRING, 0, 0
    if truncated:
        return K_STRING, DBF_STR_MAX, 0
    return K_STRING, max(1, min(DBF_STR_MAX, profile.max_len or 1)), 0


def validate_width(kind, width, precision, dbf):
    """Loi chan viec ghi (chuoi rong = hop le)."""
    if not dbf:
        return u""
    if kind == K_STRING and not (0 <= width <= DBF_STR_MAX):
        return u"độ rộng chuỗi phải 1–%d" % DBF_STR_MAX
    if kind in (K_INT, K_INT64, K_DOUBLE):
        if width > 20:
            return u"độ rộng số tối đa 20"
        if width and not (0 <= precision < width):
            return u"số chữ số thập phân phải nhỏ hơn độ rộng"
    return u""
