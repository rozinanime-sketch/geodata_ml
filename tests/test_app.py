"""Автоматические тесты для GeoData ML."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.database import init_db
from app.main import create_app, ml_service
from app.queries import build_and_execute_geo_query, get_region_summary


def test_geodata_ml_and_api_end_to_end(tmp_path: Path) -> None:
    db_file = tmp_path / "test_geodata.db"
    model_file = tmp_path / "test_geodata.pkl"

    init_db(db_file)
    ml_service.model_path = model_file
    metrics = ml_service.train(db_path=db_file)

    assert metrics["sample_count"] == 20640
    assert metrics["r2_score"] >= 0.80
    assert metrics["mae"] <= 0.40

    app = create_app(db_path=db_file)
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["sample_count"] == 20640

        pred = client.post(
            "/api/predict",
            json={
                "latitude": 37.7749,
                "longitude": -122.4194,
                "med_inc": 7.5,
                "house_age": 28,
                "ave_rooms": 6.0,
                "ave_bedrms": 1.1,
                "population": 1100,
                "ave_occup": 2.6,
            },
        )
        assert pred.status_code == 200
        data = pred.json()
        assert data["predicted_usd"] > 100000

        geo = client.get("/api/geo-objects", params={"min_lat": 37.0, "min_income": 6.0})
        assert geo.status_code == 200
        assert geo.json()["count"] > 0


def test_spatial_sql_queries(tmp_path: Path) -> None:
    db_file = tmp_path / "test_geo_sql.db"
    init_db(db_file)

    regions = get_region_summary(db_path=db_file)
    sql_text, rows = build_and_execute_geo_query(min_lat=37.5, max_lat=38.0, limit=15, db_path=db_file)

    assert len(regions) == 4
    assert "g.latitude >= ?" in sql_text
    assert len(rows) <= 15
    assert all(37.5 <= r["latitude"] <= 38.0 for r in rows)


def test_cython_geo_fast() -> None:
    import numpy as np
    from app.database import classify_region_id
    from app.geo_fast import batch_haversine_km, classify_batch_fast

    lats = np.array([37.7749, 35.5, 34.05, 32.7157], dtype=np.float64)
    lons = np.array([-122.4194, -120.5, -118.24, -117.16], dtype=np.float64)
    cy_regs = classify_batch_fast(lats, lons).tolist()
    py_regs = [classify_region_id(la, lo) for la, lo in zip(lats, lons)]
    assert cy_regs == py_regs

    dists = batch_haversine_km(lats, lons, 37.7749, -122.4194)
    assert dists[0] < 1e-6
    assert dists[3] > 700.0

