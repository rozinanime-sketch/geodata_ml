"""Главный модуль веб-приложения FastAPI для GeoData ML."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from app.database import DB_PATH, fetch_all, fetch_one, get_connection, hash_password, init_db
from app.ml_model import GeoDataMLService
from app.queries import (
    build_and_execute_geo_query,
    get_map_sample,
    get_region_summary,
    get_user_prediction_history,
)

BASE_DIR = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
ASSETS_DIR = BASE_DIR / "report_assets"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

ml_service = GeoDataMLService()


class GeoPredictRequest(BaseModel):
    """Схема запроса на ML-прогноз стоимости объекта по геоданным."""

    latitude: float = Field(..., ge=32.0, le=42.5)
    longitude: float = Field(..., ge=-125.0, le=-114.0)
    med_inc: float = Field(..., gt=0.0, le=20.0)
    house_age: float = Field(..., ge=1.0, le=100.0)
    ave_rooms: float = Field(..., gt=0.5, le=50.0)
    ave_bedrms: float = Field(1.1, gt=0.2, le=20.0)
    population: float = Field(1200.0, ge=1.0, le=50000.0)
    ave_occup: float = Field(2.8, gt=0.5, le=50.0)
    user_id: int = 1


def create_app(db_path: Path | str = DB_PATH) -> FastAPI:
    """Фабрика FastAPI-приложения."""

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        init_db(db_path=db_path)
        ml_service.load_or_train(db_path=db_path)
        yield

    app = FastAPI(
        title="GeoData ML — Интеллектуальная геоинформационная система",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.state.db_path = db_path
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    app.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")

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
        }

    @app.post("/api/predict")
    def api_predict(payload: GeoPredictRequest) -> dict[str, Any]:
        res = ml_service.predict(
            latitude=payload.latitude,
            longitude=payload.longitude,
            med_inc=payload.med_inc,
            house_age=payload.house_age,
            ave_rooms=payload.ave_rooms,
            ave_bedrms=payload.ave_bedrms,
            population=payload.population,
            ave_occup=payload.ave_occup,
        )
        conn = get_connection(app.state.db_path)
        try:
            conn.execute(
                """
                INSERT INTO prediction_logs (
                    user_id, latitude, longitude, med_inc, house_age,
                    ave_rooms, ave_bedrms, population, ave_occup, predicted_val, model_version
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.user_id,
                    payload.latitude,
                    payload.longitude,
                    payload.med_inc,
                    payload.house_age,
                    payload.ave_rooms,
                    payload.ave_bedrms,
                    payload.population,
                    payload.ave_occup,
                    res.predicted_val,
                    res.model_version,
                ),
            )
            conn.commit()
        finally:
            conn.close()

        return {
            "predicted_val": res.predicted_val,
            "predicted_usd": res.predicted_usd,
            "model_version": res.model_version,
        }

    @app.get("/api/geo-objects")
    def api_geo_objects(
        region_name: str | None = None,
        min_lat: float | None = None,
        max_lat: float | None = None,
        min_income: float | None = None,
    ) -> JSONResponse:
        sql, rows = build_and_execute_geo_query(
            region_name=region_name,
            min_lat=min_lat,
            max_lat=max_lat,
            min_income=min_income,
            db_path=app.state.db_path,
        )
        return JSONResponse({"sql": sql, "count": len(rows), "items": rows})

    @app.get("/api/analytics/summary")
    def api_analytics_summary() -> dict[str, Any]:
        return {
            "ml_metrics": ml_service.metrics,
            "regions": get_region_summary(db_path=app.state.db_path),
            "map_points_count": len(get_map_sample(db_path=app.state.db_path)),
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
        return templates.TemplateResponse(
            request,
            "index.html",
            {"user": user, "history": history, "last_prediction": None},
        )

    @app.post("/predict-web", response_class=HTMLResponse)
    def predict_web(
        request: Request,
        latitude: float = Form(...),
        longitude: float = Form(...),
        med_inc: float = Form(...),
        house_age: float = Form(...),
        ave_rooms: float = Form(...),
        ave_bedrms: float = Form(1.1),
        population: float = Form(1200.0),
        ave_occup: float = Form(2.8),
    ):
        user = get_current_user(request)
        if not user:
            return RedirectResponse(url="/login", status_code=303)

        res = ml_service.predict(
            latitude=latitude,
            longitude=longitude,
            med_inc=med_inc,
            house_age=house_age,
            ave_rooms=ave_rooms,
            ave_bedrms=ave_bedrms,
            population=population,
            ave_occup=ave_occup,
        )
        conn = get_connection(app.state.db_path)
        try:
            conn.execute(
                """
                INSERT INTO prediction_logs (
                    user_id, latitude, longitude, med_inc, house_age,
                    ave_rooms, ave_bedrms, population, ave_occup, predicted_val, model_version
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user["user_id"],
                    latitude,
                    longitude,
                    med_inc,
                    house_age,
                    ave_rooms,
                    ave_bedrms,
                    population,
                    ave_occup,
                    res.predicted_val,
                    res.model_version,
                ),
            )
            conn.commit()
        finally:
            conn.close()

        history = get_user_prediction_history(user["user_id"], db_path=app.state.db_path)
        return templates.TemplateResponse(
            request,
            "index.html",
            {"user": user, "history": history, "last_prediction": res},
        )

    @app.get("/admin", response_class=HTMLResponse)
    def admin_page(
        request: Request,
        region_name: str = "",
        min_lat: str = "",
        max_lat: str = "",
        min_income: str = "",
    ):
        user = get_current_user(request)
        if not user:
            return RedirectResponse(url="/login", status_code=303)
        if user["role_name"] not in ("admin", "analyst"):
            raise HTTPException(status_code=403, detail="Доступ только для аналитиков и администраторов")

        sql_text, rows = build_and_execute_geo_query(
            region_name=region_name or None,
            min_lat=float(min_lat) if min_lat.strip() else None,
            max_lat=float(max_lat) if max_lat.strip() else None,
            min_income=float(min_income) if min_income.strip() else None,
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
                    "min_lat": min_lat,
                    "max_lat": max_lat,
                    "min_income": min_income,
                },
            },
        )

    @app.get("/analytics", response_class=HTMLResponse)
    def analytics_page(request: Request):
        user = get_current_user(request)
        if not user:
            return RedirectResponse(url="/login", status_code=303)
        return templates.TemplateResponse(
            request,
            "analytics.html",
            {
                "user": user,
                "ml_metrics": ml_service.metrics,
                "regions": get_region_summary(db_path=app.state.db_path),
            },
        )

    return app


app = create_app()
