# -*- coding: utf-8 -*-
"""Che khac biet API giua QGIS 3.22 -> 3.4x.

Tu 3.36 QGIS chuyen dan cac enum sang lop Qgis (Qgis.ProcessingSourceType...),
enum cu van con nhung bi danh dau loi thoi. Moi cho can enum trong plugin deu
lay qua day de chay duoc tren ca ban LTR cu lan ban moi.
"""
from __future__ import annotations

from qgis.core import (Qgis, QgsCoordinateReferenceSystem, QgsFeatureRequest,
                       QgsFeatureSink, QgsMapLayerProxyModel,
                       QgsProcessing, QgsProcessingAlgorithm,
                       QgsProcessingParameterDefinition,
                       QgsProcessingParameterField, QgsProcessingParameterNumber,
                       QgsWkbTypes)


def _pick(new_owner, new_path, old_owner, old_name):
    obj = new_owner
    try:
        for part in new_path.split("."):
            obj = getattr(obj, part)
        return obj
    except AttributeError:
        return getattr(old_owner, old_name)


def qgis_version_int():
    return Qgis.QGIS_VERSION_INT


# ------------------------------------------------------------------ CRS
WKT1_GDAL = _pick(Qgis, "CrsWktVariant.Wkt1Gdal", QgsCoordinateReferenceSystem, "WKT1_GDAL")
WKT1_ESRI = _pick(Qgis, "CrsWktVariant.Wkt1Esri", QgsCoordinateReferenceSystem, "WKT1_ESRI")
WKT2_2019 = _pick(Qgis, "CrsWktVariant.Wkt2_2019", QgsCoordinateReferenceSystem, "WKT2_2019")
CRS_FORMAT_WKT = _pick(Qgis, "CrsDefinitionFormat.Wkt", QgsCoordinateReferenceSystem, "FormatWkt")

# ------------------------------------------------------------ Processing
SOURCE_VECTOR_ANY = _pick(Qgis, "ProcessingSourceType.Vector", QgsProcessing, "TypeVector")
SOURCE_VECTOR_POINT = _pick(Qgis, "ProcessingSourceType.VectorPoint", QgsProcessing,
                            "TypeVectorPoint")
PARAM_ADVANCED = _pick(Qgis, "ProcessingParameterFlag.Advanced",
                       QgsProcessingParameterDefinition, "FlagAdvanced")
PARAM_HIDDEN = _pick(Qgis, "ProcessingParameterFlag.Hidden",
                     QgsProcessingParameterDefinition, "FlagHidden")
FIELD_ANY = _pick(Qgis, "ProcessingFieldParameterDataType.Any",
                  QgsProcessingParameterField, "Any")
NUMBER_INTEGER = _pick(Qgis, "ProcessingNumberParameterType.Integer",
                       QgsProcessingParameterNumber, "Integer")
NUMBER_DOUBLE = _pick(Qgis, "ProcessingNumberParameterType.Double",
                      QgsProcessingParameterNumber, "Double")
ALG_NO_THREADING = _pick(Qgis, "ProcessingAlgorithmFlag.NoThreading",
                         QgsProcessingAlgorithm, "FlagNoThreading")

WKB_POINT = _pick(Qgis, "WkbType.Point", QgsWkbTypes, "Point")
WKB_NOGEOM = _pick(Qgis, "WkbType.NoGeometry", QgsWkbTypes, "NoGeometry")

REQUEST_NO_GEOMETRY = _pick(Qgis, "FeatureRequestFlag.NoGeometry", QgsFeatureRequest,
                            "NoGeometry")
SINK_FAST_INSERT = _pick(QgsFeatureSink, "Flag.FastInsert", QgsFeatureSink, "FastInsert")

# ------------------------------------------------------------- layer filters
LAYER_FILTER_VECTOR = _pick(Qgis, "LayerFilter.VectorLayer", QgsMapLayerProxyModel,
                            "VectorLayer")


def mark_advanced(*params):
    for p in params:
        p.setFlags(p.flags() | PARAM_ADVANCED)
    return params


def push_warning(feedback, text):
    if feedback is None:
        return
    if hasattr(feedback, "pushWarning"):
        feedback.pushWarning(text)
    else:
        feedback.reportError(text, False)


def push_html(feedback, html, text):
    """Tin nhan co dinh dang trong nhat ky Processing (QGIS >= 3.36)."""
    if feedback is None:
        return
    if hasattr(feedback, "pushFormattedMessage"):
        feedback.pushFormattedMessage(html, text)
    else:
        feedback.pushInfo(text)


def enum_value(value):
    """Gia tri so cua enum ca kieu cu (int) lan kieu moi (enum Python)."""
    return getattr(value, "value", value)
