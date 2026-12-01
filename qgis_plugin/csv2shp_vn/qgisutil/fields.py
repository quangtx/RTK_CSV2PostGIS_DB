# -*- coding: utf-8 -*-
"""Ke hoach truong dau ra: tu suy tu du lieu, hoac theo bang "Field mapping".

Bang Field mapping la bo sua truong goc cua QGIS (giong thuat toan Refactor
fields): moi dong la mot bieu thuc QGIS + ten + kieu + do rong. Them truong
hang so chi can bieu thuc 'RTK Hai Phong'; truong tinh toan dung bieu thuc bat ky.

AUTO_TYPES: CSV keo-tha vao QGIS (GDAL) cho moi cot la chuoi, nen bang mapping
sinh tu lop do cung toan chuoi. Khi bat, cot lay nguyen tu nguon ma du lieu la
so/ngay se duoc ghi dung kieu, do rong va so le lay tu ho so cot.
"""
from __future__ import annotations
import re

from qgis.core import (QgsExpression, QgsField, QgsFields)
from qgis.PyQt.QtCore import QDate, QDateTime, QVariant

from ..core import schema, sniff
from .source import plain, stringify

K = schema
KIND_QVARIANT = {
    K.K_INT: QVariant.Int, K.K_INT64: QVariant.LongLong, K.K_DOUBLE: QVariant.Double,
    K.K_STRING: QVariant.String, K.K_DATE: QVariant.Date, K.K_BOOL: QVariant.Bool,
    "datetime": QVariant.DateTime,
}
KIND_TYPENAME = {
    K.K_INT: "integer", K.K_INT64: "integer64", K.K_DOUBLE: "double",
    K.K_STRING: "string", K.K_DATE: "date", K.K_BOOL: "boolean",
    "datetime": "datetime",
}
KIND_LABEL = {
    K.K_INT: u"số nguyên", K.K_INT64: u"số nguyên lớn", K.K_DOUBLE: u"số thực",
    K.K_STRING: u"chuỗi", K.K_DATE: u"ngày", K.K_BOOL: u"đúng/sai",
    "datetime": u"ngày giờ",
}

_QV = {int(QVariant.Bool): K.K_BOOL, int(QVariant.Int): K.K_INT,
       int(QVariant.UInt): K.K_INT, int(QVariant.LongLong): K.K_INT64,
       int(QVariant.ULongLong): K.K_INT64, int(QVariant.Double): K.K_DOUBLE,
       int(QVariant.String): K.K_STRING, int(QVariant.Date): K.K_DATE,
       int(QVariant.DateTime): "datetime"}


def kind_from_type(qtype):
    try:
        return _QV.get(int(getattr(qtype, "value", qtype)), K.K_STRING)
    except (TypeError, ValueError):
        return K.K_STRING


class FieldPlan(object):
    __slots__ = ("name", "kind", "length", "precision", "expression",
                 "src_index", "alias", "comment", "note")

    def __init__(self, name, kind, length=0, precision=0, expression=u"",
                 src_index=None, alias=u"", comment=u""):
        self.name, self.kind = name, kind
        self.length, self.precision = int(length or 0), int(precision or 0)
        self.expression, self.src_index = expression, src_index
        self.alias, self.comment = alias or u"", comment or u""
        self.note = u""

    @property
    def is_constant(self):
        return self.src_index is None

    def describe(self):
        size = u""
        if self.length:
            size = u"(%d%s)" % (self.length, u",%d" % self.precision
                                if self.kind == K.K_DOUBLE else u"")
        return u"%s: %s%s" % (self.name, KIND_LABEL.get(self.kind, self.kind), size)

    def as_mapping(self):
        """Dang dict cua tham so QgsProcessingParameterFieldMapping."""
        return {"name": self.name, "type": int(KIND_QVARIANT[self.kind]),
                "type_name": KIND_TYPENAME[self.kind], "length": self.length,
                "precision": self.precision, "sub_type": 0,
                "expression": self.expression, "alias": self.alias,
                "comment": self.comment}

    def __repr__(self):
        return "<FieldPlan %s>" % self.describe()


def column_ref(name):
    return QgsExpression.quotedColumnRef(name)


def plain_ref_index(expression, fields):
    """Chi so cot neu bieu thuc chi la tham chieu mot cot ("ten" hoac ten)."""
    expr = (expression or u"").strip()
    if not expr:
        return None
    m = re.match(r'^"((?:[^"]|"")*)"$', expr)
    name = m.group(1).replace(u'""', u'"') if m else expr
    idx = fields.lookupField(name)
    return idx if idx >= 0 else None


def inferred_plans(info, fields, dbf):
    """Moi cot nguon -> mot truong, kieu/do rong suy tu ho so cot."""
    plans = []
    for p in info.profiles:
        kind, length, prec = K.infer(p, dbf, info.truncated)
        plans.append(FieldPlan(p.name, kind, length, prec,
                               column_ref(fields.at(p.index).name()), p.index))
    return plans


