# cython: language_level=3, boundscheck=False, wraparound=False, cdivision=True
"""Высокопроизводительный Cython-модуль для пространственных вычислений по геоданным."""

from libc.math cimport asin, cos, sin, sqrt
import numpy as np


cdef double DEG_TO_RAD = 0.017453292519943295
cdef double EARTH_RADIUS_KM = 6371.0


cpdef int classify_region_fast(double lat, double lon) noexcept nogil:
    """Быстрая C-классификация координат по 4 географическим кластерам."""
    if lat >= 36.8:
        return 1
    if lat >= 34.6:
        return 2
    if lon <= -117.6:
        return 3
    return 4


def classify_batch_fast(const double[::1] lats, const double[::1] lons):
    """Пакетная C-классификация массива координат без GIL."""
    cdef Py_ssize_t n = lats.shape[0]
    cdef Py_ssize_t i
    out = np.empty(n, dtype=np.int32)
    cdef int[::1] out_view = out

    with nogil:
        for i in range(n):
            out_view[i] = classify_region_fast(lats[i], lons[i])
    return out


cpdef double haversine_km_fast(double lat1, double lon1, double lat2, double lon2) noexcept nogil:
    """Расстояние по формуле гаверсинусов (в км) на чистом C."""
    cdef double dlat = (lat2 - lat1) * DEG_TO_RAD
    cdef double dlon = (lon2 - lon1) * DEG_TO_RAD
    cdef double rlat1 = lat1 * DEG_TO_RAD
    cdef double rlat2 = lat2 * DEG_TO_RAD
    cdef double a = sin(dlat * 0.5) ** 2 + cos(rlat1) * cos(rlat2) * sin(dlon * 0.5) ** 2
    return 2.0 * EARTH_RADIUS_KM * asin(sqrt(a))


def batch_haversine_km(const double[::1] lats, const double[::1] lons, double target_lat, double target_lon):
    """Вычисляет расстояния в км от заданной точки до всех 20 640 геообъектов без GIL."""
    cdef Py_ssize_t n = lats.shape[0]
    cdef Py_ssize_t i
    out = np.empty(n, dtype=np.float64)
    cdef double[::1] out_view = out

    with nogil:
        for i in range(n):
            out_view[i] = haversine_km_fast(lats[i], lons[i], target_lat, target_lon)
    return out
