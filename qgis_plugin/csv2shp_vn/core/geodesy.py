# -*- coding: utf-8 -*-
"""Phep tinh trac dia thuan Python, dung lam chuan doi chieu doc lap voi PROJ.

Plugin chuyen toa do bang chinh bo may cua QGIS (QgsCoordinateTransform). Module
nay KHONG thay the bo may do; no co hai viec:

  1. Kiem chung: moi he toa do Viet Nam dang ky vao QGIS deu duoc chieu thu va
     so voi cong thuc o day. Neu QGIS/PROJ hieu sai dinh nghia (vi du doc nham
     tham so ty le thanh 747 093 ppm, hay tu ghep sang mot ma EPSG khac quy uoc)
     thi phep so lech ngay, thay vi ghi ra mot lop sai hang tram met.
  2. Do nhanh: bo giai kinh tuyen truc thu ~120 phuong an tren vai tram diem.
     Tinh bang cong thuc nhanh hon hang chuc lan so voi tao 120 phep chuyen
     PROJ; phuong an thang cuoc sau do van duoc QGIS tinh lai de xac nhan.

Transverse Mercator: chuoi Kruger bac 6 (Karney 2011), sai so co nanomet trong
pham vi mui chieu. Helmert 7 tham so: quy uoc position vector, goc nho - giong
het cach PROJ dien giai +towgs84 (ke ca chieu nguoc dung ma tran chuyen vi).
"""
from __future__ import annotations
import math

WGS84_A = 6378137.0
WGS84_F = 1.0 / 298.257223563

ARCSEC = math.pi / (180.0 * 3600.0)


class Ellipsoid(object):
    __slots__ = ("a", "f", "e2", "e", "n", "A", "alpha", "beta")

    def __init__(self, a=WGS84_A, f=WGS84_F):
        self.a, self.f = a, f
        self.e2 = f * (2.0 - f)
        self.e = math.sqrt(self.e2)
        n = f / (2.0 - f)
        self.n = n
        n2, n3, n4, n5, n6 = n * n, n ** 3, n ** 4, n ** 5, n ** 6
        self.A = a / (1.0 + n) * (1.0 + n2 / 4.0 + n4 / 64.0 + n6 / 256.0)
        self.alpha = (
            n / 2.0 - 2.0 * n2 / 3.0 + 5.0 * n3 / 16.0 + 41.0 * n4 / 180.0
            - 127.0 * n5 / 288.0 + 7891.0 * n6 / 37800.0,
            13.0 * n2 / 48.0 - 3.0 * n3 / 5.0 + 557.0 * n4 / 1440.0
            + 281.0 * n5 / 630.0 - 1983433.0 * n6 / 1935360.0,
            61.0 * n3 / 240.0 - 103.0 * n4 / 140.0 + 15061.0 * n5 / 26880.0
            + 167603.0 * n6 / 181440.0,
            49561.0 * n4 / 161280.0 - 179.0 * n5 / 168.0
            + 6601661.0 * n6 / 7257600.0,
            34729.0 * n5 / 80640.0 - 3418889.0 * n6 / 1995840.0,
            212378941.0 * n6 / 319334400.0,
        )
        self.beta = (
            n / 2.0 - 2.0 * n2 / 3.0 + 37.0 * n3 / 96.0 - n4 / 360.0
            - 81.0 * n5 / 512.0 + 96199.0 * n6 / 604800.0,
            n2 / 48.0 + n3 / 15.0 - 437.0 * n4 / 1440.0 + 46.0 * n5 / 105.0
            - 1118711.0 * n6 / 3870720.0,
            17.0 * n3 / 480.0 - 37.0 * n4 / 840.0 - 209.0 * n5 / 4480.0
            + 5569.0 * n6 / 90720.0,
            4397.0 * n4 / 161280.0 - 11.0 * n5 / 504.0
            - 830251.0 * n6 / 7257600.0,
            4583.0 * n5 / 161280.0 - 108847.0 * n6 / 3991680.0,
            20648693.0 * n6 / 638668800.0,
        )


WGS84 = Ellipsoid()


# --------------------------------------------------------- Transverse Mercator
def tm_forward(lon, lat, lon0, k0=0.9999, fe=500000.0, fn=0.0, ell=WGS84):
    """Kinh/vi do (do) -> (E, N) met."""
    phi = math.radians(lat)
    lam = math.radians(lon - lon0)
    e = ell.e
    tau = math.tan(phi)
    sig = math.sinh(e * math.atanh(e * tau / math.sqrt(1.0 + tau * tau)))
    taup = tau * math.sqrt(1.0 + sig * sig) - sig * math.sqrt(1.0 + tau * tau)
    cl = math.cos(lam)
    xip = math.atan2(taup, cl)
    etap = math.asinh(math.sin(lam) / math.sqrt(taup * taup + cl * cl))
    xi, eta = xip, etap
    for j, a in enumerate(ell.alpha, 1):
        xi += a * math.sin(2 * j * xip) * math.cosh(2 * j * etap)
        eta += a * math.cos(2 * j * xip) * math.sinh(2 * j * etap)
    return fe + k0 * ell.A * eta, fn + k0 * ell.A * xi


