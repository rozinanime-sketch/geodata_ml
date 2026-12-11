"""Десктопное приложение реального времени GeoStream ML на PyQt6 (NASA ISS + USGS + Kafka-поток)."""

from __future__ import annotations

import sys
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QFont
import matplotlib
matplotlib.use("QtAgg")
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.database import DB_PATH, fetch_all, fetch_one, get_connection, hash_password, init_db
from app.ml_model import GeoDataMLService, MODEL_PATH
from app.queries import build_and_execute_geo_query, get_region_summary, get_user_prediction_history
from app.stream_broker import KafkaLikeBroker, process_iss_tick


class GeoStreamDesktopWindow(QMainWindow):
    """Главное окно десктопного клиента GeoStream ML с живым потоком МКС."""

    def __init__(self, db_path: Path | str = DB_PATH, auto_login_admin: bool = False) -> None:
        super().__init__()
        self.db_path = db_path
        init_db(self.db_path)
        self.ml_service = GeoDataMLService(MODEL_PATH)
        self.ml_service.load_or_train(db_path=self.db_path)
        self.broker = KafkaLikeBroker()
        self.current_user: dict | None = None

        self.setWindowTitle("GeoStream ML — Потоковый клиент (NASA ISS + USGS + PyQt6)")
        self.resize(1160, 740)
        self._apply_styles()
        self._init_ui()

        self.stream_timer = QTimer(self)
        self.stream_timer.timeout.connect(self._tick_stream)

        if auto_login_admin:
            self.login_input.setText("admin")
            self.pass_input.setText("admin123")
            self._handle_login()

    def _apply_styles(self) -> None:
        self.setStyleSheet(
            """
            QMainWindow { background-color: #f4f6f9; }
            QLabel#HeaderTitle { font-size: 18px; font-weight: bold; color: #0f2942; }
            QPushButton {
                background-color: #0f2942; color: white; border: none;
                padding: 8px 16px; border-radius: 4px; font-weight: bold;
            }
            QPushButton:hover { background-color: #1a446b; }
            QLineEdit, QTextEdit, QComboBox, QDoubleSpinBox {
                background-color: white; border: 1px solid #cbd5e1;
                border-radius: 4px; padding: 6px;
            }
            QTableWidget {
                background-color: white; gridline-color: #dde3ea;
                border: 1px solid #cbd5e1;
            }
            QHeaderView::section {
                background-color: #eef4fa; padding: 6px;
                font-weight: bold; border: 1px solid #dde3ea;
            }
            """
        )

    def _init_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QVBoxLayout(central)

        top_bar = QHBoxLayout()
        title_lbl = QLabel("GeoStream ML | Поток NASA ISS & Глобальный сейсмомониторинг (10 738 событий)")
        title_lbl.setObjectName("HeaderTitle")
        self.user_lbl = QLabel("Не выполнен вход")
        top_bar.addWidget(title_lbl)
        top_bar.addStretch()
        top_bar.addWidget(self.user_lbl)
        root_layout.addLayout(top_bar)

        self.tabs = QTabWidget()
        root_layout.addWidget(self.tabs)

        self._build_login_tab()
        self._build_map_tab()
        self._build_stream_tab()
        self._build_sql_tab()
        self._build_analytics_tab()

        for idx in (1, 2, 3, 4):
            self.tabs.setTabEnabled(idx, False)

    def _build_map_tab(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        self.map_info_lbl = QLabel("Нажмите в любую точку карты мира для мгновенного ML-прогноза магнитуды")
        self.map_info_lbl.setStyleSheet("font-weight: bold; padding: 8px; background: #e0f2fe; color: #0f2942; border-radius: 4px;")
        layout.addWidget(self.map_info_lbl)

        self.map_fig = Figure(figsize=(9.5, 4.8), dpi=100)
        self.map_ax = self.map_fig.add_subplot(111)
        self.map_canvas = FigureCanvasQTAgg(self.map_fig)
        self.map_canvas.mpl_connect("button_press_event", self._on_map_click)
        layout.addWidget(self.map_canvas)

        self._draw_desktop_map()
        self.tabs.addTab(tab, "Карта мира (Клик = ML)")

    def _draw_desktop_map(self, iss_lat: float | None = None, iss_lon: float | None = None, click_pt: tuple[float, float] | None = None) -> None:
        self.map_ax.clear()
        rows = fetch_all(
            "SELECT latitude, longitude, mag FROM seismic_events WHERE mag >= 3.0 ORDER BY mag DESC LIMIT 500",
            db_path=self.db_path,
        )
        if rows:
            lats = [r["latitude"] for r in rows]
            lons = [r["longitude"] for r in rows]
            mags = [r["mag"] for r in rows]
            self.map_ax.scatter(lons, lats, c=mags, cmap="plasma", s=14, alpha=0.65, label="USGS (mag >= 3.0)")

        if iss_lat is not None and iss_lon is not None:
            self.map_ax.scatter([iss_lon], [iss_lat], c="#2563eb", s=110, marker="^", edgecolors="white", zorder=5, label="МКС (NASA ISS)")

        if click_pt is not None:
            self.map_ax.scatter([click_pt[1]], [click_pt[0]], c="#dc2626", s=140, marker="*", zorder=6, label="Выбранная точка")

        self.map_ax.set_xlim(-180, 180)
        self.map_ax.set_ylim(-90, 90)
        self.map_ax.set_xlabel("Долгота (-180..180)")
        self.map_ax.set_ylabel("Широта (-90..90)")
        self.map_ax.set_title("Глобальная карта: МКС + события USGS (кликните по карте)")
        self.map_ax.grid(True, linestyle="--", alpha=0.35)
        self.map_ax.legend(loc="lower left", fontsize=8)
        self.map_fig.tight_layout()
        self.map_canvas.draw_idle()

    def _on_map_click(self, event) -> None:
        if event.xdata is None or event.ydata is None or not self.current_user:
            return
        lon = round(float(event.xdata), 4)
        lat = round(float(event.ydata), 4)
        self.lat_in.setValue(lat)
        self.lon_in.setValue(lon)
        res = self.ml_service.predict(latitude=lat, longitude=lon, depth=self.depth_in.value())
        self.map_info_lbl.setText(
            f"Точка ({lat}, {lon}), глубина {self.depth_in.value()} км → ML-прогноз магнитуды: {res.predicted_mag} ({res.risk_level})"
        )
        iss_rows = fetch_all("SELECT latitude, longitude FROM iss_telemetry ORDER BY telemetry_id DESC LIMIT 1", db_path=self.db_path)
        iss_lat = iss_rows[0]["latitude"] if iss_rows else None
        iss_lon = iss_rows[0]["longitude"] if iss_rows else None
        self._draw_desktop_map(iss_lat=iss_lat, iss_lon=iss_lon, click_pt=(lat, lon))

    def _build_login_tab(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        box = QWidget()
        box.setFixedWidth(400)
        form = QFormLayout(box)

        self.login_input = QLineEdit()
        self.login_input.setPlaceholderText("admin / analyst1 / viewer1")
        self.pass_input = QLineEdit()
        self.pass_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.pass_input.setPlaceholderText("admin123 / analyst123 / viewer123")

        btn_login = QPushButton("Войти в систему")
        btn_login.clicked.connect(self._handle_login)

        form.addRow("Логин:", self.login_input)
        form.addRow("Пароль:", self.pass_input)
        form.addRow(btn_login)
        layout.addWidget(box)
        self.tabs.addTab(tab, "Авторизация")

    def _build_stream_tab(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        stream_bar = QHBoxLayout()
        self.stream_lbl = QLabel("Топик iss_telemetry (Kafka-поток): ожидание данных МКС...")
        self.stream_lbl.setStyleSheet("font-weight: bold; padding: 8px; background: #e0f2fe; color: #0f2942; border-radius: 4px;")
        btn_tick = QPushButton("Получить событие МКС")
        btn_tick.clicked.connect(self._tick_stream)
        stream_bar.addWidget(self.stream_lbl, stretch=1)
        stream_bar.addWidget(btn_tick)
        layout.addLayout(stream_bar)

        self.stream_table = QTableWidget(0, 5)
        self.stream_table.setFixedHeight(170)
        self.stream_table.setHorizontalHeaderLabels(
            ["Offset", "Время (UTC)", "Координаты МКС", "Ближайшее событие USGS", "Дистанция (Cython, км)"]
        )
        self.stream_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.stream_table)

        form = QFormLayout()
        self.lat_in = QDoubleSpinBox()
        self.lat_in.setRange(-90.0, 90.0)
        self.lat_in.setDecimals(4)
        self.lat_in.setValue(53.0195)

        self.lon_in = QDoubleSpinBox()
        self.lon_in.setRange(-180.0, 180.0)
        self.lon_in.setDecimals(4)
        self.lon_in.setValue(158.6503)

        self.depth_in = QDoubleSpinBox()
        self.depth_in.setRange(0.0, 700.0)
        self.depth_in.setValue(45.0)

        btn_predict = QPushButton("Рассчитать ML-прогноз магнитуды")
        btn_predict.clicked.connect(self._run_prediction)

        self.ml_result_lbl = QLabel("ML-прогноз: задайте глобальные координаты (по умолчанию Камчатка)")
        self.ml_result_lbl.setFont(QFont("Arial", 10, QFont.Weight.Bold))
        self.ml_result_lbl.setStyleSheet("color: #0f2942; padding: 6px; background: #dcfce7; border-radius: 4px;")

        form.addRow("Широта (-90..90):", self.lat_in)
        form.addRow("Долгота (-180..180):", self.lon_in)
        form.addRow("Глубина очага (км):", self.depth_in)
        form.addRow(btn_predict)
        form.addRow(self.ml_result_lbl)
        layout.addLayout(form)

        self.history_table = QTableWidget(0, 5)
        self.history_table.setHorizontalHeaderLabels(["ID", "Координаты", "Глубина", "Прогноз магнитуды", "Риск"])
        self.history_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.history_table)
        self.tabs.addTab(tab, "Поток МКС & ML-прогноз")

    def _build_sql_tab(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        filter_row = QHBoxLayout()
        self.sql_region = QComboBox()
        self.sql_region.addItem("")
        for r in fetch_all("SELECT name FROM regions ORDER BY region_id", db_path=self.db_path):
            self.sql_region.addItem(r["name"])

        self.sql_min_mag = QLineEdit()
        self.sql_min_mag.setPlaceholderText("Мин. магнитуда (напр. 4.5)")
        self.sql_place = QLineEdit()
        self.sql_place.setPlaceholderText("Место (Kamchatka, Japan...)")

        btn_run = QPushButton("Выполнить SQL")
        btn_run.clicked.connect(self._run_sql_builder)

        filter_row.addWidget(QLabel("Макрорегион:"))
        filter_row.addWidget(self.sql_region)
        filter_row.addWidget(self.sql_min_mag)
        filter_row.addWidget(self.sql_place)
        filter_row.addWidget(btn_run)
        layout.addLayout(filter_row)

        self.sql_preview = QTextEdit()
        self.sql_preview.setReadOnly(True)
        self.sql_preview.setFixedHeight(105)
        self.sql_preview.setStyleSheet("background: #0f172a; color: #e2e8f0; font-family: monospace;")
        layout.addWidget(self.sql_preview)

        self.sql_table = QTableWidget(0, 6)
        self.sql_table.setHorizontalHeaderLabels(
            ["ID", "Макрорегион", "Координаты", "Глубина (км)", "Магнитуда", "Местоположение"]
        )
        self.sql_table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.sql_table)
        self.tabs.addTab(tab, "Пространственный SQL")

    def _build_analytics_tab(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        m = self.ml_service.metrics
        metrics_txt = (
            f"Модель: {m.get('model_version')} | Выборка: {m.get('sample_count')} глобальных событий "
            f"(train={m.get('train_count')}, test={m.get('test_count')}) | "
            f"R² = {m.get('r2_score')} | MAE = {m.get('mae')} | RMSE = {m.get('rmse')}"
        )
        lbl = QLabel(metrics_txt)
        lbl.setStyleSheet("font-weight: bold; padding: 8px; background: #dcfce7; color: #166534; border-radius: 4px;")
        layout.addWidget(lbl)

        self.region_table = QTableWidget(0, 6)
        self.region_table.setHorizontalHeaderLabels(
            ["Макрорегион", "Событий", "Средняя маг.", "Макс. маг.", "Ср. глубина (км)", "Сильных (>= 4.5)"]
        )
        self.region_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.region_table)
        self.tabs.addTab(tab, "Геоаналитика")

    def _handle_login(self) -> None:
        username = self.login_input.text().strip()
        password = self.pass_input.text()
        user = fetch_one(
            """
            SELECT u.user_id, u.username, u.full_name, u.password_hash, r.role_name
            FROM users u
            JOIN roles r ON r.role_id = u.role_id
            WHERE u.username = ?
            """,
            (username,),
            db_path=self.db_path,
        )
        if not user or user["password_hash"] != hash_password(password):
            QMessageBox.warning(self, "Ошибка входа", "Неверный логин или пароль")
            return

        self.current_user = user
        self.user_lbl.setText(f"{user['full_name']} ({user['role_name']})")
        self.tabs.setTabEnabled(1, True)
        self.tabs.setTabEnabled(2, True)
        self.tabs.setTabEnabled(3, user["role_name"] in ("admin", "analyst"))
        self.tabs.setTabEnabled(4, True)
        self.tabs.setCurrentIndex(1)
        self._tick_stream()
        self._refresh_all()
        self.stream_timer.start(4000)

    def _tick_stream(self) -> None:
        msg = process_iss_tick(self.broker, db_path=self.db_path)
        p = msg["payload"]
        self._draw_desktop_map(iss_lat=p["latitude"], iss_lon=p["longitude"])
        self.stream_lbl.setText(
            f"NASA ISS [offset #{msg['offset']}]: Lat={p['latitude']}, Lon={p['longitude']}, "
            f"Alt={p['altitude']} км, до ближайшего события ({p['nearest_place']}): {p['nearest_event_km']} км"
        )
        recent = self.broker.consume_recent("iss_telemetry", limit=6)
        self.stream_table.setRowCount(len(recent))
        for i, m in enumerate(recent):
            pl = m["payload"]
            vals = [
                f"#{m['offset']}",
                m["timestamp"],
                f"{pl['latitude']}, {pl['longitude']}",
                pl["nearest_place"],
                f"{pl['nearest_event_km']} км",
            ]
            for j, val in enumerate(vals):
                self.stream_table.setItem(i, j, QTableWidgetItem(str(val)))

    def _run_prediction(self) -> None:
        if not self.current_user:
            return
        res = self.ml_service.predict(
            latitude=self.lat_in.value(),
            longitude=self.lon_in.value(),
            depth=self.depth_in.value(),
        )
        conn = get_connection(self.db_path)
        try:
            conn.execute(
                """
                INSERT INTO prediction_logs (
                    user_id, latitude, longitude, depth, nst, gap, rms,
                    predicted_mag, risk_level, model_version
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    self.current_user["user_id"],
                    self.lat_in.value(),
                    self.lon_in.value(),
                    self.depth_in.value(),
                    24.0,
                    95.0,
                    0.55,
                    res.predicted_mag,
                    res.risk_level,
                    res.model_version,
                ),
            )
            conn.commit()
        finally:
            conn.close()

        self.ml_result_lbl.setText(
            f"ML-прогноз сохранён: магнитуда {res.predicted_mag} | {res.risk_level}"
        )
        self._refresh_all()

    def _run_sql_builder(self) -> None:
        min_mag = float(self.sql_min_mag.text()) if self.sql_min_mag.text().strip() else None
        sql_text, rows = build_and_execute_geo_query(
            region_name=self.sql_region.currentText() or None,
            min_mag=min_mag,
            search_place=self.sql_place.text().strip() or None,
            db_path=self.db_path,
        )
        self.sql_preview.setPlainText(sql_text)
        self.sql_table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            vals = [
                f"#{r['event_id']}",
                r["region_name"],
                f"{r['latitude']}, {r['longitude']}",
                r["depth_km"],
                r["mag"],
                r["place"],
            ]
            for j, val in enumerate(vals):
                self.sql_table.setItem(i, j, QTableWidgetItem(str(val)))

    def _refresh_all(self) -> None:
        if self.current_user:
            hist = get_user_prediction_history(self.current_user["user_id"], db_path=self.db_path)
            self.history_table.setRowCount(len(hist))
            for i, h in enumerate(hist):
                vals = [
                    f"#{h['log_id']}",
                    f"{h['latitude']}, {h['longitude']}",
                    h["depth"],
                    h["predicted_mag"],
                    h["risk_level"],
                ]
                for j, val in enumerate(vals):
                    self.history_table.setItem(i, j, QTableWidgetItem(str(val)))

        if self.current_user and self.current_user["role_name"] in ("admin", "analyst"):
            self._run_sql_builder()

        regs = get_region_summary(db_path=self.db_path)
        self.region_table.setRowCount(len(regs))
        for i, r in enumerate(regs):
            vals = [
                r["region_name"],
                r["event_count"],
                r["avg_mag"],
                r["max_mag"],
                r["avg_depth_km"],
                r["strong_events"],
            ]
            for j, val in enumerate(vals):
                self.region_table.setItem(i, j, QTableWidgetItem(str(val)))


def main() -> None:
    app = QApplication(sys.argv)
    win = GeoStreamDesktopWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
