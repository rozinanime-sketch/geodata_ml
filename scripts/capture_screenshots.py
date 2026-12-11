"""Снятие реальных скриншотов веб-сайта и десктопного клиента GeoStream ML."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from app.main import create_app

ASSETS_DIR = ROOT_DIR / "docs" / "report_assets"
ASSETS_DIR.mkdir(parents=True, exist_ok=True)


def capture_web_screenshots() -> None:
    tmp_dir = Path("/tmp/geostream_web_shots")
    tmp_dir.mkdir(parents=True, exist_ok=True)

    app = create_app(enable_background_stream=False)
    with TestClient(app) as client:
        client.post("/login", data={"username": "admin", "password": "admin123"}, follow_redirects=False)
        client.post("/api/stream/tick")
        client.post(
            "/predict-web",
            data={"latitude": "53.0195", "longitude": "158.6503", "depth": "45.0", "nst": "35", "gap": "85", "rms": "0.65"},
        )

        pages = {
            "web_index.png": client.get("/").text,
            "web_admin.png": client.get("/admin?min_mag=4.5").text,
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
                    "--window-size=1280,840",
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
    from desktop_app import GeoStreamDesktopWindow

    qt_app = QApplication([])
    win = GeoStreamDesktopWindow(auto_login_admin=True)
    win._run_prediction()
    win.tabs.setCurrentIndex(1)  # Вкладка "Карта мира (Клик = ML)"
    win.show()
    qt_app.processEvents()

    out1 = ASSETS_DIR / "desktop_predict.png"
    win.grab().save(str(out1))
    print("Saved desktop screenshot:", out1)

    win.tabs.setCurrentIndex(3)  # Вкладка "Пространственный SQL"
    qt_app.processEvents()
    out2 = ASSETS_DIR / "desktop_sql.png"
    win.grab().save(str(out2))
    print("Saved desktop screenshot:", out2)
    win.close()


if __name__ == "__main__":
    capture_web_screenshots()
    capture_desktop_screenshots()
