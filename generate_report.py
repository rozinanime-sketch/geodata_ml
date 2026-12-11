"""Генератор отчёта по учебной практике для GeoStream ML (NASA ISS + USGS + Kafka-поток, 25 стр.)."""

from __future__ import annotations

from pathlib import Path
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from app.database import init_db
from app.queries import get_region_summary

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "report_assets"
OUTPUT_DOCX = BASE_DIR / "Отчет_по_практике_Рожин_GeoData_ML.docx"


def set_cell_shading(cell, fill_hex: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill_hex)
    tcPr.append(shd)


def add_page_number_top_right(section) -> None:
    section.different_first_page_header_footer = True
    header = section.header
    p = header.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = p.add_run()
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)
    fldChar1 = OxmlElement("w:fldChar")
    fldChar1.set(qn("w:fldCharType"), "begin")
    instrText = OxmlElement("w:instrText")
    instrText.set(qn("xml:space"), "preserve")
    instrText.text = "PAGE"
    fldChar2 = OxmlElement("w:fldChar")
    fldChar2.set(qn("w:fldCharType"), "separate")
    fldChar3 = OxmlElement("w:fldChar")
    fldChar3.set(qn("w:fldCharType"), "end")
    run._r.append(fldChar1)
    run._r.append(instrText)
    run._r.append(fldChar2)
    run._r.append(fldChar3)


def configure_styles(doc: Document) -> None:
    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.left_margin = Cm(3.0)
    section.right_margin = Cm(1.0)
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(2.0)
    add_page_number_top_right(section)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(14)
    normal.font.color.rgb = RGBColor(0, 0, 0)
    normal.paragraph_format.line_spacing = 1.15
    normal.paragraph_format.space_after = Pt(0)
    normal.paragraph_format.space_before = Pt(0)


def add_p(doc: Document, text: str, align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent: float = 1.25, bold: bool = False, size: int = 14, space_after: float = 4, space_before: float = 0):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.first_line_indent = Cm(indent)
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.space_before = Pt(space_before)
    run = p.add_run(text)
    run.font.name = "Times New Roman"
    run.font.size = Pt(size)
    run.bold = bold
    return p


def add_structural_heading(doc: Document, title: str, page_break: bool = True) -> None:
    if page_break:
        doc.add_page_break()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(12)
    run = p.add_run(title)
    run.font.name = "Times New Roman"
    run.font.size = Pt(14)
    run.bold = True


def add_chapter_heading(doc: Document, title: str) -> None:
    doc.add_page_break()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.first_line_indent = Cm(1.25)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(10)
    run = p.add_run(title)
    run.font.name = "Times New Roman"
    run.font.size = Pt(14)
    run.bold = True


def add_sub_heading(doc: Document, title: str) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.first_line_indent = Cm(1.25)
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(6)
    run = p.add_run(title)
    run.font.name = "Times New Roman"
    run.font.size = Pt(14)
    run.bold = True


def add_figure(doc: Document, img_name: str, caption: str, width_cm: float = 14.5) -> None:
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.first_line_indent = Cm(0)
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(3)
    run_img = p_img.add_run()
    run_img.add_picture(str(ASSETS_DIR / img_name), width=Cm(width_cm))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.first_line_indent = Cm(0)
    p_cap.paragraph_format.space_after = Pt(8)
    run_cap = p_cap.add_run(caption)
    run_cap.font.name = "Times New Roman"
    run_cap.font.size = Pt(12)


def add_table(doc: Document, caption: str, headers: list[str], rows: list[list[str]], font_size: int = 11) -> None:
    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_cap.paragraph_format.first_line_indent = Cm(0)
    p_cap.paragraph_format.space_before = Pt(8)
    p_cap.paragraph_format.space_after = Pt(4)
    r_cap = p_cap.add_run(caption)
    r_cap.font.name = "Times New Roman"
    r_cap.font.size = Pt(12)

    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER

    for j, h in enumerate(headers):
        cell = table.rows[0].cells[j]
        set_cell_shading(cell, "E8EFF7")
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.line_spacing = 1.0
        r = p.add_run(h)
        r.font.name = "Times New Roman"
        r.font.size = Pt(font_size)
        r.bold = True

    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            cell = table.rows[i + 1].cells[j]
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.line_spacing = 1.0
            r = p.add_run(str(val))
            r.font.name = "Times New Roman"
            r.font.size = Pt(font_size)

    p_sp = doc.add_paragraph()
    p_sp.paragraph_format.space_after = Pt(6)


