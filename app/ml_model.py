"""Модуль машинного обучения для пространственного прогнозирования стоимости объектов по геоданным."""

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
MODEL_VERSION = "v1.0-histgb-geodata"

FEATURE_COLS = [
    "med_inc",
    "house_age",
    "ave_rooms",
    "ave_bedrms",
    "population",
    "ave_occup",
    "latitude",
    "longitude",
]


@dataclass
class GeoPredictionResult:
    """Результат ML-прогноза по координатам и параметрам объекта."""

    predicted_val: float
    predicted_usd: int
    model_version: str = MODEL_VERSION


class GeoDataMLService:
    """Сервис обучения и инференса модели HistGradientBoostingRegressor по геоданным."""

    def __init__(self, model_path: Path | str = MODEL_PATH) -> None:
        self.model_path = Path(model_path)
        self.model: HistGradientBoostingRegressor | None = None
        self.metrics: dict[str, Any] = {}

    def _load_dataframe(self, db_path: Path | str = DB_PATH) -> pd.DataFrame:
        rows = fetch_all(
            """
            SELECT med_inc, house_age, ave_rooms, ave_bedrms,
                   population, ave_occup, latitude, longitude, med_house_val
            FROM geo_objects
            """,
            db_path=db_path,
        )
        return pd.DataFrame(rows)

    def train(self, db_path: Path | str = DB_PATH) -> dict[str, Any]:
        """Обучает модель градиентного бустинга на 20 640 геообъектах и сохраняет её."""
        df = self._load_dataframe(db_path=db_path)
        X = df[FEATURE_COLS]
        y = df["med_house_val"]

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
        y_pred = np.clip(self.model.predict(X_test), 0.15, 5.5)

        mae = float(mean_absolute_error(y_test, y_pred))
        rmse = float(math.sqrt(mean_squared_error(y_test, y_pred)))
        r2 = float(r2_score(y_test, y_pred))

        # Дообучаем на полной выборке для продакшн-инференса
        self.model.fit(X, y)

        self.metrics = {
            "sample_count": int(len(df)),
            "train_count": int(len(X_train)),
            "test_count": int(len(X_test)),
            "r2_score": round(r2, 4),
            "mae": round(mae, 4),
            "rmse": round(rmse, 4),
            "mae_usd": int(round(mae * 100_000)),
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
        med_inc: float,
        house_age: float,
        ave_rooms: float,
        ave_bedrms: float,
        population: float,
        ave_occup: float,
    ) -> GeoPredictionResult:
        if self.model is None:
            self.load_or_train()

        X_row = pd.DataFrame(
            [
                {
                    "med_inc": med_inc,
                    "house_age": house_age,
                    "ave_rooms": ave_rooms,
                    "ave_bedrms": ave_bedrms,
                    "population": population,
                    "ave_occup": ave_occup,
                    "latitude": latitude,
                    "longitude": longitude,
                }
            ]
        )
        val = float(np.clip(self.model.predict(X_row)[0], 0.15, 5.5))
        return GeoPredictionResult(
            predicted_val=round(val, 4),
            predicted_usd=int(round(val * 100_000)),
        )
