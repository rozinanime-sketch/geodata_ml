"""Снятие реальных скриншотов веб-сайта и десктопного приложения GeoData ML."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

ASSETS_DIR = Path(__file__).resolve().parent / "report_assets"
ASSETS_DIR.mkdir(parents=True, exist_ok=True)


def capture_web_screenshots() -> None:
    tmp_dir = Path("/tmp/geodata_web_shots")
    tmp_dir.mkdir(parents=True, exist_ok=True)

    with TestClient(app) as client:
        client.post("/login", data={"username": "admin", "password": "admin123"}, follow_redirects=False)
        # Сделаем один прогноз для красивой таблицы истории
        client.post(
            "/predict-web",
            data={
                "latitude": "37.7749",
                "longitude": "-122.4194",
                "med_inc": "7.2",
                "house_age": "28",
                "ave_rooms": "6.1",
                "ave_bedrms": "1.1",
                "population": "1150",
                "ave_occup": "2.6",
            },
        )

        pages = {
            "web_index.png": client.get("/").text,
            "web_admin.png": client.get("/admin?min_lat=37.0&min_income=6.0").text,
        }

        for png_name, html_text in pages.items():
            html_file = tmp_dir / png_name.replace(".png", ".html")
            html_file.write_text(html_text, encoding="utf-8")
            out_png = ASSETS_DIR / png_name
            subprocess.run(
                [
                    "firefox",
                    "--headless",
                    f"--screenshot={out_png}",
                    "--window-size=1280,820",
                    f"file://{html_file}",
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            print("Saved web screenshot:", out_png)


def capture_desktop_screenshots() -> None:
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PyQt6.QtWidgets import QApplication
    from desktop_app import GeoDataDesktopWindow

    qt_app = QApplication([])
    win = GeoDataDesktopWindow(auto_login_admin=True)
    win._run_prediction()
    win.show()
    qt_app.processEvents()

    out1 = ASSETS_DIR / "desktop_predict.png"
    win.grab().save(str(out1))
    print("Saved desktop screenshot:", out1)

    win.tabs.setCurrentIndex(2)
    qt_app.processEvents()
    out2 = ASSETS_DIR / "desktop_sql.png"
    win.grab().save(str(out2))
    print("Saved desktop screenshot:", out2)
    win.close()


if __name__ == "__main__":
    capture_web_screenshots()
    capture_desktop_screenshots()