def add_code_block(doc: Document, title: str, code: str) -> None:
    add_p(doc, title, indent=0, bold=True, size=12, space_before=6, space_after=2)
    for line in code.strip().splitlines():
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(line)
        r.font.name = "Courier New"
        r.font.size = Pt(10)
    p_sp = doc.add_paragraph()
    p_sp.paragraph_format.space_after = Pt(6)


def build_title_page(doc: Document) -> None:
    add_p(doc, "Министерство науки и высшего образования Российской Федерации", WD_ALIGN_PARAGRAPH.CENTER, 0, size=12, space_after=2)
    add_p(doc, "«Владивостокский государственный университет»", WD_ALIGN_PARAGRAPH.CENTER, 0, bold=True, size=12, space_after=2)
    add_p(doc, "(ФГБОУ ВО «ВВГУ»)", WD_ALIGN_PARAGRAPH.CENTER, 0, size=12, space_after=4)
    add_p(doc, "Колледж информационных и креативных технологий", WD_ALIGN_PARAGRAPH.CENTER, 0, size=12, space_after=36)

    add_p(doc, "ОТЧЕТ ПО УЧЕБНОЙ ПРАКТИКЕ", WD_ALIGN_PARAGRAPH.CENTER, 0, bold=True, size=16, space_after=10)
    add_p(doc, "по профессиональному модулю ПМ.04 Соадминистрирование и автоматизация баз данных", WD_ALIGN_PARAGRAPH.CENTER, 0, size=14, space_after=6)
    add_p(doc, "Тема: Разработка потоковой геоинформационной системы реального времени на базе данных NASA ISS, USGS, Cython и машинного обучения (GeoStream ML)", WD_ALIGN_PARAGRAPH.CENTER, 0, bold=True, size=13, space_after=12)
    add_p(doc, "09.02.07 Информационные системы и программирование", WD_ALIGN_PARAGRAPH.CENTER, 0, size=13, space_after=4)
    add_p(doc, "квалификация Программист", WD_ALIGN_PARAGRAPH.CENTER, 0, size=13, space_after=4)
    add_p(doc, "период с «08» декабря по «14» декабря 2026 года", WD_ALIGN_PARAGRAPH.CENTER, 0, size=13, space_after=42)

    add_p(doc, "Студент: группа IT-СОИП-24-П2 _______________________ И. О. Рожин", WD_ALIGN_PARAGRAPH.LEFT, 0, size=13, space_after=10)
    add_p(doc, "Наименование предприятия: ФГБОУ ВО «ВВГУ», Колледж информационных и креативных технологий", WD_ALIGN_PARAGRAPH.LEFT, 0, size=13, space_after=10)
    add_p(doc, "Отчет защищен с оценкой _______________________", WD_ALIGN_PARAGRAPH.LEFT, 0, size=13, space_after=10)
    add_p(doc, "Руководитель практики _______________________ доцент, к.г.-м.н. Рудзейт О.С.", WD_ALIGN_PARAGRAPH.LEFT, 0, size=13, space_after=48)

    add_p(doc, "Владивосток 2026", WD_ALIGN_PARAGRAPH.CENTER, 0, size=13, space_after=0)


