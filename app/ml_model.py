"""Модуль машинного обучения для прогнозирования магнитуды сейсмических событий по глобальным геоданным."""

from __future__ import annotations

import math
import pickle
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split

from app.database import DB_PATH, fetch_all

MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "geodata_ml.pkl"
MODEL_VERSION = "v2.0-histgb-nasa-usgs"

FEATURE_COLS = ["latitude", "longitude", "depth", "nst", "gap", "rms"]


@dataclass
class SeismicPredictionResult:
    """Результат ML-прогноза магнитуды и уровня риска."""

    predicted_mag: float
    risk_level: str
    model_version: str = MODEL_VERSION


def classify_risk(mag: float) -> str:
    if mag >= 5.0:
        return "Критический (>= 5.0)"
    if mag >= 3.5:
        return "Повышенный (>= 3.5)"
    return "Умеренный (< 3.5)"


class GeoDataMLService:
    """Сервис обучения и инференса модели HistGradientBoostingRegressor на глобальных данных USGS."""

    def __init__(self, model_path: Path | str = MODEL_PATH) -> None:
        self.model_path = Path(model_path)
        self.model: HistGradientBoostingRegressor | None = None
        self.metrics: dict[str, Any] = {}

    def _load_dataframe(self, db_path: Path | str = DB_PATH) -> pd.DataFrame:
        rows = fetch_all(
            "SELECT latitude, longitude, depth, nst, gap, rms, mag FROM seismic_events",
            db_path=db_path,
        )
        return pd.DataFrame(rows)

    def train(self, db_path: Path | str = DB_PATH) -> dict[str, Any]:
        """Обучает модель градиентного бустинга на глобальных сейсмоданных и сохраняет её."""
        df = self._load_dataframe(db_path=db_path)
        X = df[FEATURE_COLS]
        y = df["mag"]

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42
        )

        self.model = HistGradientBoostingRegressor(
            max_iter=250,
            learning_rate=0.08,
            max_leaf_nodes=45,
            random_state=42,
        )
        self.model.fit(X_train, y_train)
        y_pred = np.clip(self.model.predict(X_test), -1.0, 9.5)

        mae = float(mean_absolute_error(y_test, y_pred))
        rmse = float(math.sqrt(mean_squared_error(y_test, y_pred)))
        r2 = float(r2_score(y_test, y_pred))

        self.model.fit(X, y)

        self.metrics = {
            "sample_count": int(len(df)),
            "train_count": int(len(X_train)),
            "test_count": int(len(X_test)),
            "r2_score": round(r2, 4),
            "mae": round(mae, 4),
            "rmse": round(rmse, 4),
            "model_version": MODEL_VERSION,
        }
        self.save()
        return self.metrics

    def save(self) -> None:
        self.model_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.model_path, "wb") as f:
            pickle.dump({"model": self.model, "metrics": self.metrics}, f)

    def load_or_train(self, db_path: Path | str = DB_PATH) -> None:
        if self.model_path.exists():
            with open(self.model_path, "rb") as f:
                payload = pickle.load(f)
            self.model = payload["model"]
            self.metrics = payload.get("metrics", {})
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
                    "depth": depth,
                    "nst": nst,
                    "gap": gap,
                    "rms": rms,
                }
            ]
        )
        mag = round(float(np.clip(self.model.predict(X_row)[0], -1.0, 9.5)), 2)
        return SeismicPredictionResult(predicted_mag=mag, risk_level=classify_risk(mag))
