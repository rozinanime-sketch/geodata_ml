"""Десктопное приложение GeoData ML на PyQt6."""

from __future__ import annotations

import sys
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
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


class GeoDataDesktopWindow(QMainWindow):
    """Главное окно десктопного клиента GeoData ML."""

    def __init__(self, db_path: Path | str = DB_PATH, auto_login_admin: bool = False) -> None:
        super().__init__()
        self.db_path = db_path
        init_db(self.db_path)
        self.ml_service = GeoDataMLService(MODEL_PATH)
        self.ml_service.load_or_train(db_path=self.db_path)
        self.current_user: dict | None = None

        self.setWindowTitle("GeoData ML — Десктопный клиент (PyQt6)")
        self.resize(1140, 740)
        self._apply_styles()
        self._init_ui()

        if auto_login_admin:
            self.login_input.setText("admin")
            self.pass_input.setText("admin123")
            self._handle_login()

    def _apply_styles(self) -> None:
        self.setStyleSheet(
            """
            QMainWindow { background-color: #f4f6f9; }
            QLabel#HeaderTitle { font-size: 18px; font-weight: bold; color: #14452f; }
            QPushButton {
                background-color: #14452f; color: white; border: none;
                padding: 8px 16px; border-radius: 4px; font-weight: bold;
            }
            QPushButton:hover { background-color: #1e6243; }
            QLineEdit, QTextEdit, QComboBox, QDoubleSpinBox {
                background-color: white; border: 1px solid #cbd5e1;
                border-radius: 4px; padding: 6px;
            }
            QTableWidget {
                background-color: white; gridline-color: #dde3ea;
                border: 1px solid #cbd5e1;
            }
            QHeaderView::section {
                background-color: #eef5f0; padding: 6px;
                font-weight: bold; border: 1px solid #dde3ea;
            }
            """
        )

    def _init_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QVBoxLayout(central)

        top_bar = QHBoxLayout()
        title_lbl = QLabel("GeoData ML | Геоинформационный прогноз и пространственный SQL (20 640 объектов)")
        title_lbl.setObjectName("HeaderTitle")
        self.user_lbl = QLabel("Не выполнен вход")
        top_bar.addWidget(title_lbl)
        top_bar.addStretch()
        top_bar.addWidget(self.user_lbl)
        root_layout.addLayout(top_bar)

        self.tabs = QTabWidget()
        root_layout.addWidget(self.tabs)

        self._build_login_tab()
        self._build_predict_tab()
        self._build_sql_tab()
        self._build_analytics_tab()

        for idx in (1, 2, 3):
            self.tabs.setTabEnabled(idx, False)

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

    def _build_predict_tab(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        form = QFormLayout()
        self.lat_in = QDoubleSpinBox()
        self.lat_in.setRange(32.0, 42.5)
        self.lat_in.setDecimals(4)
        self.lat_in.setValue(37.7749)

        self.lon_in = QDoubleSpinBox()
        self.lon_in.setRange(-125.0, -114.0)
        self.lon_in.setDecimals(4)
        self.lon_in.setValue(-122.4194)

        self.inc_in = QDoubleSpinBox()
        self.inc_in.setRange(0.5, 20.0)
        self.inc_in.setValue(6.5)

        self.age_in = QDoubleSpinBox()
        self.age_in.setRange(1.0, 100.0)
        self.age_in.setValue(25.0)

        self.rooms_in = QDoubleSpinBox()
        self.rooms_in.setRange(1.0, 30.0)
        self.rooms_in.setValue(5.8)

        btn_predict = QPushButton("Рассчитать ML-прогноз и сохранить в БД")
        btn_predict.clicked.connect(self._run_prediction)

        self.ml_result_lbl = QLabel("ML-прогноз: задайте координаты и параметры объекта")
        self.ml_result_lbl.setFont(QFont("Arial", 10, QFont.Weight.Bold))
        self.ml_result_lbl.setStyleSheet("color: #14452f; padding: 8px; background: #d8f3dc; border-radius: 4px;")

        form.addRow("Широта (Latitude):", self.lat_in)
        form.addRow("Долгота (Longitude):", self.lon_in)
        form.addRow("Медианный доход (MedInc, $10k):", self.inc_in)
        form.addRow("Возраст застройки (лет):", self.age_in)
        form.addRow("Среднее число комнат:", self.rooms_in)
        form.addRow(btn_predict)
        form.addRow(self.ml_result_lbl)
        layout.addLayout(form)

        self.history_table = QTableWidget(0, 6)
        self.history_table.setHorizontalHeaderLabels(
            ["ID", "Широта", "Долгота", "Доход", "Прогноз (USD)", "Дата"]
        )
        self.history_table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.history_table)
        self.tabs.addTab(tab, "ML-прогноз по координатам")

    def _build_sql_tab(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        filter_row = QHBoxLayout()
        self.sql_region = QComboBox()
        self.sql_region.addItem("")
        for r in fetch_all("SELECT name FROM regions ORDER BY region_id", db_path=self.db_path):
            self.sql_region.addItem(r["name"])

        self.sql_min_lat = QLineEdit()
        self.sql_min_lat.setPlaceholderText("Мин. широта (напр. 37.0)")
        self.sql_min_inc = QLineEdit()
        self.sql_min_inc.setPlaceholderText("Мин. доход (напр. 5.0)")

        btn_run = QPushButton("Выполнить SQL")
        btn_run.clicked.connect(self._run_sql_builder)

        filter_row.addWidget(QLabel("Кластер:"))
        filter_row.addWidget(self.sql_region)
        filter_row.addWidget(self.sql_min_lat)
        filter_row.addWidget(self.sql_min_inc)
        filter_row.addWidget(btn_run)
        layout.addLayout(filter_row)

        self.sql_preview = QTextEdit()
        self.sql_preview.setReadOnly(True)
        self.sql_preview.setFixedHeight(110)
        self.sql_preview.setStyleSheet("background: #0f172a; color: #e2e8f0; font-family: monospace;")
        layout.addWidget(self.sql_preview)

        self.sql_table = QTableWidget(0, 7)
        self.sql_table.setHorizontalHeaderLabels(
            ["ID", "Кластер", "Широта", "Долгота", "Доход", "Возраст", "Стоимость (USD)"]
        )
        self.sql_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.sql_table)
        self.tabs.addTab(tab, "Пространственный SQL")

    def _build_analytics_tab(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        m = self.ml_service.metrics
        metrics_txt = (
            f"Модель: {m.get('model_version')} | Выборка: {m.get('sample_count')} объектов "
            f"(train={m.get('train_count')}, test={m.get('test_count')}) | "
            f"R² = {m.get('r2_score')} | MAE = {m.get('mae')} (~${m.get('mae_usd')}) | RMSE = {m.get('rmse')}"
        )
        lbl = QLabel(metrics_txt)
        lbl.setStyleSheet("font-weight: bold; padding: 8px; background: #d8f3dc; color: #14452f; border-radius: 4px;")
        layout.addWidget(lbl)

        self.region_table = QTableWidget(0, 6)
        self.region_table.setHorizontalHeaderLabels(
            ["Кластер", "Объектов", "Средняя цена (USD)", "Средний доход", "Возраст", "Широта"]
        )
        self.region_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.region_table)
        self.tabs.addTab(tab, "Геоаналитика и ML")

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
        self.tabs.setTabEnabled(2, user["role_name"] in ("admin", "analyst"))
        self.tabs.setTabEnabled(3, True)
        self.tabs.setCurrentIndex(1)
        self._refresh_all()

    def _run_prediction(self) -> None:
        if not self.current_user:
            return
        res = self.ml_service.predict(
            latitude=self.lat_in.value(),
            longitude=self.lon_in.value(),
            med_inc=self.inc_in.value(),
            house_age=self.age_in.value(),
            ave_rooms=self.rooms_in.value(),
            ave_bedrms=1.1,
            population=1200.0,
            ave_occup=2.7,
        )
        conn = get_connection(self.db_path)
        try:
            conn.execute(
                """
                INSERT INTO prediction_logs (
                    user_id, latitude, longitude, med_inc, house_age,
                    ave_rooms, ave_bedrms, population, ave_occup, predicted_val, model_version
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    self.current_user["user_id"],
                    self.lat_in.value(),
                    self.lon_in.value(),
                    self.inc_in.value(),
                    self.age_in.value(),
                    self.rooms_in.value(),
                    1.1,
                    1200.0,
                    2.7,
                    res.predicted_val,
                    res.model_version,
                ),
            )
            conn.commit()
        finally:
            conn.close()

        self.ml_result_lbl.setText(
            f"ML-прогноз сохранён: ${res.predicted_usd:,} (индекс {res.predicted_val}, {res.model_version})".replace(",", " ")
        )
        self._refresh_all()

    def _run_sql_builder(self) -> None:
        min_lat = float(self.sql_min_lat.text()) if self.sql_min_lat.text().strip() else None
        min_inc = float(self.sql_min_inc.text()) if self.sql_min_inc.text().strip() else None
        sql_text, rows = build_and_execute_geo_query(
            region_name=self.sql_region.currentText() or None,
            min_lat=min_lat,
            min_income=min_inc,
            db_path=self.db_path,
        )
        self.sql_preview.setPlainText(sql_text)
        self.sql_table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            vals = [
                f"#{r['object_id']}",
                r["region_name"],
                r["latitude"],
                r["longitude"],
                r["med_inc"],
                r["house_age"],
                f"${int(r['price_usd']):,}".replace(",", " "),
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
                    h["latitude"],
                    h["longitude"],
                    h["med_inc"],
                    f"${int(h['predicted_usd']):,}".replace(",", " "),
                    h["created_at"],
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
                r["object_count"],
                f"${int(r['avg_price_usd']):,}".replace(",", " "),
                r["avg_income"],
                r["avg_age"],
                f"{r['min_lat']}..{r['max_lat']}",
            ]
            for j, val in enumerate(vals):
                self.region_table.setItem(i, j, QTableWidgetItem(str(val)))


def main() -> None:
    app = QApplication(sys.argv)
    win = GeoDataDesktopWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