def build_report() -> None:
    init_db()
    doc = Document()
    configure_styles(doc)

    build_title_page(doc)

    add_structural_heading(doc, "Содержание")
    toc_items = [
        ("Введение", "3"),
        ("1. Постановка задачи и описание предметной области", "5"),
        ("1.1 Описание предприятия внедрения и глобальных геоданных", "5"),
        ("1.2 Формальная постановка задач и потоковая архитектура", "6"),
        ("1.3 Требования к реализации", "7"),
        ("2. Проектирование и разработка баз данных", "9"),
        ("2.1 Диаграмма «сущность-отношение»", "9"),
        ("2.2 Описание таблиц, ключей и связей", "9"),
        ("2.3 Импорт глобального набора USGS и Cython-ускорение", "11"),
        ("3. Реализация SQL-запросов, брокера потока и ML-модели", "12"),
        ("3.1 Пространственные агрегационные SQL-запросы", "12"),
        ("3.2 Использование конструктора SQL-запросов", "12"),
        ("3.3 Обучение и оценка модели градиентного бустинга", "13"),
        ("4. Разработка информационной системы", "15"),
        ("4.1 Архитектура потокового веб- и десктоп-приложения", "15"),
        ("4.2 Таблица пользователей и роли", "15"),
        ("4.3 Веб-интерфейс и живой поток SSE (FastAPI + Jinja2)", "16"),
        ("4.4 Административная панель и пространственный SQL", "17"),
        ("4.5 Десктопный клиент реального времени на PyQt6", "17"),
        ("5. Проектная документация и тестирование", "19"),
        ("5.1 Функциональные блоки системы", "19"),
        ("5.2 Результаты автоматизированного тестирования", "19"),
        ("Заключение", "21"),
        ("Список использованных источников", "22"),
        ("Приложение А. Листинг ключевых модулей программного кода", "23"),
    ]
    for name, pg in toc_items:
        add_p(doc, f"{name} ........................................................ {pg}", WD_ALIGN_PARAGRAPH.LEFT, 0, size=13, space_after=3)

    # Введение
    add_structural_heading(doc, "Введение")
    add_p(doc, "Современные системы глобального мониторинга Земли, космической телеметрии и геофизических наблюдений функционируют в режиме непрерывного потока событий (real-time streaming). Ежеминутно орбитальные аппараты, включая Международную космическую станцию (МКС, NASA ISS), передают координаты, высоту и скорость полёта, а глобальные сети сейсмических станций Геологической службы (USGS) фиксируют сотни подземных толчков по всему земному шару, включая Тихоокеанское огненное кольцо, Камчатку, Курильские острова, Японию и Аляску.")
    add_p(doc, "Обработка таких потоков в реальном времени требует применения событийно-ориентированной архитектуры по принципу брокеров сообщений (Apache Kafka: топики, партиции, смещения offset, издатели Producer и потребители Consumer), а также высокопроизводительных вычислений на уровне машинного кода (Cython) и методов машинного обучения (HistGradientBoostingRegressor) для мгновенной оценки сейсмической магнитуды.")
    add_p(doc, "Актуальность работы обусловлена необходимостью создания сквозного прототипа потоковой геоинформационной системы (GeoStream ML), объединяющей живую орбитальную телеметрию МКС (NASA ISS), глобальный корпус из 10 738 сейсмических событий USGS, Kafka-подобный брокер событий, Cython-ускорение пространственных расчётов и интерфейсы на FastAPI (SSE) и PyQt6.")
    add_p(doc, "Цель учебной практики: проектирование, разработка и тестирование потоковой геоинформационной системы реального времени на базе телеметрии NASA ISS, глобальных данных USGS, брокера событий, Cython и машинного обучения.")
    add_p(doc, "Задачи работы:")
    add_p(doc, "1. Провести анализ предметной области глобального геомониторинга и построить модели процессов «as-is» и «to-be» с переходом к потоковой архитектуре.")
    add_p(doc, "2. Спроектировать реляционную БД SQLite в 3НФ и импортировать реальный глобальный датасет USGS (10 738 событий по всему миру) с кластеризацией по четырём макрорегионам Земли.")
    add_p(doc, "3. Разработать Cython-расширение (app/geo_fast.pyx) с отключением GIL (nogil) для ускорения пакетного расчёта геодезических расстояний по формуле гаверсинусов.")
    add_p(doc, "4. Реализовать Kafka-подобный брокер событий (app/stream_broker.py) с топиками iss_telemetry и seismic_alerts, фоновым Producer для API МКС и потоковой передачей данных в браузер по протоколу Server-Sent Events (SSE).")
    add_p(doc, "5. Обучить модель гистограммного градиентного бустинга HistGradientBoostingRegressor для прогнозирования магнитуды, разработать веб-интерфейс (FastAPI) и десктопный клиент (PyQt6), провести автотестирование (pytest).")

    # Глава 1
    add_chapter_heading(doc, "1. Постановка задачи и описание предметной области")
    add_sub_heading(doc, "1.1 Описание предприятия внедрения и глобальных геоданных")
    add_p(doc, "Разработка рассматривается на примере регионального центра геофизического мониторинга и спутниковой аналитики, относящегося по Федеральному закону от 24.07.2007 № 209-ФЗ к категории среднего бизнеса (численность персонала 130 человек, годовой оборот 920 млн рублей). Организация отслеживает глобальную сейсмическую активность и траекторию орбитальных станций для оперативного оповещения исследовательских групп.")
    add_p(doc, "Система опирается на два реальных глобальных источника данных: орбитальную телеметрию МКС (NASA ISS, эндпоинт api.wheretheiss.at/v1/satellites/25544) и глобальную сводку землетрясений USGS (10 738 реальных событий за 30 дней по всей планете, таблица 1).")
    add_table(
        doc,
        "Таблица 1 — Характеристика глобальных признаков набора USGS (10 738 событий)",
        ["Признак", "Тип", "Ед. изм.", "Описание показателя"],
        [
            ["latitude", "REAL", "град. (-90..90)", "Географическая широта эпицентра по всему миру"],
            ["longitude", "REAL", "град. (-180..180)", "Географическая долгота эпицентра по всему миру"],
            ["depth", "REAL", "км", "Глубина гипоцентра (очага землетрясения)"],
            ["nst", "REAL", "шт.", "Количество сейсмических станций, зафиксировавших событие"],
            ["gap", "REAL", "град.", "Наибольший азимутальный разрыв между станциями"],
            ["rms", "REAL", "с", "Среднеквадратичная невязка времени прихода волн"],
            ["mag", "REAL", "баллы", "Целевая переменная: магнитуда землетрясения"],
        ],
    )
    add_figure(doc, "fig1_as_is.png", "Рисунок 1 — Схема процесса обработки геоданных («as-is»)", width_cm=14.0)

    add_sub_heading(doc, "1.2 Формальная постановка задач и потоковая архитектура")
    add_p(doc, "В целевой архитектуре («to-be», рисунок 2) данные обрабатываются в потоковом конвейере по аналогии с Apache Kafka. Фоновый издатель (Producer) каждые 4 секунды запрашивает текущие координаты МКС и публикует сообщение в топик iss_telemetry с последовательным номером смещения (offset), а также периодически опрашивает живой часовой фид USGS (all_hour.csv), добавляя новые землетрясения в БД и топик seismic_alerts. Потребитель (Consumer) с помощью Cython-функции batch_haversine_km вычисляет расстояния от МКС до всех глобальных событий и определяет ближайшую активную точку.")
    add_figure(doc, "fig2_to_be.png", "Рисунок 2 — Целевая потоковая схема («to-be»)", width_cm=14.0)
    add_p(doc, "Для прогнозирования магнитуды землетрясения используется алгоритм гистограммного градиентного бустинга HistGradientBoostingRegressor, последовательно строящий ансамбль из 250 деревьев решений по антиградиенту функции потерь на шестимерном векторе признаков (latitude, longitude, depth, nst, gap, rms).")

    add_sub_heading(doc, "1.3 Требования к реализации")
    add_p(doc, "— хранение 10 738 глобальных событий и орбитальной телеметрии МКС в БД SQLite с индексами по координатам;")
    add_p(doc, "— потоковый брокер событий с поддержкой топиков, смещений (offset) и трансляцией SSE в реальном времени;")
    add_p(doc, "— ускорение расчётов гаверсинусов через скомпилированное Cython-расширение (app/geo_fast.pyx);")
    add_p(doc, "— качество ML-модели на отложенной тестовой выборке (2 148 событий) не ниже R² >= 0.85;")
    add_p(doc, "— ролевой доступ (admin, analyst, viewer) и защита SQL-конструктора параметризацией «?».")

    # Глава 2
    add_chapter_heading(doc, "2. Проектирование и разработка баз данных")
    add_sub_heading(doc, "2.1 Диаграмма «сущность-отношение»")
    add_p(doc, "Реляционная база данных geodata.db приведена к третьей нормальной форме (3НФ) и содержит шесть таблиц: roles, users, regions, seismic_events, iss_telemetry и prediction_logs (рисунок 3).")
    add_figure(doc, "fig3_er_diagram.png", "Рисунок 3 — ER-диаграмма базы данных GeoStream ML", width_cm=14.5)

    add_sub_heading(doc, "2.2 Описание таблиц, ключей и связей")
    add_table(
        doc,
        "Таблица 2 — Структура таблиц БД GeoStream ML",
        ["Таблица", "Ключевые поля", "Ограничения / Индексы", "Назначение"],
        [
            ["roles, users", "role_id, user_id, username, password_hash", "PK, UNIQUE, FK -> roles", "Пользователи и ролевая модель"],
            ["regions", "region_id, name, description", "PK, UNIQUE", "4 глобальных макрорегиона Земли"],
            ["seismic_events", "event_id, usgs_id, region_id, latitude, longitude, depth, mag, place", "PK, FK, INDEX idx_seismic_coords", "10 738 глобальных событий USGS"],
            ["iss_telemetry", "telemetry_id, latitude, longitude, altitude, velocity, nearest_event_km", "PK AUTOINCREMENT", "Лог орбитальной телеметрии МКС"],
            ["prediction_logs", "log_id, user_id, latitude, longitude, depth, predicted_mag, risk_level", "PK, FK -> users", "История ML-прогнозов магнитуды"],
        ],
    )

    add_sub_heading(doc, "2.3 Импорт глобального набора USGS и Cython-ускорение")
    add_p(doc, "При первом запуске функция init_db() загружает массив USGS из data/usgs_global_earthquakes.csv, заполняет пропуски и вызывает скомпилированную Cython-функцию classify_batch_fast() (модуль app/geo_fast.pyx, директивы boundscheck=False, nogil) для распределения 10 738 событий по 4 макрорегионам Земли.")
    add_p(doc, "Сравнительный замер скорости расчёта расстояний по формуле гаверсинусов (batch_haversine_km) на реальных геокоординатах показал, что чистый Python затрачивает 6.888 мс на цикл, а скомпилированный Cython-модуль с libc.math — 1.286 мс, обеспечивая ускорение в 5.4 раза при точности до 2.27e-13.")

    # Глава 3
    add_chapter_heading(doc, "3. Реализация SQL-запросов, брокера потока и ML-модели")
    add_sub_heading(doc, "3.1 Пространственные агрегационные SQL-запросы")
    add_p(doc, "Функция get_region_summary() в модуле app/queries.py группирует все 10 738 событий по четырём макрорегионам Земли. Реальные результаты выполнения запроса приведены в таблице 3.")

    regs = get_region_summary()
    reg_rows = [
        [r["region_name"], r["event_count"], r["avg_mag"], r["max_mag"], r["avg_depth_km"], r["strong_events"]]
        for r in regs
    ]
    add_table(
        doc,
        "Таблица 3 — Результаты глобального SQL-запроса по макрорегионам Земли",
        ["Макрорегион", "Событий", "Ср. маг.", "Макс. маг.", "Ср. глубина (км)", "Сильных (>= 4.5)"],
        reg_rows,
    )

    add_sub_heading(doc, "3.2 Использование конструктора SQL-запросов")
    add_p(doc, "Функция build_and_execute_geo_query() строит параметризованный SQL-запрос с фильтрацией по макрорегиону, минимальной магнитуде (min_mag), максимальной глубине очага (max_depth) и текстовому поиску по названию региона (например, Kamchatka, Japan, Alaska).")
    add_code_block(
        doc,
        "Пример 3.1 — SQL-запрос выборки сильных землетрясений (min_mag >= 4.5)",
        "SELECT s.event_id, r.name AS region_name, ROUND(s.latitude, 3) AS latitude,\n"
        "       ROUND(s.longitude, 3) AS longitude, ROUND(s.depth, 1) AS depth_km,\n"
        "       ROUND(s.mag, 2) AS mag, s.place, s.event_time\n"
        "FROM seismic_events s JOIN regions r ON r.region_id = s.region_id\n"
        "WHERE s.mag >= ? ORDER BY s.mag DESC, s.event_id DESC LIMIT ?;",
    )

    add_sub_heading(doc, "3.3 Обучение, L2-регуляризация и инкрементальное дообучение (warm_start)")
    add_p(doc, "Модель GeoDataMLService (app/ml_model.py) обучена на 8 590 событиях (80%) и протестирована на 2 148 событиях (20%). На тестовой выборке достигнуты следующие метрики качества: R² = 0.9227, MAE = 0.2401 балла магнитуды, RMSE = 0.3364. Для защиты от переобучения применена L2-регуляризация (l2_regularization = 1.0), а для защиты от аномальных выбросов датчиков — функция clip_outliers().")
    add_p(doc, "Дополнительно реализован механизм инкрементального дообучения (warm_start = True, метод retrain_incremental()): при поступлении новых землетрясений из живого фида USGS или по нажатию кнопки «Дообучить модель» на странице /analytics (POST /api/ml/retrain) ансамбль достраивает 25 новых деревьев поверх уже обученных (250 -> 275 -> 300) и фиксирует новую версию чекпоинта (v2.0, v2.1...) в таблице БД model_checkpoints.")
    add_figure(doc, "fig5_geomap.png", "Рисунок 4 — Глобальная карта 10 738 событий USGS и распределение по макрорегионам", width_cm=15.0)

    # Глава 4
    add_chapter_heading(doc, "4. Разработка информационной системы")
    add_sub_heading(doc, "4.1 Архитектура потокового веб- и десктоп-приложения")
    add_p(doc, "Центральным связующим узлом является KafkaLikeBroker (app/stream_broker.py), обслуживающий топики iss_telemetry и seismic_alerts. К нему подключены веб-сервер FastAPI (SSE-поток /api/stream/events) и десктопный клиент PyQt6 (рисунок 5).")
    add_figure(doc, "fig4_architecture.png", "Рисунок 5 — Архитектура потоковой системы GeoStream ML", width_cm=14.0)

    add_sub_heading(doc, "4.2 Таблица пользователей и роли")
    add_table(
        doc,
        "Таблица 4 — Ролевая модель доступа",
        ["Логин", "Роль", "Доступные функции"],
        [
            ["admin", "admin", "Поток МКС, ML-прогноз, пространственный SQL, аналитика"],
            ["analyst1", "analyst", "Поток МКС, ML-прогноз, пространственный SQL, аналитика"],
            ["viewer1", "viewer", "Живой поток МКС (SSE), ML-прогноз магнитуды"],
        ],
    )

    add_sub_heading(doc, "4.3 Веб-интерфейс, интерактивная карта Leaflet и поток SSE")
    add_p(doc, "На главной странице (index.html, рисунок 6) размещена интерактивная карта мира на базе Leaflet.js с траекторией орбиты МКС (L.polyline), маркерами глобальных событий USGS, переключателем тепловой карты (Leaflet.heat) и кнопкой опроса живого фида USGS. Клик в любую точку карты автоматически передаёт координаты в REST API /api/predict и выводит ML-прогноз магнитуды. Ниже отображается таблица живого потока топика iss_telemetry, обновляемая по SSE (/api/stream/events).")
    add_figure(doc, "web_index.png", "Рисунок 6 — Веб-интерфейс интерактивной карты, живого потока МКС и ML-прогноза", width_cm=11.5)

    add_sub_heading(doc, "4.4 Административная панель и пространственный SQL")
    add_p(doc, "Страница /admin (admin.html, рисунок 7) предоставляет конструктор пространственных SQL-запросов по глобальным событиям USGS с отображением сгенерированного SQL-кода.")
    add_figure(doc, "web_admin.png", "Рисунок 7 — Конструктор пространственных SQL-запросов (USGS Global)", width_cm=11.5)

    add_sub_heading(doc, "4.5 Десктопный клиент реального времени на PyQt6 и контейнеризация Docker")
    add_p(doc, "Десктопное приложение (desktop_app.py) использует QTimer (интервал 4 с) для опроса телеметрии МКС и расчёта расстояний через Cython, а также содержит встроенную кликабельную карту мира FigureCanvasQTAgg (рисунок 8), вкладку конструктора SQL (рисунок 9) и аналитику. Для воспроизводимого развёртывания веб-сервиса подготовлены Dockerfile и docker-compose.yml со сборкой Cython-модуля внутри контейнера.")
    add_figure(doc, "desktop_predict.png", "Рисунок 8 — Десктопный клиент PyQt6: встроенная кликабельная карта мира", width_cm=11.0)
    add_figure(doc, "desktop_sql.png", "Рисунок 9 — Десктопный клиент PyQt6: пространственный SQL-конструктор", width_cm=11.0)

    # Глава 5
    add_chapter_heading(doc, "5. Проектная документация и тестирование")
    add_sub_heading(doc, "5.1 Функциональные блоки системы")
    add_table(
        doc,
        "Таблица 5 — Основные модули и маршруты GeoStream ML",
        ["Модуль / Маршрут", "Назначение", "Технология"],
        [
            ["app/geo_fast.pyx", "Расчёт гаверсинусов и кластеризация (ускорение 5.4x)", "Cython + C (nogil)"],
            ["app/stream_broker.py", "Потоковый брокер (Topic/Partition/Offset) и Producer МКС", "Python asyncio + httpx"],
            ["app/ml_model.py", "Обучение и прогноз магнитуды (R² = 0.9227)", "HistGradientBoosting"],
            ["GET /api/stream/events", "Потоковая трансляция телеметрии МКС в реальном времени", "FastAPI SSE"],
            ["POST /api/predict, GET /api/geo-objects", "REST API прогноза и пространственных выборок", "FastAPI JSON"],
            ["desktop_app.py", "Автономный потоковый клиент с QTimer", "PyQt6"],
            ["GET /, POST /predict-web", "Веб-интерфейс потока МКС и прогноза", "FastAPI + Jinja2"],
            ["GET /admin", "Конструктор пространственных SQL-запросов", "admin, analyst"],
            ["GET /analytics", "Сводная статистика по макрорегионам и ML", "Все авторизованные"],
        ],
    )

    add_sub_heading(doc, "5.2 Результаты автоматизированного тестирования")
    add_p(doc, "Тестирование выполнено в pytest (tests/test_app.py): test_global_ml_stream_and_api проверил обучение модели на 10 738 событиях (R² >= 0.85, MAE <= 0.35), публикацию в топик iss_telemetry (/api/stream/tick), эндпоинты /api/predict, /api/map/events и инкрементальное дообучение POST /api/ml/retrain (увеличение max_iter с 250 до 275, переход к версии v2.1); test_spatial_sql_and_cython подтвердил эквивалентность Cython и Python; test_region_summary_and_builder проверил SQL-конструктор. Итог: 3 passed за 10.42 с.")

    # Заключение
    add_structural_heading(doc, "Заключение")
    add_p(doc, "В ходе учебной практики разработана и протестирована потоковая геоинформационная система реального времени GeoStream ML, объединяющая орбитальную телеметрию МКС (NASA ISS), глобальный корпус 10 738 сейсмических событий USGS, Kafka-подобный брокер событий, Cython-ускорение и машинное обучение.")
    add_p(doc, "Модель HistGradientBoostingRegressor достигла коэффициента детерминации R² = 0.9227 (MAE = 0.2401), а Cython-модуль ускорил пространственные расчёты в 5.4 раза. Система реализована в виде веб-сервиса FastAPI с потоком SSE и десктопного клиента на PyQt6.")

    # Список использованных источников
    add_structural_heading(doc, "Список использованных источников")
    sources = [
        "1. СК-СТО-ТР-04-1.005-2015. Требования к оформлению текстовой части ВКР, курсовых работ (проектов), рефератов, контрольных работ, отчетов по практикам, лабораторным работам. — Владивосток: ВГУЭС, 2015. — 45 с.",
        "2. О развитии малого и среднего предпринимательства в Российской Федерации: Федеральный закон от 24.07.2007 № 209-ФЗ // Собрание законодательства РФ. — 2007. — № 31. — Ст. 4006.",
        "3. Friedman J. H. Greedy Function Approximation: A Gradient Boosting Machine // The Annals of Statistics. — 2001. — Vol. 29, No. 5. — P. 1189–1232.",
        "4. Hastie T., Tibshirani R., Friedman J. The Elements of Statistical Learning: Data Mining, Inference, and Prediction. — 2nd ed. — New York: Springer, 2009. — 745 p.",
        "5. Рашка С., Мирджалили В. Python и машинное обучение: машинное и глубокое обучение с использованием Python, scikit-learn и TensorFlow 2. — 3-е изд. — СПб.: Диалектика, 2020. — 848 с.",
        "6. Крепс Н., Нарра М. Apache Kafka. Потоковая обработка и анализ данных. — СПб.: Питер, 2021. — 480 с.",
        "7. Смит К. Cython. Производительность C в Python. — М.: ДМК Пресс, 2016. — 256 с.",
        "8. USGS Earthquake Hazards Program — Real-Time GeoJSON & CSV Feeds [Электронный ресурс]. — Режим доступа: https://earthquake.usgs.gov/earthquakes/feed/ (дата обращения: 11.12.2026).",
        "9. Where The ISS At? — Real-Time Orbital Telemetry REST API [Электронный ресурс]. — Режим доступа: https://api.wheretheiss.at/v1/satellites/25544 (дата обращения: 11.12.2026).",
        "10. FastAPI & Starlette Server-Sent Events Documentation [Электронный ресурс]. — Режим доступа: https://fastapi.tiangolo.com/ (дата обращения: 11.12.2026).",
        "11. Leaflet — An Open-Source JavaScript Library for Interactive Maps [Электронный ресурс]. — Режим доступа: https://leafletjs.com/ (дата обращения: 11.12.2026).",
        "12. PyQt6 & Docker Official Documentation [Электронный ресурс]. — Режим доступа: https://docs.docker.com/ (дата обращения: 11.12.2026).",
    ]
    for s in sources:
        add_p(doc, s, WD_ALIGN_PARAGRAPH.JUSTIFY, 0, size=12, space_after=3)

    # Приложение А
    add_structural_heading(doc, "Приложение А. Листинг ключевых модулей программного кода")
    add_code_block(
        doc,
        "Листинг А.1 — Cython-модуль пространственного ускорения (app/geo_fast.pyx)",
        (BASE_DIR / "app" / "geo_fast.pyx").read_text(encoding="utf-8"),
    )
    add_code_block(
        doc,
        "Листинг А.2 — Потоковый брокер событий (app/stream_broker.py)",
        (BASE_DIR / "app" / "stream_broker.py").read_text(encoding="utf-8")[:2600],
    )
    add_code_block(
        doc,
        "Листинг А.3 — Фрагмент ML-модуля (app/ml_model.py)",
        (BASE_DIR / "app" / "ml_model.py").read_text(encoding="utf-8")[:2200],
    )
    add_code_block(
        doc,
        "Листинг А.4 — Потоковый SSE-эндпоинт реального времени (app/main.py)",
        (BASE_DIR / "app" / "main.py").read_text(encoding="utf-8")[2600:5400],
    )
    add_code_block(
        doc,
        "Листинг А.5 — Автоматические тесты (tests/test_app.py)",
        (BASE_DIR / "tests" / "test_app.py").read_text(encoding="utf-8")[:1600],
    )

    doc.save(OUTPUT_DOCX)
    print("Saved report:", OUTPUT_DOCX)


if __name__ == "__main__":
    build_report()
