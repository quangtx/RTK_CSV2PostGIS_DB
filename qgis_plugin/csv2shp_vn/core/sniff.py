# -*- coding: utf-8 -*-
"""Do bang ma / dau phan cach cua file CSV va lap ho so tung cot.

Viec DOC du lieu trong plugin do trinh doc "delimitedtext" cua QGIS dam nhiem
(qgisutil/source.py). Module nay chi:
  * doan bang ma va dau phan cach tu vai tram KB dau file, de truyen cho QGIS;
  * lap ho so cot (kieu, mien gia tri, so chu so thap phan...) tu cac gia tri
    da chuyen thanh chuoi - dung chung cho CSV lan moi lop QGIS khac.
Khong import qgis.*, nen kiem thu duoc bang Python thuong.
"""
from __future__ import annotations
import csv, io, re, unicodedata

# Thu tu thu bang ma. cp1258 la bang ma Windows tieng Viet, van gap o file cu.
ENCODINGS = ["utf-8-sig", "utf-8", "cp1258", "cp1252", "latin-1"]
DELIMS = [",", ";", "\t", "|"]

# Ten bang ma Python -> ten Qt ma trinh doc cua QGIS hieu
QT_ENCODING = {
    "utf-8-sig": "UTF-8", "utf-8": "UTF-8", "cp1258": "windows-1258",
    "cp1252": "windows-1252", "latin-1": "ISO-8859-1",
}

_INT_RE = re.compile(r"^[+-]?\d+$")
_FLOAT_RE = re.compile(r"^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$")
_DATE_ISO_RE = re.compile(r"^\d{4}[-/.]\d{1,2}[-/.]\d{1,2}$")
_DATE_VN_RE = re.compile(r"^\d{1,2}[-/.]\d{1,2}[-/.]\d{4}$")

T_INT, T_FLOAT, T_STR, T_DATE = "int", "float", "str", "date"
TYPE_LABELS = {T_INT: u"số nguyên", T_FLOAT: u"số thực", T_STR: u"chuỗi",
               T_DATE: u"ngày"}

MAX_DISTINCT = 12


def detect_encoding(path):
    with open(path, "rb") as f:
        raw = f.read(262144)
    if raw.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    for enc in ENCODINGS:
        try:
            raw.decode(enc)
        except UnicodeDecodeError as e:
            # Doan cat giua mot ky tu nhieu byte o cuoi mau van la UTF-8 hop le
            if enc == "utf-8" and e.start >= len(raw) - 4:
                return enc
            continue
        return enc
    return "latin-1"          # khong bao gio that bai


def detect_delimiter(sample_text):
    try:
        d = csv.Sniffer().sniff(sample_text, delimiters="".join(DELIMS)).delimiter
        if d in DELIMS:
            return d
    except csv.Error:
        pass
    # Du phong: dau nao xuat hien deu nhat qua cac dong thi chon
    lines = [l for l in sample_text.splitlines() if l.strip()][:20]
    best, best_score = ",", -1.0
    for d in DELIMS:
        counts = [l.count(d) for l in lines]
        if not counts or max(counts) == 0:
            continue
        avg = sum(counts) / float(len(counts))
        var = sum((c - avg) ** 2 for c in counts) / float(len(counts))
        score = avg - var          # nhieu va on dinh thi diem cao
        if score > best_score:
            best, best_score = d, score
    return best


def sniff_file(path, encoding=None, delimiter=None):
    """(bang ma Python, dau phan cach) cua mot file CSV."""
    encoding = encoding or detect_encoding(path)
    if not delimiter:
        with io.open(path, "r", encoding=encoding, errors="replace", newline="") as f:
            delimiter = detect_delimiter(f.read(65536))
    return encoding, delimiter


def classify(tok):
    if tok is None:
        return None
    t = tok.strip()
    if not t:
        return None
    if _INT_RE.match(t):
        return T_INT
    if _FLOAT_RE.match(t):
        return T_FLOAT
    if _DATE_ISO_RE.match(t) or _DATE_VN_RE.match(t):
        return T_DATE
    return T_STR


