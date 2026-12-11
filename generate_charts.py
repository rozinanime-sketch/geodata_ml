"""Генерация диаграмм, пространственной карты геообъектов и графиков ML для отчёта."""

from __future__ import annotations

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import pandas as pd

from app.database import fetch_all
from app.queries import get_region_summary

ASSETS_DIR = Path(__file__).resolve().parent / "report_assets"
ASSETS_DIR.mkdir(parents=True, exist_ok=True)


def draw_box(ax, x, y, w, h, text, facecolor="#eef5f0", edgecolor="#14452f", fontsize=9.5, bold=False):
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

    draw_box(ax, 0.03, 0.55, 0.19, 0.24, "Разрозненные\nCSV / Excel\nфайлы геоданных", "#fef3c7", "#92400e", bold=True)
    draw_box(ax, 0.29, 0.55, 0.20, 0.24, "Ручная выборка\nпо координатам\nв таблицах", "#fee2e2", "#991b1b", bold=True)
    draw_box(ax, 0.56, 0.55, 0.19, 0.24, "Экспертная\nоценка стоимости\n(субъективно)", "#f3f4f6", "#374151")
    draw_box(ax, 0.81, 0.55, 0.16, 0.24, "Статический\nотчёт\nдля заказчика", "#e0f2fe", "#075985", bold=True)
    draw_box(ax, 0.26, 0.12, 0.50, 0.22, "Узкие места: нет единой БД, отсутствует ML-модель,\nвысокая трудоёмкость фильтрации 20+ тыс. геообъектов", "#fff1f2", "#be123c", fontsize=9)

    draw_arrow(ax, 0.22, 0.67, 0.29, 0.67, "импорт")
    draw_arrow(ax, 0.49, 0.67, 0.56, 0.67, "анализ")
    draw_arrow(ax, 0.75, 0.67, 0.81, 0.67, "выгрузка")
    draw_arrow(ax, 0.39, 0.55, 0.39, 0.34, "задержки")
    draw_arrow(ax, 0.65, 0.55, 0.65, 0.34, "нет R²")

    plt.tight_layout()
    plt.savefig(ASSETS_DIR / "fig1_as_is.png", dpi=200)
    plt.close(fig)


def make_to_be():
    fig, ax = plt.subplots(figsize=(9, 4.4), dpi=200)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    draw_box(ax, 0.03, 0.62, 0.19, 0.24, "Аналитик / Клиент\n(Веб FastAPI или\nДесктоп PyQt6)", "#d8f3dc", "#14452f", bold=True)
    draw_box(ax, 0.29, 0.62, 0.22, 0.24, "ML-сервис\nHistGradientBoosting\n(R² = 0.8452)", "#dbeafe", "#1e40af", bold=True)
    draw_box(ax, 0.58, 0.62, 0.18, 0.24, "БД SQLite\n20 640 геообъектов\n+ prediction_logs", "#f3e8ff", "#6b21a8", bold=True)
    draw_box(ax, 0.81, 0.62, 0.16, 0.24, "Пространственный\nSQL-конструктор\nи геоаналитика", "#e0f2fe", "#075985", bold=True)
    draw_box(ax, 0.27, 0.14, 0.49, 0.26, "Автоматизация: 1) Мгновенный ML-прогноз по координатам\n2) Кластеризация по 4 регионам   3) Безопасные SQL-запросы", "#f0fdf4", "#15803d", fontsize=9)

    draw_arrow(ax, 0.22, 0.74, 0.29, 0.74, "Lat, Lon")
    draw_arrow(ax, 0.51, 0.74, 0.58, 0.74, "прогноз")
    draw_arrow(ax, 0.76, 0.74, 0.81, 0.74, "отчёт")
    draw_arrow(ax, 0.40, 0.62, 0.40, 0.40, "")
    draw_arrow(ax, 0.67, 0.62, 0.67, 0.40, "")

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
        (0.03, 0.14, 0.25, 0.34, "regions\n----------------\nPK region_id\nname\nlat_min, lat_max\nlon_min, lon_max"),
        (0.35, 0.08, 0.28, 0.44, "geo_objects (20 640)\n----------------\nPK object_id\nFK region_id\nlatitude, longitude\nmed_inc, house_age\nave_rooms, ave_bedrms\npopulation, med_house_val"),
        (0.70, 0.56, 0.27, 0.38, "prediction_logs\n----------------\nPK log_id\nFK user_id\nlatitude, longitude\nmed_inc, house_age\npredicted_val\nmodel_version"),
        (0.70, 0.12, 0.27, 0.30, "audit_history\n----------------\nPK audit_id\nFK user_id\naction\ndetails\ncreated_at"),
    ]
    for x, y, w, h, txt in tables:
        draw_box(ax, x, y, w, h, txt, "#f8fafc", "#14452f", fontsize=8)

    draw_arrow(ax, 0.26, 0.78, 0.34, 0.78, "1:N")
    draw_arrow(ax, 0.28, 0.30, 0.35, 0.30, "1:N")
    draw_arrow(ax, 0.59, 0.76, 0.70, 0.76, "1:N")
    draw_arrow(ax, 0.59, 0.66, 0.70, 0.32, "1:N")

    plt.tight_layout()
    plt.savefig(ASSETS_DIR / "fig3_er_diagram.png", dpi=200)
    plt.close(fig)


