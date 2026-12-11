"""Модуль инициализации и работы с БД SQLite для GeoStream ML (NASA ISS + USGS Global)."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

try:
    from app.geo_fast import classify_batch_fast as _cy_classify_batch
except ImportError:
    _cy_classify_batch = None

DB_PATH = Path(__file__).resolve().parent.parent / "geodata.db"
CSV_PATH = Path(__file__).resolve().parent.parent / "data" / "usgs_global_earthquakes.csv"


def get_connection(db_path: Path | str = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path), timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    conn.execute("PRAGMA busy_timeout = 10000;")
    return conn


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS regions (
    region_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS seismic_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    usgs_id TEXT UNIQUE,
    region_id INTEGER NOT NULL,
    event_time TEXT NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    depth REAL NOT NULL,
    mag REAL NOT NULL,
    mag_type TEXT NOT NULL,
    nst REAL NOT NULL,
    gap REAL NOT NULL,
    rms REAL NOT NULL,
    place TEXT NOT NULL,
    FOREIGN KEY (region_id) REFERENCES regions(region_id)
);

CREATE TABLE IF NOT EXISTS iss_telemetry (
    telemetry_id INTEGER PRIMARY KEY AUTOINCREMENT,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    altitude REAL NOT NULL,
    velocity REAL NOT NULL,
    visibility TEXT NOT NULL,
    nearest_event_km REAL NOT NULL,
    recorded_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS prediction_logs (
    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    depth REAL NOT NULL,
    nst REAL NOT NULL,
    gap REAL NOT NULL,
    rms REAL NOT NULL,
    predicted_mag REAL NOT NULL,
    risk_level TEXT NOT NULL,
    model_version TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS model_checkpoints (
    checkpoint_id INTEGER PRIMARY KEY AUTOINCREMENT,
    model_version TEXT NOT NULL,
    sample_count INTEGER NOT NULL,
    max_iter INTEGER NOT NULL,
    r2_score REAL NOT NULL,
    mae REAL NOT NULL,
    rmse REAL NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_seismic_region ON seismic_events(region_id);
CREATE INDEX IF NOT EXISTS idx_seismic_coords ON seismic_events(latitude, longitude);
"""


def classify_region_id(lat: float, lon: float) -> int:
    """Классифицирует глобальные координаты по 4 макрорегионам Земли."""
    if lon >= 100.0 or lon <= -150.0:
        return 1  # Азиатско-Тихоокеанский пояс (Камчатка, Япония, Океания)
    if lon < -30.0:
        return 2  # Западное полушарие (Америка)
    if lat >= 0.0:
        return 3  # Евразия и Северная Атлантика
    return 4      # Южное полушарие (Африка, Индийский и Южный океаны)


def init_db(db_path: Path | str = DB_PATH, csv_path: Path | str = CSV_PATH) -> None:
    """Создаёт таблицы и импортирует реальный глобальный датасет USGS при первом запуске."""
    conn = get_connection(db_path)
    try:
        conn.executescript(SCHEMA_SQL)
        cur = conn.cursor()

        if cur.execute("SELECT COUNT(*) FROM regions").fetchone()[0] == 0:
            cur.executemany(
                "INSERT INTO regions (region_id, name, description) VALUES (?, ?, ?)",
                [
                    (1, "Азиатско-Тихоокеанский пояс", "Восточная Азия, Камчатка, Япония, Океания"),
                    (2, "Западное полушарие (Америка)", "Северная, Центральная и Южная Америка"),
                    (3, "Евразия и Северная Атлантика", "Европа, Центральная и Западная Азия, Сев. Африка"),
                    (4, "Южное полушарие", "Южная Атлантика, Индийский океан, Антарктика"),
                ],
            )

            df = pd.read_csv(csv_path)
            df = df.dropna(subset=["latitude", "longitude", "depth", "mag"]).copy()
            df["nst"] = df["nst"].fillna(df["nst"].median())
            df["gap"] = df["gap"].fillna(df["gap"].median())
            df["rms"] = df["rms"].fillna(df["rms"].median())
            df["magType"] = df["magType"].fillna("ml")
            df["place"] = df["place"].fillna("Unknown location")

            if _cy_classify_batch is not None:
                lats = np.ascontiguousarray(df["latitude"].to_numpy(dtype=np.float64))
                lons = np.ascontiguousarray(df["longitude"].to_numpy(dtype=np.float64))
                region_ids = _cy_classify_batch(lats, lons).tolist()
            else:
                region_ids = [
                    classify_region_id(float(la), float(lo))
                    for la, lo in zip(df["latitude"], df["longitude"])
                ]

            rows_to_insert = [
                (
                    str(r.id),
                    int(reg_id),
                    str(r.time),
                    float(r.latitude),
                    float(r.longitude),
                    float(r.depth),
                    float(r.mag),
                    str(r.magType),
                    float(r.nst),
                    float(r.gap),
                    float(r.rms),
                    str(r.place),
                )
                for reg_id, r in zip(region_ids, df.itertuples(index=False))
            ]
            cur.executemany(
                """
                INSERT OR IGNORE INTO seismic_events (
                    usgs_id, region_id, event_time, latitude, longitude,
                    depth, mag, mag_type, nst, gap, rms, place
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows_to_insert,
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
