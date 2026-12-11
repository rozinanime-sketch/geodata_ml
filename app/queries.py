"""Модуль пространственных и аналитических SQL-запросов для GeoStream ML (NASA ISS + USGS)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.database import DB_PATH, fetch_all


def get_region_summary(db_path: Path | str = DB_PATH) -> list[dict[str, Any]]:
    """SQL-запрос 1: Сводная геостатистика по 4 макрорегионам Земли."""
    query = """
        SELECT
            r.name AS region_name,
            COUNT(s.event_id) AS event_count,
            ROUND(AVG(s.mag), 2) AS avg_mag,
            ROUND(MAX(s.mag), 2) AS max_mag,
            ROUND(AVG(s.depth), 1) AS avg_depth_km,
            SUM(CASE WHEN s.mag >= 4.5 THEN 1 ELSE 0 END) AS strong_events
        FROM regions r
        LEFT JOIN seismic_events s ON s.region_id = r.region_id
        GROUP BY r.region_id, r.name
        ORDER BY event_count DESC
    """
    return fetch_all(query, db_path=db_path)


def get_user_prediction_history(user_id: int, db_path: Path | str = DB_PATH) -> list[dict[str, Any]]:
    """SQL-запрос 2: История ML-прогнозов пользователя."""
    query = """
        SELECT
            log_id,
            latitude,
            longitude,
            depth,
            predicted_mag,
            risk_level,
            model_version,
            created_at
        FROM prediction_logs
        WHERE user_id = ?
        ORDER BY log_id DESC
        LIMIT 25
    """
    return fetch_all(query, (user_id,), db_path=db_path)


def get_recent_iss_telemetry(limit: int = 15, db_path: Path | str = DB_PATH) -> list[dict[str, Any]]:
    """SQL-запрос 3: Последние точки орбитальной телеметрии МКС."""
    query = """
        SELECT telemetry_id, latitude, longitude, altitude, velocity, visibility, nearest_event_km, recorded_at
        FROM iss_telemetry
        ORDER BY telemetry_id DESC
        LIMIT ?
    """
    return fetch_all(query, (limit,), db_path=db_path)


def build_and_execute_geo_query(
    region_name: str | None = None,
    min_mag: float | None = None,
    max_depth: float | None = None,
    search_place: str | None = None,
    limit: int = 50,
    db_path: Path | str = DB_PATH,
) -> tuple[str, list[dict[str, Any]]]:
    """Безопасный параметризованный конструктор пространственных SQL-запросов."""
    sql_lines = [
        "SELECT",
        "    s.event_id,",
        "    r.name AS region_name,",
        "    ROUND(s.latitude, 3) AS latitude,",
        "    ROUND(s.longitude, 3) AS longitude,",
        "    ROUND(s.depth, 1) AS depth_km,",
        "    ROUND(s.mag, 2) AS mag,",
        "    s.place,",
        "    s.event_time",
        "FROM seismic_events s",
        "JOIN regions r ON r.region_id = s.region_id",
    ]
    conditions: list[str] = []
    params: list[Any] = []

    if region_name:
        conditions.append("r.name = ?")
        params.append(region_name)
    if min_mag is not None:
        conditions.append("s.mag >= ?")
        params.append(float(min_mag))
    if max_depth is not None:
        conditions.append("s.depth <= ?")
        params.append(float(max_depth))
    if search_place:
        conditions.append("s.place LIKE ?")
        params.append(f"%{search_place.strip()}%")

    if conditions:
        sql_lines.append("WHERE " + " AND ".join(conditions))

    sql_lines.append("ORDER BY s.mag DESC, s.event_id DESC")
    sql_lines.append("LIMIT ?")
    params.append(max(1, min(int(limit), 200)))

    sql_text = "\n".join(sql_lines)
    rows = fetch_all(sql_text, tuple(params), db_path=db_path)
    return sql_text, rows