def to_float(tok, decimal_comma=False):
    """Chuoi -> so thuc.

    decimal_comma: file dung dau phay thap phan ('21,1047'). Chi bat khi biet
    chac - neu khong, '472,702' (phay ngan cach hang nghin) se thanh 472.702.
    """
    if tok is None:
        return None
    if isinstance(tok, (int, float)) and not isinstance(tok, bool):
        v = float(tok)
        return v if v == v and abs(v) != float("inf") else None
    t = (u"%s" % tok).strip().replace(u" ", u"")
    if not t:
        return None
    if decimal_comma and _COMMA_NUM_RE.match(t):
        t = t.replace(u",", u".")
    try:
        v = float(t)
    except ValueError:
        return None
    return v if v == v and abs(v) != float("inf") else None


_COMMA_NUM_RE = re.compile(r"^[+-]?\d+,\d+$")


class ColumnProfile(object):
    """Thong ke mot cot: kieu suy ra, mien gia tri, mau, do dai chuoi."""

    def __init__(self, index, name, decimal_comma=False):
        self.index, self.name = index, name
        self.decimal_comma = decimal_comma
        self.n_total = self.n_empty = 0
        self.counts = {T_INT: 0, T_FLOAT: 0, T_STR: 0, T_DATE: 0}
        self.vmin = self.vmax = None
        self.max_len = 0
        self.max_decimals = 0
        self.max_int_digits = 0
        self.n_leading_zero = 0     # "0123": ma so, khong phai so
        self.samples = []
        self.distinct = {}          # toi da MAX_DISTINCT gia tri chuoi + so lan
        self.n_replacement = 0      # ky tu U+FFFD: dau hieu sai bang ma

    def add(self, tok):
        self.n_total += 1
        if (self.decimal_comma and tok is not None
                and _COMMA_NUM_RE.match(tok.strip())):
            tok = tok.strip().replace(u",", u".")
        k = classify(tok)
        if k is None:
            self.n_empty += 1
            return
        t = tok.strip()
        self.counts[k] += 1
        if k == T_INT and len(t.lstrip(u"+-")) > 1 and t.lstrip(u"+-")[0] == u"0":
            self.n_leading_zero += 1
        self.max_len = max(self.max_len, len(t))
        if len(self.samples) < 5:
            self.samples.append(t)
        if u"�" in t:
            self.n_replacement += 1
        if k in (T_INT, T_FLOAT):
            v = float(t)
            self.vmin = v if self.vmin is None else min(self.vmin, v)
            self.vmax = v if self.vmax is None else max(self.vmax, v)
            mant = t.lstrip(u"+-").split(u"e")[0].split(u"E")[0]
            ip, _, fp = mant.partition(u".")
            self.max_int_digits = max(self.max_int_digits, len(ip.lstrip(u"0")) or 1)
            if fp:
                self.max_decimals = max(self.max_decimals, len(fp))
        elif k == T_STR:
            if t in self.distinct:
                self.distinct[t] += 1
            elif len(self.distinct) < MAX_DISTINCT:
                self.distinct[t] = 1

    @property
    def n_valid(self):
        return self.n_total - self.n_empty

    @property
    def dtype(self):
        """Kieu tong hop. Chi can 1 gia tri chuoi la ca cot thanh chuoi.

        Cot so nguyen co so 0 dung dau ("0123") la ma so -> giu chuoi, khong
        thi ghi ra thanh 123 va mat so 0.
        """
        if self.counts[T_STR] or self.n_leading_zero:
            return T_STR
        if self.counts[T_DATE]:
            return T_STR if (self.counts[T_INT] or self.counts[T_FLOAT]) else T_DATE
        if self.counts[T_FLOAT]:
            return T_FLOAT
        if self.counts[T_INT]:
            return T_INT
        return T_STR

    @property
    def is_numeric(self):
        return self.dtype in (T_INT, T_FLOAT)

    @property
    def type_label(self):
        return TYPE_LABELS.get(self.dtype, self.dtype)

    def dominant_value(self, share=0.9):
        """Gia tri chuoi chiem >= share so o co du lieu (hoac None)."""
        if not self.distinct or not self.n_valid:
            return None
        value, count = max(self.distinct.items(), key=lambda kv: kv[1])
        return value if count >= share * self.n_valid else None

    def __repr__(self):
        return "<Col %d %r %s>" % (self.index, self.name, self.dtype)


