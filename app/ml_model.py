"""Модуль машинного обучения с инкрементальным дообучением (warm_start + L2 + clipping)."""

from __future__ import annotations

import math
import pickle
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split

from app.database import DB_PATH, fetch_all, get_connection

MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "geodata_ml.pkl"
BASE_VERSION = "v2"

FEATURE_COLS = ["latitude", "longitude", "depth", "nst", "gap", "rms"]


@dataclass
class SeismicPredictionResult:
    """Результат ML-прогноза магнитуды и уровня риска."""

    predicted_mag: float
    risk_level: str
    model_version: str


def classify_risk(mag: float) -> str:
    if mag >= 5.0:
        return "Критический (>= 5.0)"
    if mag >= 3.5:
        return "Повышенный (>= 3.5)"
    return "Умеренный (< 3.5)"


def clip_outliers(df: pd.DataFrame) -> pd.DataFrame:
    """Обрезка аномальных выбросов (аналог Gradient Clipping для стабильности обучения)."""
    cleaned = df.copy()
    cleaned["depth"] = cleaned["depth"].clip(0.0, 700.0)
    cleaned["nst"] = cleaned["nst"].clip(1.0, 500.0)
    cleaned["gap"] = cleaned["gap"].clip(0.0, 360.0)
    cleaned["rms"] = cleaned["rms"].clip(0.0, 5.0)
    cleaned["mag"] = cleaned["mag"].clip(-1.0, 9.5)
    return cleaned


class GeoDataMLService:
    """Сервис обучения, инкрементального дообучения (warm_start) и инференса."""

    def __init__(self, model_path: Path | str = MODEL_PATH) -> None:
        self.model_path = Path(model_path)
        self.model: HistGradientBoostingRegressor | None = None
        self.metrics: dict[str, Any] = {}
        self.revision: int = 0
        self._lock = threading.Lock()

    def _load_dataframe(self, db_path: Path | str = DB_PATH) -> pd.DataFrame:
        rows = fetch_all(
            "SELECT latitude, longitude, depth, nst, gap, rms, mag FROM seismic_events",
            db_path=db_path,
        )
        return clip_outliers(pd.DataFrame(rows))

    def _save_checkpoint(self, db_path: Path | str) -> None:
        conn = get_connection(db_path)
        try:
            conn.execute(
                """
                INSERT INTO model_checkpoints (model_version, sample_count, max_iter, r2_score, mae, rmse)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    self.metrics["model_version"],
                    self.metrics["sample_count"],
                    self.metrics["max_iter"],
                    self.metrics["r2_score"],
                    self.metrics["mae"],
                    self.metrics["rmse"],
                ),
            )
            conn.commit()
        finally:
            conn.close()

    def train(self, db_path: Path | str = DB_PATH) -> dict[str, Any]:
        """Первичное обучение модели с L2-регуляризацией (аналог Weight Decay) и warm_start."""
        df = self._load_dataframe(db_path=db_path)
        X = df[FEATURE_COLS]
        y = df["mag"]

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42
        )

        self.revision = 0
        self.model = HistGradientBoostingRegressor(
            max_iter=250,
            learning_rate=0.08,
            max_leaf_nodes=45,
            l2_regularization=1.0,
            warm_start=True,
            random_state=42,
        )
        self.model.fit(X_train, y_train)
        y_pred = np.clip(self.model.predict(X_test), -1.0, 9.5)

        mae = float(mean_absolute_error(y_test, y_pred))
        rmse = float(math.sqrt(mean_squared_error(y_test, y_pred)))
        r2 = float(r2_score(y_test, y_pred))

        self.model.fit(X, y)
        version = f"{BASE_VERSION}.{self.revision}-histgb-warm"
        self.metrics = {
            "sample_count": int(len(df)),
            "train_count": int(len(X_train)),
            "test_count": int(len(X_test)),
            "max_iter": int(self.model.max_iter),
            "r2_score": round(r2, 4),
            "mae": round(mae, 4),
            "rmse": round(rmse, 4),
            "model_version": version,
        }
        self._save_checkpoint(db_path=db_path)
        self.save()
        return self.metrics

    def retrain_incremental(self, db_path: Path | str = DB_PATH, step_trees: int = 25) -> dict[str, Any]:
        """Инкрементальное дообучение (warm_start=True): добавляет новые деревья поверх существующих."""
        with self._lock:
            if self.model is None:
                return self.train(db_path=db_path)

            df = self._load_dataframe(db_path=db_path)
            X = df[FEATURE_COLS]
            y = df["mag"]
            X_train, X_test, y_train, y_test = train_test_split(
                X, y, test_size=0.2, random_state=42
            )

            self.revision += 1
            self.model.set_params(warm_start=True, max_iter=int(self.model.max_iter) + step_trees)
            self.model.fit(X, y)

            # Оцениваем на отложенной выборке
            y_pred = np.clip(self.model.predict(X_test), -1.0, 9.5)
            mae = float(mean_absolute_error(y_test, y_pred))
            rmse = float(math.sqrt(mean_squared_error(y_test, y_pred)))
            r2 = float(r2_score(y_test, y_pred))

            version = f"{BASE_VERSION}.{self.revision}-histgb-warm"
            self.metrics = {
                "sample_count": int(len(df)),
                "train_count": int(len(X_train)),
                "test_count": int(len(X_test)),
                "max_iter": int(self.model.max_iter),
                "r2_score": round(r2, 4),
                "mae": round(mae, 4),
                "rmse": round(rmse, 4),
                "model_version": version,
            }
            self._save_checkpoint(db_path=db_path)
            self.save()
            return self.metrics

    def save(self) -> None:
        self.model_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.model_path, "wb") as f:
            pickle.dump({"model": self.model, "metrics": self.metrics, "revision": self.revision}, f)

    def load_or_train(self, db_path: Path | str = DB_PATH) -> None:
        if self.model_path.exists():
            with open(self.model_path, "rb") as f:
                payload = pickle.load(f)
            self.model = payload["model"]
            self.metrics = payload.get("metrics", {})
            self.revision = int(payload.get("revision", 0))
        else:
            self.train(db_path=db_path)

    def predict(
        self,
        latitude: float,
        longitude: float,
        depth: float,
        nst: float = 20.0,
        gap: float = 110.0,
        rms: float = 0.5,
    ) -> SeismicPredictionResult:
        if self.model is None:
            self.load_or_train()

        X_row = pd.DataFrame(
            [
                {
                    "latitude": latitude,
                    "longitude": longitude,
                    "depth": max(0.0, min(float(depth), 700.0)),
                    "nst": max(1.0, min(float(nst), 500.0)),
                    "gap": max(0.0, min(float(gap), 360.0)),
                    "rms": max(0.0, min(float(rms), 5.0)),
                }
            ]
        )
        mag = round(float(np.clip(self.model.predict(X_row)[0], -1.0, 9.5)), 2)
        version = self.metrics.get("model_version", f"{BASE_VERSION}.{self.revision}-histgb-warm")
        return SeismicPredictionResult(predicted_mag=mag, risk_level=classify_risk(mag), model_version=version)
