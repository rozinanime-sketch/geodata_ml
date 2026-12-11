"""Модуль пространственных и аналитических SQL-запросов для GeoData ML."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.database import DB_PATH, fetch_all


def get_region_summary(db_path: Path | str = DB_PATH) -> list[dict[str, Any]]:
    """SQL-запрос 1: Сводная геостатистика по региональным кластерам."""
    query = """
        SELECT
            r.name AS region_name,
            COUNT(g.object_id) AS object_count,
            ROUND(AVG(g.med_house_val) * 100000, 0) AS avg_price_usd,
            ROUND(AVG(g.med_inc), 2) AS avg_income,
            ROUND(AVG(g.house_age), 1) AS avg_age,
            ROUND(MIN(g.latitude), 2) AS min_lat,
            ROUND(MAX(g.latitude), 2) AS max_lat
        FROM regions r
        LEFT JOIN geo_objects g ON g.region_id = r.region_id
        GROUP BY r.region_id, r.name
        ORDER BY object_count DESC
    """
    return fetch_all(query, db_path=db_path)


def get_user_prediction_history(user_id: int, db_path: Path | str = DB_PATH) -> list[dict[str, Any]]:
    """SQL-запрос 2: История ML-прогнозов пользователя."""
    query = """
        SELECT
            log_id,
            latitude,
            longitude,
            med_inc,
            house_age,
            ave_rooms,
            predicted_val,
            ROUND(predicted_val * 100000, 0) AS predicted_usd,
            model_version,
            created_at
        FROM prediction_logs
        WHERE user_id = ?
        ORDER BY log_id DESC
        LIMIT 30
    """
    return fetch_all(query, (user_id,), db_path=db_path)


def get_map_sample(limit: int = 1200, db_path: Path | str = DB_PATH) -> list[dict[str, Any]]:
    """SQL-запрос 3: Выборка геокоординат для визуализации на карте."""
    query = """
        SELECT
            g.object_id,
            r.name AS region_name,
            g.latitude,
            g.longitude,
            g.med_inc,
            g.med_house_val
        FROM geo_objects g
        JOIN regions r ON r.region_id = g.region_id
        WHERE g.object_id % 17 = 0
        LIMIT ?
    """
    return fetch_all(query, (limit,), db_path=db_path)


def build_and_execute_geo_query(
    region_name: str | None = None,
    min_lat: float | None = None,
    max_lat: float | None = None,
    min_income: float | None = None,
    min_val: float | None = None,
    limit: int = 50,
    db_path: Path | str = DB_PATH,
) -> tuple[str, list[dict[str, Any]]]:
    """Безопасный параметризованный конструктор пространственных SQL-запросов."""
    sql_lines = [
        "SELECT",
        "    g.object_id,",
        "    r.name AS region_name,",
        "    ROUND(g.latitude, 4) AS latitude,",
        "    ROUND(g.longitude, 4) AS longitude,",
        "    ROUND(g.med_inc, 2) AS med_inc,",
        "    g.house_age,",
        "    ROUND(g.ave_rooms, 2) AS ave_rooms,",
        "    ROUND(g.med_house_val * 100000, 0) AS price_usd",
        "FROM geo_objects g",
        "JOIN regions r ON r.region_id = g.region_id",
    ]
    conditions: list[str] = []
    params: list[Any] = []

    if region_name:
        conditions.append("r.name = ?")
        params.append(region_name)
    if min_lat is not None:
        conditions.append("g.latitude >= ?")
        params.append(float(min_lat))
    if max_lat is not None:
        conditions.append("g.latitude <= ?")
        params.append(float(max_lat))
    if min_income is not None:
        conditions.append("g.med_inc >= ?")
        params.append(float(min_income))
    if min_val is not None:
        conditions.append("g.med_house_val >= ?")
        params.append(float(min_val))

    if conditions:
        sql_lines.append("WHERE " + " AND ".join(conditions))

    sql_lines.append("ORDER BY g.med_house_val DESC")
    sql_lines.append("LIMIT ?")
    params.append(max(1, min(int(limit), 200)))

    sql_text = "\n".join(sql_lines)
    rows = fetch_all(sql_text, tuple(params), db_path=db_path)
    return sql_text, rows