def plans_from_mapping(mapping, info, fields, auto_types, dbf):
    plans = []
    for m in mapping or []:
        if not isinstance(m, dict):
            continue
        name = (u"%s" % (m.get("name") or u"")).strip()
        expr = u"%s" % (m.get("expression") or u"")
        if not name and not expr.strip():
            continue
        kind = kind_from_type(m.get("type", QVariant.String))
        plan = FieldPlan(name or u"field", kind, m.get("length", 0) or 0,
                         m.get("precision", 0) or 0, expr,
                         plain_ref_index(expr, fields), m.get("alias", u""),
                         m.get("comment", u""))
        if plan.src_index is not None and plan.src_index < len(info.profiles):
            _fit_source(plan, info.profiles[plan.src_index], fields.at(plan.src_index),
                        dbf, info.truncated, auto_types)
        plans.append(plan)
    return plans


NUMERIC = (K.K_INT, K.K_INT64, K.K_DOUBLE)


def _fit_source(plan, prof, src_field, dbf, truncated, auto_types):
    """Kieu/do rong cho cot lay nguyen tu nguon.

    auto_types: doi truong chuoi (lop GDAL) sang so/ngay theo du lieu.
    Do rong 0 = "chua dat": voi DBF luon dien theo ho so cot, neu khong GDAL
    se cat so ma chi bao canh bao (gia tri mat, file van ghi).
    """
    ikind, ilen, iprec = K.infer(prof, dbf, truncated)
    src_kind = kind_from_type(src_field.type())
    if (auto_types and plan.kind == K.K_STRING and src_kind == K.K_STRING
            and ikind != K.K_STRING):
        plan.kind, plan.length, plan.precision = ikind, ilen, iprec
        plan.note = u"tự nhận kiểu %s" % KIND_LABEL[ikind]
        return
    if plan.length:
        return
    if plan.kind in NUMERIC and ikind in NUMERIC:
        if plan.kind == K.K_DOUBLE:
            plan.precision = plan.precision or iprec
            if dbf:
                digits = max(prof.max_int_digits, 1)
                plan.length = min(K.DBF_NUM_WIDTH_MAX + 1,
                                  max(plan.precision + 3, digits + plan.precision + 2))
        elif dbf:
            plan.length = ilen if ikind != K.K_DOUBLE else min(
                K.DBF_NUM_WIDTH_MAX + 1, max(prof.max_int_digits, 1) + 2)
    elif plan.kind == K.K_STRING and dbf:
        plan.length = ilen if ikind == K.K_STRING else K.DBF_STR_MAX


def finalize(plans, dbf):
    """Ap quy tac ten + gioi han DBF. Tra ve [(ten cu, ten moi)] da doi."""
    olds = [p.name for p in plans]
    news = K.normalize_names(olds, dbf)
    renamed = []
    for p, old, new in zip(plans, olds, news):
        if new != old:
            renamed.append((old, new))
            p.name = new
        if dbf:
            _fit_dbf(p)
    return renamed


def _fit_dbf(p):
    """Do rong an toan cho DBF khi chua dat (truong bieu thuc, hang so...)."""
    if p.kind == K.K_BOOL:
        p.kind, p.length, p.precision = K.K_INT, 2, 0
    elif p.kind == "datetime":
        p.kind, p.length, p.precision = K.K_STRING, 19, 0
    if p.kind == K.K_STRING:
        p.length = min(p.length or K.DBF_STR_MAX, K.DBF_STR_MAX)
    elif p.kind == K.K_DOUBLE:
        if not p.length:
            p.precision = p.precision or 6
            p.length = K.DBF_NUM_WIDTH_MAX + 1
        p.precision = min(p.precision, p.length - 3) if p.length > 3 else 0
    elif p.kind == K.K_INT:
        p.length = p.length or 11
    elif p.kind == K.K_INT64:
        p.length = p.length or 20
    elif p.kind == K.K_DATE:
        p.length = 8


def validate(plans, dbf):
    errs = []
    if not plans:
        errs.append(u"Không có trường nào được chọn.")
    seen = set()
    for p in plans:
        if not p.name.strip():
            errs.append(u"Có trường bị bỏ trống tên.")
        if p.name.lower() in seen:
            errs.append(u"Trùng tên trường: “%s”." % p.name)
        seen.add(p.name.lower())
        if dbf and len(p.name) > K.DBF_NAME_LEN:
            errs.append(u"Tên trường “%s” dài quá %d ký tự." % (p.name, K.DBF_NAME_LEN))
        msg = K.validate_width(p.kind, p.length, p.precision, dbf)
        if msg:
            errs.append(u"Trường “%s”: %s." % (p.name, msg))
        if not p.expression.strip():
            errs.append(u"Trường “%s” chưa có biểu thức/cột nguồn." % p.name)
    return errs


