"""Главный модуль веб-приложения FastAPI для GeoStream ML (NASA ISS + USGS + Kafka-поток)."""

from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import numpy as np
from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, StreamingResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from app.database import DB_PATH, fetch_all, fetch_one, get_connection, hash_password, init_db
from app.ml_model import GeoDataMLService
from app.queries import (
    build_and_execute_geo_query,
    get_recent_iss_telemetry,
    get_region_summary,
    get_user_prediction_history,
)
from app.stream_broker import KafkaLikeBroker, process_iss_tick, process_usgs_live_tick

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

ml_service = GeoDataMLService()
broker = KafkaLikeBroker()


class SeismicPredictRequest(BaseModel):
    """Схема запроса на ML-прогноз магнитуды по глобальным координатам."""

    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    depth: float = Field(..., ge=0.0, le=700.0)
    nst: float = Field(24.0, ge=1.0, le=500.0)
    gap: float = Field(95.0, ge=0.0, le=360.0)
    rms: float = Field(0.55, ge=0.0, le=10.0)
    user_id: int = 1


def create_app(db_path: Path | str = DB_PATH, enable_background_stream: bool = True) -> FastAPI:
    """Фабрика FastAPI-приложения с потоковым Producer/Consumer циклом."""

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        init_db(db_path=db_path)
        ml_service.load_or_train(db_path=db_path)

        rows = fetch_all("SELECT latitude, longitude, place FROM seismic_events", db_path=db_path)
        coords_cache = (
            np.ascontiguousarray([r["latitude"] for r in rows], dtype=np.float64),
            np.ascontiguousarray([r["longitude"] for r in rows], dtype=np.float64),
            [r["place"] for r in rows],
        )

        # Первый тик сразу при старте
        process_iss_tick(broker, db_path=db_path, coords_cache=coords_cache)

        stop_event = asyncio.Event()

        async def _producer_loop() -> None:
            tick_num = 0
            while not stop_event.is_set():
                await asyncio.sleep(4.0)
                if stop_event.is_set():
                    break
                await asyncio.to_thread(process_iss_tick, broker, db_path, coords_cache)
                tick_num += 1
                if tick_num % 15 == 0:
                    usgs_res = await asyncio.to_thread(process_usgs_live_tick, broker, db_path)
                    if usgs_res.get("inserted", 0) > 0:
                        await asyncio.to_thread(ml_service.retrain_incremental, db_path)

        bg_task = asyncio.create_task(_producer_loop()) if enable_background_stream else None
        try:
            yield
        finally:
            stop_event.set()
            if bg_task is not None:
                bg_task.cancel()

    app = FastAPI(
        title="GeoStream ML — Потоковая система реального времени (NASA ISS + USGS)",
        version="2.0.0",
        lifespan=lifespan,
    )
    app.state.db_path = db_path

    def get_current_user(request: Request) -> dict[str, Any] | None:
        user_id = request.cookies.get("session_user_id")
        if not user_id or not user_id.isdigit():
            return None
        return fetch_one(
            """
            SELECT u.user_id, u.username, u.full_name, u.email, r.role_name
            FROM users u
            JOIN roles r ON r.role_id = u.role_id
            WHERE u.user_id = ?
            """,
            (int(user_id),),
            db_path=app.state.db_path,
        )

    @app.get("/api/health")
    def api_health() -> dict[str, Any]:
        return {
            "status": "ok",
            "model_loaded": ml_service.model is not None,
            "sample_count": ml_service.metrics.get("sample_count", 0),
            "broker_offsets": broker.offsets,
        }

    @app.post("/api/stream/tick")
    def api_stream_tick() -> dict[str, Any]:
        """Принудительно публикует событие телеметрии МКС в топик брокера."""
        return process_iss_tick(broker, db_path=app.state.db_path)

    @app.post("/api/stream/usgs-tick")
    def api_stream_usgs_tick() -> dict[str, Any]:
        """Опрашивает живой часовой фид USGS и публикует новые события в топик seismic_alerts."""
        return process_usgs_live_tick(broker, db_path=app.state.db_path)

    @app.get("/api/stream/recent")
    def api_stream_recent(topic: str = "iss_telemetry", limit: int = 15) -> dict[str, Any]:
        return {
            "topic": topic,
            "offset": broker.offsets.get(topic, 0),
            "messages": broker.consume_recent(topic=topic, limit=limit),
        }

    @app.get("/api/stream/events")
    async def api_stream_sse():
        """Server-Sent Events (SSE) поток реального времени из брокера."""
        q = broker.subscribe()

        async def event_gen():
            try:
                for recent in broker.consume_recent("iss_telemetry", limit=3)[::-1]:
                    yield f"data: {json.dumps(recent, ensure_ascii=False)}\n\n"
                while True:
                    msg = await q.get()
                    data = {
                        "topic": msg.topic,
                        "partition": msg.partition,
                        "offset": msg.offset,
                        "key": msg.key,
                        "timestamp": msg.timestamp,
                        "payload": msg.payload,
                    }
                    yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
            finally:
                broker.unsubscribe(q)

        return StreamingResponse(event_gen(), media_type="text/event-stream")

    @app.post("/api/predict")
    def api_predict(payload: SeismicPredictRequest) -> dict[str, Any]:
        res = ml_service.predict(
            latitude=payload.latitude,
            longitude=payload.longitude,
            depth=payload.depth,
            nst=payload.nst,
            gap=payload.gap,
            rms=payload.rms,
        )
        conn = get_connection(app.state.db_path)
        try:
            conn.execute(
                """
                INSERT INTO prediction_logs (
                    user_id, latitude, longitude, depth, nst, gap, rms,
                    predicted_mag, risk_level, model_version
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.user_id,
                    payload.latitude,
                    payload.longitude,
                    payload.depth,
                    payload.nst,
                    payload.gap,
                    payload.rms,
                    res.predicted_mag,
                    res.risk_level,
                    res.model_version,
                ),
            )
            conn.commit()
        finally:
            conn.close()

        broker.produce(
            topic="seismic_alerts",
            key=f"ml-{payload.latitude:.2f},{payload.longitude:.2f}",
            payload={"predicted_mag": res.predicted_mag, "risk_level": res.risk_level},
        )
        return {
            "predicted_mag": res.predicted_mag,
            "risk_level": res.risk_level,
            "model_version": res.model_version,
        }

    @app.get("/api/geo-objects")
    def api_geo_objects(
        region_name: str | None = None,
        min_mag: float | None = None,
        max_depth: float | None = None,
        search_place: str | None = None,
    ) -> JSONResponse:
        sql, rows = build_and_execute_geo_query(
            region_name=region_name,
            min_mag=min_mag,
            max_depth=max_depth,
            search_place=search_place,
            db_path=app.state.db_path,
        )
        return JSONResponse({"sql": sql, "count": len(rows), "items": rows})

    @app.post("/api/ml/retrain")
    def api_ml_retrain() -> dict[str, Any]:
        """Инкрементальное дообучение ML-модели (warm_start=True) с сохранением чекпоинта."""
        metrics = ml_service.retrain_incremental(db_path=app.state.db_path)
        return {"status": "retrained", "metrics": metrics}

    @app.get("/api/analytics/summary")
    def api_analytics_summary() -> dict[str, Any]:
        return {
            "ml_metrics": ml_service.metrics,
            "regions": get_region_summary(db_path=app.state.db_path),
            "broker_offsets": broker.offsets,
        }

    @app.get("/api/map/events")
    def api_map_events(limit: int = 350) -> dict[str, Any]:
        """Возвращает глобальные сейсмособытия и текущую позицию МКС для интерактивной карты."""
        events = fetch_all(
            """
            SELECT event_id, latitude, longitude, depth, mag, place, event_time
            FROM seismic_events
            WHERE mag >= 3.0
            ORDER BY mag DESC, event_id DESC
            LIMIT ?
            """,
            (max(1, min(int(limit), 1000)),),
            db_path=app.state.db_path,
        )
        iss = broker.consume_recent("iss_telemetry", limit=1)
        iss_track = fetch_all(
            "SELECT latitude, longitude FROM iss_telemetry ORDER BY telemetry_id DESC LIMIT 40",
            db_path=app.state.db_path,
        )
        return {
            "events": events,
            "iss": iss[0]["payload"] if iss else None,
            "iss_track": [[r["latitude"], r["longitude"]] for r in reversed(iss_track)],
        }

    @app.get("/login", response_class=HTMLResponse)
    def login_page(request: Request):
        return templates.TemplateResponse(request, "login.html", {"error": None, "user": None})

    @app.post("/login")
    def login_submit(request: Request, username: str = Form(...), password: str = Form(...)):
        user = fetch_one(
            "SELECT user_id, password_hash FROM users WHERE username = ?",
            (username.strip(),),
            db_path=app.state.db_path,
        )
        if not user or user["password_hash"] != hash_password(password):
            return templates.TemplateResponse(
                request,
                "login.html",
                {"error": "Неверный логин или пароль", "user": None},
                status_code=401,
            )
        response = RedirectResponse(url="/", status_code=303)
        response.set_cookie(key="session_user_id", value=str(user["user_id"]), httponly=True)
        return response

    @app.get("/logout")
    def logout():
        response = RedirectResponse(url="/login", status_code=303)
        response.delete_cookie("session_user_id")
        return response

    @app.get("/", response_class=HTMLResponse)
    def home_page(request: Request):
        user = get_current_user(request)
        if not user:
            return RedirectResponse(url="/login", status_code=303)
        history = get_user_prediction_history(user["user_id"], db_path=app.state.db_path)
        stream_msgs = broker.consume_recent("iss_telemetry", limit=8)
        return templates.TemplateResponse(
            request,
            "index.html",
            {
                "user": user,
                "history": history,
                "last_prediction": None,
                "stream_msgs": stream_msgs,
                "broker_offsets": broker.offsets,
            },
        )

    @app.post("/predict-web", response_class=HTMLResponse)
    def predict_web(
        request: Request,
        latitude: float = Form(...),
        longitude: float = Form(...),
        depth: float = Form(...),
        nst: float = Form(24.0),
        gap: float = Form(95.0),
        rms: float = Form(0.55),
    ):
        user = get_current_user(request)
        if not user:
            return RedirectResponse(url="/login", status_code=303)

        res = ml_service.predict(latitude=latitude, longitude=longitude, depth=depth, nst=nst, gap=gap, rms=rms)
        conn = get_connection(app.state.db_path)
        try:
            conn.execute(
                """
                INSERT INTO prediction_logs (
                    user_id, latitude, longitude, depth, nst, gap, rms,
                    predicted_mag, risk_level, model_version
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (user["user_id"], latitude, longitude, depth, nst, gap, rms, res.predicted_mag, res.risk_level, res.model_version),
            )
            conn.commit()
        finally:
            conn.close()

        broker.produce(
            topic="seismic_alerts",
            key=f"web-{latitude:.2f},{longitude:.2f}",
            payload={"predicted_mag": res.predicted_mag, "risk_level": res.risk_level},
        )
        history = get_user_prediction_history(user["user_id"], db_path=app.state.db_path)
        stream_msgs = broker.consume_recent("iss_telemetry", limit=8)
        return templates.TemplateResponse(
            request,
            "index.html",
            {
                "user": user,
                "history": history,
                "last_prediction": res,
                "stream_msgs": stream_msgs,
                "broker_offsets": broker.offsets,
            },
        )

    @app.get("/admin", response_class=HTMLResponse)
    def admin_page(
        request: Request,
        region_name: str = "",
        min_mag: str = "",
        max_depth: str = "",
        search_place: str = "",
    ):
        user = get_current_user(request)
        if not user:
            return RedirectResponse(url="/login", status_code=303)
        if user["role_name"] not in ("admin", "analyst"):
            raise HTTPException(status_code=403, detail="Доступ только для аналитиков и администраторов")

        sql_text, rows = build_and_execute_geo_query(
            region_name=region_name or None,
            min_mag=float(min_mag) if min_mag.strip() else None,
            max_depth=float(max_depth) if max_depth.strip() else None,
            search_place=search_place or None,
            db_path=app.state.db_path,
        )
        regions = fetch_all("SELECT name FROM regions ORDER BY region_id", db_path=app.state.db_path)
        return templates.TemplateResponse(
            request,
            "admin.html",
            {
                "user": user,
                "rows": rows,
                "sql_text": sql_text,
                "regions": [r["name"] for r in regions],
                "filters": {
                    "region_name": region_name,
                    "min_mag": min_mag,
                    "max_depth": max_depth,
                    "search_place": search_place,
                },
            },
        )

    @app.get("/analytics", response_class=HTMLResponse)
    def analytics_page(request: Request):
        user = get_current_user(request)
        if not user:
            return RedirectResponse(url="/login", status_code=303)
        checkpoints = fetch_all(
            "SELECT * FROM model_checkpoints ORDER BY checkpoint_id DESC LIMIT 15",
            db_path=app.state.db_path,
        )
        return templates.TemplateResponse(
            request,
            "analytics.html",
            {
                "user": user,
                "ml_metrics": ml_service.metrics,
                "regions": get_region_summary(db_path=app.state.db_path),
                "iss_rows": get_recent_iss_telemetry(limit=10, db_path=app.state.db_path),
                "checkpoints": checkpoints,
            },
        )

    @app.post("/analytics/retrain")
    def analytics_retrain(request: Request):
        user = get_current_user(request)
        if not user:
            return RedirectResponse(url="/login", status_code=303)
        ml_service.retrain_incremental(db_path=app.state.db_path)
        return RedirectResponse(url="/analytics", status_code=303)

    return app


app = create_app()
