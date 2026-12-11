"""Генерация диаграмм и глобальной карты геособытий для отчёта GeoStream ML."""

from __future__ import annotations

import sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from app.database import fetch_all
from app.queries import get_region_summary

ASSETS_DIR = ROOT_DIR / "docs" / "report_assets"
ASSETS_DIR.mkdir(parents=True, exist_ok=True)


def draw_box(ax, x, y, w, h, text, facecolor="#eef4fa", edgecolor="#0f2942", fontsize=9.5, bold=False):
    rect = patches.FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.02,rounding_size=0.02",
        facecolor=facecolor, edgecolor=edgecolor, linewidth=1.5
    )
    ax.add_patch(rect)
    ax.text(
        x + w / 2, y + h / 2, text,
        ha="center", va="center", fontsize=fontsize,
        fontweight="bold" if bold else "normal", color="#111827", wrap=True
    )


def draw_arrow(ax, x1, y1, x2, y2, label=""):
    ax.annotate(
        "", xy=(x2, y2), xytext=(x1, y1),
        arrowprops=dict(arrowstyle="->", color="#334155", lw=1.6)
    )
    if label:
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        ax.text(mx, my + 0.025, label, ha="center", va="bottom", fontsize=8, color="#334155")


def make_as_is():
    fig, ax = plt.subplots(figsize=(9, 4.2), dpi=200)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    draw_box(ax, 0.03, 0.55, 0.19, 0.24, "Архивные выгрузки\nCSV / JSON\n(разрозненно)", "#fef3c7", "#92400e", bold=True)
    draw_box(ax, 0.29, 0.55, 0.20, 0.24, "Ручной поиск\nпо координатам\nбез стриминга", "#fee2e2", "#991b1b", bold=True)
    draw_box(ax, 0.56, 0.55, 0.19, 0.24, "Отсутствие\nрасчёта дистанций\nот орбиты МКС", "#f3f4f6", "#374151")
    draw_box(ax, 0.81, 0.55, 0.16, 0.24, "Запоздалые\nотчёты\nмониторинга", "#e0f2fe", "#075985", bold=True)
    draw_box(ax, 0.24, 0.12, 0.52, 0.22, "Проблемы «as-is»: нет потоковой обработки событий,\nнизкая скорость Python-циклов, нет ML-прогноза магнитуды", "#fff1f2", "#be123c", fontsize=9)

    draw_arrow(ax, 0.22, 0.67, 0.29, 0.67, "загрузка")
    draw_arrow(ax, 0.49, 0.67, 0.56, 0.67, "анализ")
    draw_arrow(ax, 0.75, 0.67, 0.81, 0.67, "вывод")

    plt.tight_layout()
    plt.savefig(ASSETS_DIR / "fig1_as_is.png", dpi=200)
    plt.close(fig)


def make_to_be():
    fig, ax = plt.subplots(figsize=(9.2, 4.4), dpi=200)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    draw_box(ax, 0.03, 0.62, 0.19, 0.24, "NASA ISS + USGS\n(Живой поток\nтелеметрии)", "#e0f2fe", "#0369a1", bold=True)
    draw_box(ax, 0.28, 0.62, 0.22, 0.24, "Kafka-брокер\n(Topic / Offset /\nProducer-Consumer)", "#dbeafe", "#1e40af", bold=True)
    draw_box(ax, 0.56, 0.62, 0.19, 0.24, "Cython + ML\n(geo_fast.so +\nHistGB R²=0.92)", "#dcfce7", "#15803d", bold=True)
    draw_box(ax, 0.80, 0.62, 0.17, 0.24, "SSE-стрим (Web)\n+ PyQt6 Десктоп\n+ SQLite", "#f3e8ff", "#6b21a8", bold=True)
    draw_box(ax, 0.24, 0.14, 0.52, 0.26, "Результат «to-be»: потоковый мониторинг в реальном времени,\nускорение Cython в 5.4 раза, ML-оценка риска по координатам", "#f0fdf4", "#15803d", fontsize=9)

    draw_arrow(ax, 0.22, 0.74, 0.28, 0.74, "events")
    draw_arrow(ax, 0.50, 0.74, 0.56, 0.74, "consume")
    draw_arrow(ax, 0.75, 0.74, 0.80, 0.74, "SSE/SQL")

    plt.tight_layout()
    plt.savefig(ASSETS_DIR / "fig2_to_be.png", dpi=200)
    plt.close(fig)