def qgs_fields(plans):
    out = QgsFields()
    for p in plans:
        f = QgsField(p.name, KIND_QVARIANT[p.kind], KIND_TYPENAME[p.kind],
                     p.length, p.precision if p.kind == K.K_DOUBLE else 0)
        if p.alias:
            f.setAlias(p.alias)
        out.append(f)
    return out


# ------------------------------------------------------------ chuyen gia tri
_DATE_PATTERNS = [
    (re.compile(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})"), (1, 2, 3)),
    (re.compile(r"^(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})"), (3, 2, 1)),   # dd/mm/yyyy
    (re.compile(r"^(\d{4})(\d{2})(\d{2})$"), (1, 2, 3)),                # yyyymmdd
]


def parse_date(text):
    t = (u"%s" % text).strip()
    for pat, (yi, mi, di) in _DATE_PATTERNS:
        m = pat.match(t)
        if m:
            d = QDate(int(m.group(yi)), int(m.group(mi)), int(m.group(di)))
            if d.isValid():
                return d
    return None


_TRUE = (u"t", u"true", u"y", u"yes", u"1", u"c", u"có", u"co", u"đ", u"đúng", u"x")
_FALSE = (u"f", u"false", u"n", u"no", u"0", u"k", u"không", u"khong", u"s", u"sai")


def convert(value, plan, normalize=False):
    """Ep mot gia tri (tu cot nguon hoac bieu thuc) sang kieu cua truong.

    Tra ve (gia tri, loi?) - loi=True khi co du lieu nhung khong ep duoc.
    """
    value = plain(value)
    if value is None:
        return None, False
    kind = plan.kind
    if isinstance(value, str) and not value.strip() and kind != K.K_STRING:
        return None, False
    if kind in (K.K_INT, K.K_INT64):
        if isinstance(value, bool):
            return int(value), False
        v = sniff.to_float(value)
        if v is None:
            return None, True
        return int(round(v)), False
    if kind == K.K_DOUBLE:
        if isinstance(value, bool):
            return float(value), False
        v = sniff.to_float(value)
        if v is None:
            return None, True
        return (round(v, plan.precision) if plan.precision else v), False
    if kind == K.K_DATE:
        if isinstance(value, QDate):
            return value, False
        if isinstance(value, QDateTime):
            return value.date(), False
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        d = parse_date(value)
        return (d, False) if d is not None else (None, True)
    if kind == "datetime":
        if isinstance(value, (QDateTime, QDate)):
            return value, False
        dt = QDateTime.fromString(u"%s" % value, "yyyy-MM-ddTHH:mm:ss")
        if not dt.isValid():
            dt = QDateTime.fromString(u"%s" % value, "yyyy-MM-dd HH:mm:ss")
        return (dt, False) if dt.isValid() else (None, True)
    if kind == K.K_BOOL:
        if isinstance(value, bool):
            return value, False
        t = (u"%s" % value).strip().lower()
        if t in _TRUE:
            return True, False
        if t in _FALSE:
            return False, False
        return None, True
    # chuoi
    text = stringify(value, normalize)
    if text is None:
        return None, False
    if plan.length and len(text) > plan.length:
        return text[:plan.length], False
    return text, False


class RowBuilder(object):
    """Tinh gia tri cac truong cho tung doi tuong nguon."""

    def __init__(self, plans, source_fields, expression_context, normalize=False):
        self.plans = plans
        self.normalize = normalize
        self.ctx = expression_context
        self.ops = []
        self.needs_context = False
        self.errors = {}              # ten truong -> so loi
        for p in plans:
            if p.src_index is not None:
                self.ops.append((p, p.src_index, None))
                continue
            exp = QgsExpression(p.expression)
            if exp.hasParserError():
                raise ValueError(u"Biểu thức của trường “%s” lỗi: %s"
                                 % (p.name, exp.parserErrorString()))
            exp.prepare(self.ctx)
            self.ops.append((p, None, exp))
            self.needs_context = True

    def values(self, feature):
        if self.needs_context:
            self.ctx.setFeature(feature)
        out = []
        attrs = feature.attributes()
        for plan, idx, exp in self.ops:
            if exp is None:
                raw = attrs[idx] if idx < len(attrs) else None
            else:
                raw = exp.evaluate(self.ctx)
                if exp.hasEvalError():
                    self.errors[plan.name] = self.errors.get(plan.name, 0) + 1
                    out.append(None)
                    continue
            val, bad = convert(raw, plan, self.normalize)
            if bad:
                self.errors[plan.name] = self.errors.get(plan.name, 0) + 1
            out.append(val)
        return out

