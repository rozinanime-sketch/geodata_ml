# GeoData ML — Пространственный анализ и ML-прогнозирование на реальных геоданных

Информационная система на базе **FastAPI**, **PyQt6**, **SQLite** и **scikit-learn** (`HistGradientBoostingRegressor`), обученная на **20 640** реальных геопривязанных объектах (California Housing).

## Запуск веб-приложения
```bash
cd /home/alex/Проекты/geodata_ml
.venv/bin/python3 -m uvicorn app.main:app --reload --port 8000
```

## Запуск десктопного клиента (PyQt6)
```bash
cd /home/alex/Проекты/geodata_ml
.venv/bin/python3 desktop_app.py
```

Учётные записи: `admin / admin123`, `analyst1 / analyst123`, `viewer1 / viewer123`.

## Автотесты
```bash
cd /home/alex/Проекты/geodata_ml
.venv/bin/python3 -m pytest -v
```
