"""Автоматические тесты для GeoStream ML (NASA ISS + USGS + Cython + Kafka-поток)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

from app.database import classify_region_id, init_db
from app.geo_fast import batch_haversine_km, classify_batch_fast
from app.main import create_app, ml_service
from app.queries import build_and_execute_geo_query, get_region_summary


def test_global_ml_stream_and_api(tmp_path: Path) -> None:
    db_file = tmp_path / "test_geostream.db"
    model_file = tmp_path / "test_geostream.pkl"

    init_db(db_file)
    ml_service.model_path = model_file
    metrics = ml_service.train(db_path=db_file)

    assert metrics["sample_count"] > 10000
    assert metrics["r2_score"] >= 0.85
    assert metrics["mae"] <= 0.35

    app = create_app(db_path=db_file, enable_background_stream=False)
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["broker_offsets"]["iss_telemetry"] >= 1

        tick = client.post("/api/stream/tick")
        assert tick.status_code == 200
        assert tick.json()["topic"] == "iss_telemetry"
        assert tick.json()["payload"]["nearest_event_km"] >= 0

        pred = client.post(
            "/api/predict",
            json={"latitude": 53.02, "longitude": 158.65, "depth": 45.0, "nst": 35, "gap": 85, "rms": 0.65},
        )
        assert pred.status_code == 200
        assert -1.0 <= pred.json()["predicted_mag"] <= 9.5

        geo = client.get("/api/geo-objects", params={"min_mag": 4.5})
        assert geo.status_code == 200
        assert geo.json()["count"] > 0

        mp = client.get("/api/map/events", params={"limit": 50})
        assert mp.status_code == 200
        assert len(mp.json()["events"]) == 50
        assert mp.json()["iss"] is not None

        retrain = client.post("/api/ml/retrain")
        assert retrain.status_code == 200
        assert retrain.json()["status"] == "retrained"
        assert retrain.json()["metrics"]["max_iter"] == 275
        assert retrain.json()["metrics"]["model_version"].startswith("v2.1")


def test_spatial_sql_and_cython() -> None:
    lats = np.array([53.02, 35.68, 48.85, -33.86], dtype=np.float64)
    lons = np.array([158.65, -100.0, 2.35, 18.42], dtype=np.float64)
    cy_regs = classify_batch_fast(lats, lons).tolist()
    py_regs = [classify_region_id(la, lo) for la, lo in zip(lats, lons)]
    assert cy_regs == py_regs

    dists = batch_haversine_km(lats, lons, 53.02, 158.65)
    assert dists[0] < 1e-6
    assert dists[2] > 7000.0


def test_region_summary_and_builder(tmp_path: Path) -> None:
    db_file = tmp_path / "test_sql.db"
    init_db(db_file)
    regs = get_region_summary(db_path=db_file)
    sql_text, rows = build_and_execute_geo_query(min_mag=5.0, limit=10, db_path=db_file)
    assert len(regs) == 4
    assert "s.mag >= ?" in sql_text
    assert len(rows) <= 10
    assert all(r["mag"] >= 5.0 for r in rows)
