"""Потоковый брокер событий реального времени (Kafka-подобная архитектура: Topic / Partition / Offset)."""

from __future__ import annotations

import asyncio
import json
import time
from collections import deque
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
import numpy as np

from app.database import DB_PATH, fetch_all, get_connection

try:
    from app.geo_fast import batch_haversine_km
except ImportError:
    batch_haversine_km = None

ISS_API_URL = "https://api.wheretheiss.at/v1/satellites/25544"


@dataclass
class StreamMessage:
    """Сообщение в топике потокового брокера."""

    topic: str
    partition: int
    offset: int
    key: str
    timestamp: str
    payload: dict[str, Any]


class KafkaLikeBroker:
    """Асинхронный потоковый брокер с топиками, партициями, offset-ами и подписчиками."""

    def __init__(self, maxlen: int = 200) -> None:
        self.topics: dict[str, deque[StreamMessage]] = {
            "iss_telemetry": deque(maxlen=maxlen),
            "seismic_alerts": deque(maxlen=maxlen),
        }
        self.offsets: dict[str, int] = {"iss_telemetry": 0, "seismic_alerts": 0}
        self.subscribers: list[asyncio.Queue[StreamMessage]] = []

    def produce(self, topic: str, key: str, payload: dict[str, Any], partition: int = 0) -> StreamMessage:
        if topic not in self.topics:
            self.topics[topic] = deque(maxlen=200)
            self.offsets[topic] = 0
        offset = self.offsets[topic]
        self.offsets[topic] += 1
        msg = StreamMessage(
            topic=topic,
            partition=partition,
            offset=offset,
            key=key,
            timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            payload=payload,
        )
        self.topics[topic].append(msg)
        for q in list(self.subscribers):
            if q.full():
                try:
                    q.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            q.put_nowait(msg)
        return msg

    def consume_recent(self, topic: str, limit: int = 15) -> list[dict[str, Any]]:
        buf = list(self.topics.get(topic, []))[-limit:]
        return [asdict(m) for m in reversed(buf)]

    def subscribe(self) -> asyncio.Queue[StreamMessage]:
        q: asyncio.Queue[StreamMessage] = asyncio.Queue(maxsize=50)
        self.subscribers.append(q)
        return q

    def unsubscribe(self, q: asyncio.Queue[StreamMessage]) -> None:
        if q in self.subscribers:
            self.subscribers.remove(q)


def fetch_iss_telemetry_sync() -> dict[str, Any]:
    """Запрашивает живую орбитальную телеметрию МКС (NASA/ISS) или формирует резервный шаг орбиты."""
    try:
        with httpx.Client(timeout=4.0) as client:
            resp = client.get(ISS_API_URL)
            resp.raise_for_status()
            d = resp.json()
            return {
                "latitude": round(float(d["latitude"]), 4),
                "longitude": round(float(d["longitude"]), 4),
                "altitude": round(float(d["altitude"]), 2),
                "velocity": round(float(d["velocity"]), 2),
                "visibility": str(d.get("visibility", "daylight")),
                "source": "live-iss-api",
            }
    except Exception:
        # Детерминированное орбитальное смещение при недоступности сети
        t = time.time()
        lat = round(51.6 * float(np.sin(t * 0.02)), 4)
        lon = round(((t * 1.5) % 360.0) - 180.0, 4)
        return {
            "latitude": lat,
            "longitude": lon,
            "altitude": 421.5,
            "velocity": 27580.0,
            "visibility": "daylight" if lat >= 0 else "eclipsed",
            "source": "orbital-fallback",
        }


def process_iss_tick(
    broker: KafkaLikeBroker,
    db_path: Path | str = DB_PATH,
    coords_cache: tuple[np.ndarray, np.ndarray, list[str]] | None = None,
) -> dict[str, Any]:
    """Producer + Consumer шаг: получает телеметрию МКС, через Cython ищет ближайшее событие и пишет в брокер."""
    iss = fetch_iss_telemetry_sync()
    if coords_cache is None:
        rows = fetch_all("SELECT latitude, longitude, place FROM seismic_events", db_path=db_path)
        lats = np.ascontiguousarray([r["latitude"] for r in rows], dtype=np.float64)
        lons = np.ascontiguousarray([r["longitude"] for r in rows], dtype=np.float64)
        places = [r["place"] for r in rows]
    else:
        lats, lons, places = coords_cache

    nearest_km = 0.0
    nearest_place = "Нет данных"
    if len(lats) > 0 and batch_haversine_km is not None:
        dists = batch_haversine_km(lats, lons, iss["latitude"], iss["longitude"])
        idx = int(np.argmin(dists))
        nearest_km = round(float(dists[idx]), 2)
        nearest_place = places[idx]

    iss["nearest_event_km"] = nearest_km
    iss["nearest_place"] = nearest_place

    conn = get_connection(db_path)
    try:
        conn.execute(
            """
            INSERT INTO iss_telemetry (latitude, longitude, altitude, velocity, visibility, nearest_event_km)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (iss["latitude"], iss["longitude"], iss["altitude"], iss["velocity"], iss["visibility"], nearest_km),
        )
        conn.commit()
    finally:
        conn.close()

    msg = broker.produce(topic="iss_telemetry", key="iss-25544", payload=iss, partition=0)
    return asdict(msg)