def make_architecture():
    fig, ax = plt.subplots(figsize=(9, 4.4), dpi=200)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    draw_box(ax, 0.04, 0.56, 0.21, 0.30, "Веб-клиент\n(Браузер / REST)\nHTML + Jinja2 + JSON", "#e0f2fe", "#0369a1", bold=True)
    draw_box(ax, 0.04, 0.14, 0.21, 0.30, "Десктоп-клиент\n(PyQt6 Desktop)\nНативный GUI", "#d8f3dc", "#14452f", bold=True)
    draw_box(ax, 0.34, 0.35, 0.24, 0.34, "Слой приложения\nFastAPI + Uvicorn\nи общие сервисы\napp/queries.py", "#dbeafe", "#1e40af", bold=True)
    draw_box(ax, 0.66, 0.58, 0.30, 0.28, "ML-сервис (scikit-learn)\nHistGradientBoostingRegressor\n(models/geodata_ml.pkl)", "#dcfce7", "#15803d", bold=True)
    draw_box(ax, 0.66, 0.14, 0.30, 0.28, "БД SQLite (geodata.db)\n20 640 геообъектов,\nкластеры и логи прогнозов", "#f3e8ff", "#6b21a8", bold=True)

    draw_arrow(ax, 0.25, 0.70, 0.34, 0.56, "HTTP")
    draw_arrow(ax, 0.25, 0.28, 0.34, 0.46, "Python")
    draw_arrow(ax, 0.58, 0.58, 0.66, 0.70, "predict")
    draw_arrow(ax, 0.58, 0.42, 0.66, 0.28, "SQL")
    draw_arrow(ax, 0.81, 0.58, 0.81, 0.42, "обучение")

    plt.tight_layout()
    plt.savefig(ASSETS_DIR / "fig4_architecture.png", dpi=200)
    plt.close(fig)


def make_geomap_and_stats():
    rows = fetch_all("SELECT latitude, longitude, med_house_val, population FROM geo_objects")
    df = pd.DataFrame(rows)
    regs = get_region_summary()

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.0, 4.2), dpi=200)
    sc = ax1.scatter(
        df["longitude"], df["latitude"],
        c=df["med_house_val"] * 100, cmap="viridis",
        s=4, alpha=0.55
    )
    cbar = plt.colorbar(sc, ax=ax1)
    cbar.set_label("Стоимость, тыс. USD", fontsize=8)
    ax1.set_title("Пространственная карта 20 640 геообъектов", fontsize=10, fontweight="bold")
    ax1.set_xlabel("Долгота (Longitude)")
    ax1.set_ylabel("Широта (Latitude)")
    ax1.grid(True, linestyle="--", alpha=0.35)

    names = [r["region_name"].split("(")[0].strip().replace(" ", "\n", 1) for r in regs]
    prices = [r["avg_price_usd"] / 1000.0 for r in regs]
    ax2.bar(names, prices, color="#14452f", width=0.55)
    ax2.set_title("Средняя стоимость по кластерам", fontsize=10, fontweight="bold")
    ax2.set_ylabel("тыс. USD")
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
    make_geomap_and_stats()
    print("Generated 5 figures in", ASSETS_DIR)