class TableInfo(object):
    """Ho so mot bang: CSV tren dia hoac mot lop QGIS bat ky."""

    def __init__(self, source, header, profiles, n_rows, truncated,
                 encoding=None, delimiter=None, decimal_comma=False):
        self.source = source
        self.header, self.profiles = header, profiles
        self.n_rows, self.truncated = n_rows, truncated
        self.encoding, self.delimiter = encoding, delimiter
        self.decimal_comma = decimal_comma
        self.total_rows = n_rows

    # ten cu, de ma cu doc duoc
    @property
    def path(self):
        return self.source

    def column(self, name):
        for p in self.profiles:
            if p.name == name:
                return p
        return None

    def find(self, text):
        """Tim cot theo ten (khong phan biet hoa thuong) hoac so thu tu 0-based."""
        text = (u"%s" % (text or u"")).strip()
        if not text:
            return None
        for p in self.profiles:
            if p.name.strip().lower() == text.lower():
                return p
        if text.isdigit() and 0 <= int(text) < len(self.profiles):
            return self.profiles[int(text)]
        return None

    @property
    def numeric_columns(self):
        return [p for p in self.profiles if p.is_numeric]

    @property
    def n_replacement(self):
        return sum(p.n_replacement for p in self.profiles)


CsvInfo = TableInfo


def profile_rows(source, header, rows, max_rows=50000, encoding=None,
                 delimiter=None, is_canceled=None, decimal_comma=False):
    """Lap ho so tu mot chuoi dong (moi dong la list chuoi/None).

    Tra ve (TableInfo, mau) - mau la toi da 2000 dong dau, dung cho bo do cot.
    """
    profiles = [ColumnProfile(i, h, decimal_comma) for i, h in enumerate(header)]
    sample = []
    n = 0
    ncol = len(header)
    for row in rows:
        if n >= max_rows:
            break
        if not any((c or u"").strip() for c in row):
            continue
        if len(row) < ncol:
            row = list(row) + [None] * (ncol - len(row))
        for i, p in enumerate(profiles):
            p.add(row[i])
        if len(sample) < 2000:
            sample.append(list(row[:ncol]))
        n += 1
        if is_canceled is not None and n % 5000 == 0 and is_canceled():
            break
    truncated = n >= max_rows
    return (TableInfo(source, header, profiles, n, truncated, encoding, delimiter,
                      decimal_comma), sample)


def clean_header(header):
    """Ten cot rong -> cot_N; bo BOM lot vao ten cot dau; dung sau NFC."""
    out = []
    for i, h in enumerate(header):
        h = unicodedata.normalize("NFC", (h or u"").replace(u"﻿", u"")).strip()
        out.append(h or u"cot_%d" % (i + 1))
    return out


# cp1258 luu dau thanh bang ky tu to hop rieng (U+0300, 0301, 0303, 0309, 0323):
# van ban doc ra o dang tach roi, phai dung lai bang NFC moi so sanh/luu dung.
_CP1258_TONES = u"̣̀́̃̉"


def nfc(text):
    return unicodedata.normalize("NFC", text) if text else text


def encode_cp1258(text):
    """Ma hoa tieng Viet sang cp1258 (tach dau thanh khi khong co ky tu dung san)."""
    out = bytearray()
    for cluster in _clusters(text):
        try:
            out += unicodedata.normalize("NFC", cluster).encode("cp1258")
            continue
        except UnicodeEncodeError:
            pass
        parts = unicodedata.normalize("NFD", cluster)
        base = u"".join(c for c in parts if c not in _CP1258_TONES)
        tones = u"".join(c for c in parts if c in _CP1258_TONES)
        out += (unicodedata.normalize("NFC", base) + tones).encode("cp1258")
    return bytes(out)


def _clusters(text):
    """Tach chuoi thanh cum: ky tu goc + cac dau to hop di sau."""
    cur = u""
    for ch in unicodedata.normalize("NFD", text):
        if cur and unicodedata.combining(ch):
            cur += ch
            continue
        if cur:
            yield cur
        cur = ch
    if cur:
        yield cur


def scan(path, max_rows=50000, encoding=None, delimiter=None):
    """Quet file bang module csv cua Python. Dung cho kiem thu khong co QGIS."""
    encoding, delimiter = sniff_file(path, encoding, delimiter)
    with io.open(path, "r", encoding=encoding, errors="replace", newline="") as f:
        rdr = csv.reader(f, delimiter=delimiter)
        try:
            header = clean_header(next(rdr))
        except StopIteration:
            raise ValueError(u"File CSV rỗng: %s" % path)
        rows = ([nfc(c) for c in r] for r in rdr) if encoding == "cp1258" else rdr
        info, sample = profile_rows(path, header, rows, max_rows, encoding, delimiter)
    return info, sample
