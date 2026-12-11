# GeoStream ML — Потоковая геоинформационная система (NASA ISS + USGS + Kafka-поток + Cython)

Потоковая система реального времени на базе **FastAPI (SSE)**, **PyQt6**, **SQLite**, **Cython** (`nogil`, ускорение 5.4x) и **scikit-learn** (`HistGradientBoostingRegressor`, `R² = 0.9227`), работающая на глобальных данных **NASA ISS** и **10 738** реальных сейсмических событиях **USGS** по всему миру.

## Сборка Cython-расширения
```bash
cd /home/alex/Проекты/geodata_ml
.venv/bin/python3 setup.py build_ext --inplace
```

## Запуск веб-приложения (с живым SSE-потоком)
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
