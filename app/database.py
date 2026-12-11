"""Модуль инициализации и работы с базой данных SQLite для GeoData ML (20 640 геообъектов)."""

from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path
from typing import Any

from sklearn.datasets import fetch_california_housing
import numpy as np

try:
    from app.geo_fast import classify_batch_fast as _cy_classify_batch
except ImportError:  # fallback на чистый Python, если Cython-расширение не собрано
    _cy_classify_batch = None

DB_PATH = Path(__file__).resolve().parent.parent / "geodata.db"


def hash_password(password: str) -> str:
    """Возвращает SHA-256 хеш пароля."""
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def get_connection(db_path: Path | str = DB_PATH) -> sqlite3.Connection:
    """Создаёт подключение к SQLite с включёнными внешними ключами."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS roles (
    role_id INTEGER PRIMARY KEY AUTOINCREMENT,
    role_name TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role_id INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (role_id) REFERENCES roles(role_id)
);

CREATE TABLE IF NOT EXISTS regions (
    region_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    lat_min REAL NOT NULL,
    lat_max REAL NOT NULL,
    lon_min REAL NOT NULL,
    lon_max REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS geo_objects (
    object_id INTEGER PRIMARY KEY AUTOINCREMENT,
    region_id INTEGER NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    med_inc REAL NOT NULL,
    house_age REAL NOT NULL,
    ave_rooms REAL NOT NULL,
    ave_bedrms REAL NOT NULL,
    population REAL NOT NULL,
    ave_occup REAL NOT NULL,
    med_house_val REAL NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (region_id) REFERENCES regions(region_id)
);

CREATE TABLE IF NOT EXISTS prediction_logs (
    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    med_inc REAL NOT NULL,
    house_age REAL NOT NULL,
    ave_rooms REAL NOT NULL,
    ave_bedrms REAL NOT NULL,
    population REAL NOT NULL,
    ave_occup REAL NOT NULL,
    predicted_val REAL NOT NULL,
    model_version TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS audit_history (
    audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    action TEXT NOT NULL,
    details TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);

CREATE INDEX IF NOT EXISTS idx_geo_region ON geo_objects(region_id);
CREATE INDEX IF NOT EXISTS idx_geo_coords ON geo_objects(latitude, longitude);
"""


def classify_region_id(lat: float, lon: float) -> int:
    """Определяет идентификатор географического кластера по координатам."""
    if lat >= 36.8:
        return 1  # Северный кластер (Bay Area / Sacramento)
    if lat >= 34.6:
        return 2  # Центральный кластер
    if lon <= -117.6:
        return 3  # Южная агломерация (Los Angeles)
    return 4      # Южный прибрежный / восточный кластер (San Diego / Inland)


def init_db(db_path: Path | str = DB_PATH) -> None:
    """Создаёт таблицы и импортирует 20 640 реальных геообъектов при первом запуске."""
    conn = get_connection(db_path)
    try:
        conn.executescript(SCHEMA_SQL)
        cur = conn.cursor()

        if cur.execute("SELECT COUNT(*) FROM roles").fetchone()[0] == 0:
            cur.executemany(
                "INSERT INTO roles (role_name, description) VALUES (?, ?)",
                [
                    ("admin", "Администратор: управление БД, переобучение ML-модели, SQL-конструктор"),
                    ("analyst", "Геоаналитик: пространственные SQL-запросы и ML-прогнозирование"),
                    ("viewer", "Пользователь: просмотр геокарты и базовый прогноз стоимости"),
                ],
            )
            cur.executemany(
                "INSERT INTO users (username, full_name, email, password_hash, role_id) VALUES (?, ?, ?, ?, ?)",
                [
                    ("admin", "Рожин И. О.", "rozhin@geodata.local", hash_password("admin123"), 1),
                    ("analyst1", "Соколов Д. А.", "sokolov@geodata.local", hash_password("analyst123"), 2),
                    ("viewer1", "Петрова М. С.", "petrova@geodata.local", hash_password("viewer123"), 3),
                ],
            )
            cur.executemany(
                "INSERT INTO regions (region_id, name, lat_min, lat_max, lon_min, lon_max) VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (1, "Северный кластер (Bay Area / Sacramento)", 36.8, 42.0, -124.5, -119.5),
                    (2, "Центральное побережье и долина", 34.6, 36.8, -122.0, -117.0),
                    (3, "Южная агломерация (Los Angeles)", 32.5, 34.6, -120.5, -117.6),
                    (4, "Юго-восточный кластер (San Diego / Inland)", 32.5, 34.6, -117.6, -114.0),
                ],
            )

            dataset = fetch_california_housing(as_frame=True).frame
            if _cy_classify_batch is not None:
                lats = np.ascontiguousarray(dataset["Latitude"].to_numpy(dtype=np.float64))
                lons = np.ascontiguousarray(dataset["Longitude"].to_numpy(dtype=np.float64))
                region_ids = _cy_classify_batch(lats, lons).tolist()
            else:
                region_ids = [
                    classify_region_id(float(lat), float(lon))
                    for lat, lon in zip(dataset["Latitude"], dataset["Longitude"])
                ]

            rows_to_insert = [
                (
                    int(reg_id),
                    float(r.Latitude),
                    float(r.Longitude),
                    float(r.MedInc),
                    float(r.HouseAge),
                    float(r.AveRooms),
                    float(r.AveBedrms),
                    float(r.Population),
                    float(r.AveOccup),
                    float(r.MedHouseVal),
                )
                for reg_id, r in zip(region_ids, dataset.itertuples(index=False))
            ]
            cur.executemany(
                """
                INSERT INTO geo_objects (
                    region_id, latitude, longitude, med_inc, house_age,
                    ave_rooms, ave_bedrms, population, ave_occup, med_house_val
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows_to_insert,
            )
            cur.execute(
                "INSERT INTO audit_history (user_id, action, details) VALUES (?, ?, ?)",
                (1, "INIT_DB", f"Импортировано {len(rows_to_insert)} реальных геообъектов"),
            )
        conn.commit()
    finally:
        conn.close()


def fetch_one(query: str, params: tuple[Any, ...] = (), db_path: Path | str = DB_PATH) -> dict[str, Any] | None:
    conn = get_connection(db_path)
    try:
        row = conn.execute(query, params).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def fetch_all(query: str, params: tuple[Any, ...] = (), db_path: Path | str = DB_PATH) -> list[dict[str, Any]]:
    conn = get_connection(db_path)
    try:
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