def make_er_diagram():
    fig, ax = plt.subplots(figsize=(9.5, 5.6), dpi=200)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    tables = [
        (0.03, 0.66, 0.23, 0.26, "roles\n----------------\nPK role_id\nrole_name\ndescription"),
        (0.34, 0.62, 0.25, 0.32, "users\n----------------\nPK user_id\nusername, full_name\nemail, password_hash\nFK role_id"),
        (0.03, 0.14, 0.25, 0.30, "regions\n----------------\nPK region_id\nname\ndescription"),
        (0.34, 0.08, 0.29, 0.44, "seismic_events (10 738)\n----------------\nPK event_id\nusgs_id\nFK region_id\nlatitude, longitude\ndepth, mag, nst, gap, rms\nplace, event_time"),
        (0.70, 0.56, 0.27, 0.38, "prediction_logs\n----------------\nPK log_id\nFK user_id\nlatitude, longitude\ndepth\npredicted_mag\nrisk_level"),
        (0.70, 0.12, 0.27, 0.34, "iss_telemetry\n----------------\nPK telemetry_id\nlatitude, longitude\naltitude, velocity\nvisibility\nnearest_event_km"),
    ]
    for x, y, w, h, txt in tables:
        draw_box(ax, x, y, w, h, txt, "#f8fafc", "#0f2942", fontsize=8)

    draw_arrow(ax, 0.26, 0.78, 0.34, 0.78, "1:N")
    draw_arrow(ax, 0.28, 0.28, 0.34, 0.28, "1:N")
    draw_arrow(ax, 0.59, 0.76, 0.70, 0.76, "1:N")

    plt.tight_layout()
    plt.savefig(ASSETS_DIR / "fig3_er_diagram.png", dpi=200)
    plt.close(fig)


def make_architecture():
    fig, ax = plt.subplots(figsize=(9.2, 4.4), dpi=200)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    draw_box(ax, 0.03, 0.58, 0.21, 0.28, "Веб-клиент\n(FastAPI + SSE)\nЖивой поток МКС", "#e0f2fe", "#0369a1", bold=True)
    draw_box(ax, 0.03, 0.14, 0.21, 0.28, "Десктоп (PyQt6)\nТаймер потока +\nSQL-конструктор", "#dcfce7", "#15803d", bold=True)
    draw_box(ax, 0.32, 0.36, 0.25, 0.32, "Kafka-брокер\napp/stream_broker.py\nTopics: iss_telemetry,\nseismic_alerts", "#dbeafe", "#1e40af", bold=True)
    draw_box(ax, 0.65, 0.58, 0.31, 0.28, "Cython + ML\napp/geo_fast.so (5.4x)\nHistGradientBoosting (R²=0.92)", "#dcfce7", "#15803d", bold=True)
    draw_box(ax, 0.65, 0.14, 0.31, 0.28, "БД SQLite (geodata.db)\n10 738 глобальных событий\n+ iss_telemetry", "#f3e8ff", "#6b21a8", bold=True)

    draw_arrow(ax, 0.24, 0.72, 0.32, 0.56, "SSE")
    draw_arrow(ax, 0.24, 0.28, 0.32, 0.46, "Python")
    draw_arrow(ax, 0.57, 0.58, 0.65, 0.70, "Cython")
    draw_arrow(ax, 0.57, 0.42, 0.65, 0.28, "SQL")

    plt.tight_layout()
    plt.savefig(ASSETS_DIR / "fig4_architecture.png", dpi=200)
    plt.close(fig)


def make_global_map():
    rows = fetch_all("SELECT latitude, longitude, mag FROM seismic_events")
    df = pd.DataFrame(rows)
    regs = get_region_summary()

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.2, 4.2), dpi=200)
    sc = ax1.scatter(
        df["longitude"], df["latitude"],
        c=df["mag"], cmap="plasma", s=3, alpha=0.55
    )
    cbar = plt.colorbar(sc, ax=ax1)
    cbar.set_label("Магнитуда", fontsize=8)
    ax1.set_title("Глобальная карта 10 738 событий USGS", fontsize=10, fontweight="bold")
    ax1.set_xlabel("Долгота (-180..180)")
    ax1.set_ylabel("Широта (-90..90)")
    ax1.set_xlim(-180, 180)
    ax1.set_ylim(-90, 90)
    ax1.grid(True, linestyle="--", alpha=0.35)

    names = [r["region_name"].split("(")[0].strip().replace(" ", "\n", 1) for r in regs]
    counts = [r["event_count"] for r in regs]
    ax2.bar(names, counts, color="#0f2942", width=0.55)
    ax2.set_title("События по макрорегионам Земли", fontsize=10, fontweight="bold")
    ax2.set_ylabel("Количество событий")
    ax2.tick_params(axis="x", labelsize=8)
    ax2.grid(axis="y", linestyle="--", alpha=0.4)

    plt.tight_layout()
    plt.savefig(ASSETS_DIR / "fig5_geomap.png", dpi=200)
    plt.close(fig)


if __name__ == "__main__":
    make_as_is()
    make_to_be()
    make_er_diagram()
    make_architecture()
    make_global_map()
    print("Generated 5 global figures in", ASSETS_DIR)