def tm_inverse(x, y, lon0, k0=0.9999, fe=500000.0, fn=0.0, ell=WGS84):
    """(E, N) met -> kinh/vi do (do)."""
    xi = (y - fn) / (k0 * ell.A)
    eta = (x - fe) / (k0 * ell.A)
    xip, etap = xi, eta
    for j, b in enumerate(ell.beta, 1):
        xip -= b * math.sin(2 * j * xi) * math.cosh(2 * j * eta)
        etap -= b * math.cos(2 * j * xi) * math.sinh(2 * j * eta)
    sh = math.sinh(etap)
    cx = math.cos(xip)
    taup = math.sin(xip) / math.sqrt(sh * sh + cx * cx)
    lam = math.atan2(sh, cx)
    e2 = ell.e2
    e = ell.e
    tau = taup
    for _ in range(8):
        sq = math.sqrt(1.0 + tau * tau)
        sig = math.sinh(e * math.atanh(e * tau / sq))
        taui = tau * math.sqrt(1.0 + sig * sig) - sig * sq
        dtau = ((taup - taui) / math.sqrt(1.0 + taui * taui)
                * (1.0 + (1.0 - e2) * tau * tau) / ((1.0 - e2) * sq))
        tau += dtau
        if abs(dtau) < 1e-14:
            break
    return lon0 + math.degrees(lam), math.degrees(math.atan(tau))


# ------------------------------------------------------------- ECEF / Helmert
def geodetic_to_ecef(lon, lat, h=0.0, ell=WGS84):
    phi, lam = math.radians(lat), math.radians(lon)
    sp, cp = math.sin(phi), math.cos(phi)
    N = ell.a / math.sqrt(1.0 - ell.e2 * sp * sp)
    return ((N + h) * cp * math.cos(lam),
            (N + h) * cp * math.sin(lam),
            (N * (1.0 - ell.e2) + h) * sp)


def ecef_to_geodetic(X, Y, Z, ell=WGS84):
    p = math.hypot(X, Y)
    lam = math.atan2(Y, X)
    e2 = ell.e2
    phi = math.atan2(Z, p * (1.0 - e2))
    h = 0.0
    for _ in range(12):
        sp = math.sin(phi)
        N = ell.a / math.sqrt(1.0 - e2 * sp * sp)
        h = p / math.cos(phi) - N
        nphi = math.atan2(Z, p * (1.0 - e2 * N / (N + h)))
        if abs(nphi - phi) < 1e-15:
            phi = nphi
            break
        phi = nphi
    return math.degrees(lam), math.degrees(phi), h


class Helmert(object):
    """Bay tham so theo quy uoc +towgs84 cua PROJ: nguon (datum dia phuong) -> WGS84.

    tx, ty, tz  met; rx, ry, rz  giay cung; ds  phan trieu (ppm).
    """

    __slots__ = ("t", "r", "s")

    def __init__(self, tx, ty, tz, rx, ry, rz, ds):
        self.t = (tx, ty, tz)
        rx, ry, rz = rx * ARCSEC, ry * ARCSEC, rz * ARCSEC
        # Position vector, goc nho (PROJ helmert, khong +exact)
        self.r = ((1.0, -rz, ry),
                  (rz, 1.0, -rx),
                  (-ry, rx, 1.0))
        self.s = 1.0 + ds * 1e-6

    def to_wgs84(self, X, Y, Z):
        r, s, t = self.r, self.s, self.t
        return (t[0] + s * (r[0][0] * X + r[0][1] * Y + r[0][2] * Z),
                t[1] + s * (r[1][0] * X + r[1][1] * Y + r[1][2] * Z),
                t[2] + s * (r[2][0] * X + r[2][1] * Y + r[2][2] * Z))

    def from_wgs84(self, X, Y, Z):
        """Chieu nguoc giong PROJ: nhan ma tran chuyen vi, khong nghich dao dung."""
        r, s, t = self.r, self.s, self.t
        x, y, z = (X - t[0]) / s, (Y - t[1]) / s, (Z - t[2]) / s
        return (r[0][0] * x + r[1][0] * y + r[2][0] * z,
                r[0][1] * x + r[1][1] * y + r[2][1] * z,
                r[0][2] * x + r[1][2] * y + r[2][2] * z)

    def lonlat_from_wgs84(self, lon, lat):
        """Kinh/vi do WGS84 -> kinh/vi do datum dia phuong (mien 2D, h = 0)."""
        X, Y, Z = geodetic_to_ecef(lon, lat, 0.0)
        lo, la, _ = ecef_to_geodetic(*self.from_wgs84(X, Y, Z))
        return lo, la

    def lonlat_to_wgs84(self, lon, lat):
        X, Y, Z = geodetic_to_ecef(lon, lat, 0.0)
        lo, la, _ = ecef_to_geodetic(*self.to_wgs84(X, Y, Z))
        return lo, la


def metres_between(lon1, lat1, lon2, lat2):
    """Khoang cach mat cau (m) - du dung de bao sai so co mm den km."""
    R = 6371008.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin((p2 - p1) / 2.0) ** 2 + math.cos(p1) * math.cos(p2)
         * math.sin(math.radians(lon2 - lon1) / 2.0) ** 2)
    return 2.0 * R * math.asin(min(1.0, math.sqrt(a)))
