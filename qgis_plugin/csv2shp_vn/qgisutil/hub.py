# -*- coding: utf-8 -*-
"""Cau noi nhe: thuat toan Processing -> bang dieu khien cua plugin.

Thuat toan chay o luong nen va co the chay ca khi khong co giao dien
(qgis_process). Chung chi goi publish() trong postProcessAlgorithm (luong
chinh); neu bang dieu khien dang mo, no nhan bao cao va hien ngay trong QGIS.
"""
from __future__ import annotations

_listeners = []


def subscribe(callback):
    if callback not in _listeners:
        _listeners.append(callback)


def unsubscribe(callback):
    if callback in _listeners:
        _listeners.remove(callback)


def publish(kind, payload):
    for cb in list(_listeners):
        try:
            cb(kind, payload)
        except Exception:          # giao dien hong khong duoc lam hong thuat toan
            pass
