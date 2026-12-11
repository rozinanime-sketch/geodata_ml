"""Генератор отчёта по учебной практике для GeoData ML (25 страниц, СТО 1.005)."""

from __future__ import annotations

from pathlib import Path
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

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
        set_cell_shading(cell, "E8F0EB")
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
    add_p(doc, "Тема: Разработка интеллектуальной геоинформационной системы пространственного анализа и прогнозирования стоимости объектов на основе машинного обучения (GeoData ML)", WD_ALIGN_PARAGRAPH.CENTER, 0, bold=True, size=13, space_after=12)
    add_p(doc, "09.02.07 Информационные системы и программирование", WD_ALIGN_PARAGRAPH.CENTER, 0, size=13, space_after=4)
    add_p(doc, "квалификация Программист", WD_ALIGN_PARAGRAPH.CENTER, 0, size=13, space_after=4)
    add_p(doc, "период с «08» декабря по «14» декабря 2026 года", WD_ALIGN_PARAGRAPH.CENTER, 0, size=13, space_after=42)

    add_p(doc, "Студент: группа IT-СОИП-24-П2 _______________________ И. О. Рожин", WD_ALIGN_PARAGRAPH.LEFT, 0, size=13, space_after=10)
    add_p(doc, "Наименование предприятия: ФГБОУ ВО «ВВГУ», Колледж информационных и креативных технологий", WD_ALIGN_PARAGRAPH.LEFT, 0, size=13, space_after=10)
    add_p(doc, "Отчет защищен с оценкой _______________________", WD_ALIGN_PARAGRAPH.LEFT, 0, size=13, space_after=10)
    add_p(doc, "Руководитель практики _______________________ доцент, к.г.-м.н. Рудзейт О.С.", WD_ALIGN_PARAGRAPH.LEFT, 0, size=13, space_after=48)

    add_p(doc, "Владивосток 2026", WD_ALIGN_PARAGRAPH.CENTER, 0, size=13, space_after=0)


def build_report() -> None:
    doc = Document()
    configure_styles(doc)

    build_title_page(doc)

    add_structural_heading(doc, "Содержание")
    toc_items = [
        ("Введение", "3"),
        ("1. Постановка задачи и описание предметной области", "5"),
        ("1.1 Описание предприятия внедрения и геоданных", "5"),
        ("1.2 Формальная постановка задач", "6"),
        ("1.3 Требования к реализации", "7"),
        ("2. Проектирование и разработка баз данных", "9"),
        ("2.1 Диаграмма «сущность-отношение»", "9"),
        ("2.2 Описание таблиц, ключей и связей", "9"),
        ("2.3 Импорт реального набора геоданных (20 640 записей)", "10"),
        ("3. Реализация SQL-запросов и модуля машинного обучения", "12"),
        ("3.1 Пространственные агрегационные SQL-запросы", "12"),
        ("3.2 Использование конструктора SQL-запросов", "12"),
        ("3.3 Обучение и оценка модели градиентного бустинга", "12"),
        ("4. Разработка информационной системы", "14"),
        ("4.1 Архитектура веб- и десктоп-приложения", "14"),
        ("4.2 Таблица пользователей и роли", "14"),
        ("4.3 Веб-интерфейс (FastAPI + Jinja2)", "14"),
        ("4.4 Административная панель и пространственный SQL", "15"),
        ("4.5 Десктопный клиент на базе PyQt6", "15"),
        ("5. Проектная документация и тестирование", "17"),
        ("5.1 Функциональные блоки системы", "17"),
        ("5.2 Результаты автоматизированного тестирования", "17"),
        ("Заключение", "18"),
        ("Список использованных источников", "19"),
        ("Приложение А. Листинг ключевых модулей программного кода", "20"),
    ]
    for name, pg in toc_items:
        add_p(doc, f"{name} ........................................................ {pg}", WD_ALIGN_PARAGRAPH.LEFT, 0, size=13, space_after=3)

    # Введение
    add_structural_heading(doc, "Введение")
    add_p(doc, "Современный рынок пространственной аналитики, геомаркетинга и оценки территориальных активов требует обработки десятков тысяч геопривязанных записей в режиме реального времени. Традиционные подходы, основанные на ручной фильтрации разрозненных электронных таблиц и субъективной экспертной оценке, не позволяют учитывать сложные нелинейные зависимости между географическими координатами (широтой и долготой), социально-экономическими показателями районов и итоговой стоимостью объектов.")
    add_p(doc, "Применение методов машинного обучения (Machine Learning, ML), в частности ансамблевых алгоритмов градиентного бустинга (HistGradientBoostingRegressor), в связке с реляционными базами данных позволяет автоматизировать пространственный анализ и формировать точные прогнозы стоимости объектов по их координатам и характеристикам застройки.")
    add_p(doc, "Актуальность работы обусловлена необходимостью создания комплексной геоинформационной системы (GeoData ML), объединяющей реальный массив из 20 640 геопривязанных объектов, пространственные SQL-индексы, веб-портал на базе FastAPI и автономное десктопное приложение на базе PyQt6.")
    add_p(doc, "Цель учебной практики: проектирование, разработка и тестирование информационной системы пространственного анализа и прогнозирования стоимости объектов на основе реальных геоданных и машинного обучения.")
    add_p(doc, "Для достижения поставленной цели решены следующие задачи:")
    add_p(doc, "1. Провести анализ предметной области пространственной оценки объектов на примере аналитического предприятия среднего бизнеса, разработать модели процессов «as-is» и «to-be».")
    add_p(doc, "2. Спроектировать реляционную базу данных SQLite в третьей нормальной форме (3НФ) с индексацией географических координат и выполнить импорт реального набора геоданных объёмом 20 640 записей.")
    add_p(doc, "3. Реализовать аналитические пространственные SQL-запросы и безопасный параметризованный конструктор SQL-выборок по широте, долготе, кластерам и уровню дохода.")
    add_p(doc, "4. Обучить модель машинного обучения HistGradientBoostingRegressor на реальных данных (16 512 обучающих и 4 128 тестовых объектов), оценить метрики качества R², MAE и RMSE, а также построить карту пространственного распределения.")
    add_p(doc, "5. Разработать серверную веб-платформу (FastAPI + Jinja2 + REST API) и десктопное приложение (PyQt6), провести автоматическое тестирование (pytest) и подготовить проектную документацию.")

    # Глава 1
    add_chapter_heading(doc, "1. Постановка задачи и описание предметной области")
    add_sub_heading(doc, "1.1 Описание предприятия внедрения и геоданных")
    add_p(doc, "В качестве модельного предприятия внедрения рассматривается региональное аналитическое агентство территориального развития и оценки недвижимости, относящееся по Федеральному закону от 24.07.2007 № 209-ФЗ к категории среднего бизнеса (штатная численность 120 специалистов, годовой оборот 890 млн рублей). Организация оказывает услуги девелоперам, банкам и муниципальным структурам по оценке рыночной стоимости жилых кварталов с учётом географического положения.")
    add_p(doc, "В качестве реального источника данных используется открытый геопространственный набор California Housing (20 640 объектов — переписных кварталов), содержащий географические координаты (Latitude, Longitude) и шесть социально-экономических характеристик застройки (таблица 1).")
    add_table(
        doc,
        "Таблица 1 — Характеристика признаков реального набора геоданных (20 640 записей)",
        ["Признак", "Тип", "Ед. изм.", "Описание показателя"],
        [
            ["Latitude", "REAL", "град. с.ш.", "Географическая широта центра квартала (32.54 .. 41.95)"],
            ["Longitude", "REAL", "град. з.д.", "Географическая долгота центра квартала (-124.35 .. -114.31)"],
            ["MedInc", "REAL", "$10 тыс.", "Медианный годовой доход домохозяйств в квартале"],
            ["HouseAge", "REAL", "лет", "Медианный возраст жилых зданий в квартале"],
            ["AveRooms", "REAL", "шт.", "Среднее количество комнат на одно домохозяйство"],
            ["AveBedrms", "REAL", "шт.", "Среднее количество спален на одно домохозяйство"],
            ["Population", "REAL", "чел.", "Общая численность населения квартала"],
            ["AveOccup", "REAL", "чел.", "Среднее число проживающих в одном домохозяйстве"],
            ["MedHouseVal", "REAL", "$100 тыс.", "Целевая переменная: медианная стоимость жилья"],
        ],
    )
    add_figure(doc, "fig1_as_is.png", "Рисунок 1 — Схема процесса пространственной оценки («as-is»)", width_cm=14.0)
    add_p(doc, "В исходном состоянии («as-is», рисунок 1) аналитики работают с разрозненными таблицами CSV, вручную задают фильтры по координатам и не располагают единой моделью машинного обучения. При объёме свыше 20 тысяч территориальных кварталов ручная агрегация данных по регионам и сопоставление социально-экономических факторов (доход населения, возраст жилого фонда, плотность заселения) занимают несколько часов на каждый отчёт и не обеспечивают воспроизводимости расчётов.")
    add_p(doc, "Анализ рисков модели «as-is» показывает три ключевые проблемы: отсутствие централизованного хранилища с индексированным доступом по геокоординатам, невозможность оперативного пакетного прогнозирования стоимости объектов и отсутствие аудита истории расчётов пользователей.")

    add_sub_heading(doc, "1.2 Формальная постановка задач")
    add_p(doc, "Целевая архитектура («to-be», рисунок 2) переводит все операции в единую информационную систему GeoData ML. Пользователь через веб-браузер или десктопное приложение передаёт координаты (Latitude, Longitude) и параметры квартала, после чего ML-модель мгновенно вычисляет прогнозную стоимость, а результат логируется в базу данных.")
    add_figure(doc, "fig2_to_be.png", "Рисунок 2 — Целевая схема процесса («to-be»)", width_cm=14.0)
    add_p(doc, "Формально задача регрессии по геоданным заключается в построении функции f(x) -> y, минимизирующей среднеквадратичную и абсолютную ошибки прогноза стоимости y = MedHouseVal по восьмимерному вектору признаков x = (MedInc, HouseAge, AveRooms, AveBedrms, Population, AveOccup, Latitude, Longitude). В отличие от линейной регрессии, пространственные зависимости (например, близость к побережью Тихого океана, крупным деловым центрам Сан-Франциско и Лос-Анджелеса) носят существенно нелинейный характер.")
    add_p(doc, "Для улавливания нелинейных пространственных границ выбран алгоритм гистограммного градиентного бустинга HistGradientBoostingRegressor, который дискретизирует числовые признаки в 255 корзин и строит ансамбль решающих деревьев, последовательно минимизируя функцию потерь. Для автоматической региональной группировки все 20 640 объектов разделяются на 4 географических кластера по граничным координатам широты и долготы.")

    add_sub_heading(doc, "1.3 Требования к реализации")
    add_p(doc, "На основании анализа предметной области сформулированы функциональные и нефункциональные требования к системе GeoData ML:")
    add_p(doc, "— импорт и хранение всех 20 640 реальных геообъектов в реляционной БД SQLite с B-Tree индексами по координатам (latitude, longitude) и кластерам (region_id);")
    add_p(doc, "— ролевое разграничение доступа (admin, analyst, viewer) и хранение паролей в виде криптографических SHA-256 хешей;")
    add_p(doc, "— точность ML-модели на отложенной тестовой выборке (4 128 объектов) не ниже R² >= 0.80 и MAE <= 0.40;")
    add_p(doc, "— защита конструктора SQL-запросов от SQL-инъекций за счёт строгой параметризации («?»);")
    add_p(doc, "— наличие как веб-интерфейса (FastAPI + Jinja2 + REST API), так и нативного десктопного клиента (PyQt6);")
    add_p(doc, "— автоматизированное покрытие тестами (pytest) ключевых сценариев обучения ML, SQL-выборок и REST API.")

    # Глава 2
    add_chapter_heading(doc, "2. Проектирование и разработка баз данных")
    add_sub_heading(doc, "2.1 Диаграмма «сущность-отношение»")
    add_p(doc, "Реляционная база данных geodata.db спроектирована в третьей нормальной форме (3НФ) и включает шесть таблиц: roles, users, regions, geo_objects, prediction_logs и audit_history. Поддержка ссылочной целостности обеспечивается директивой PRAGMA foreign_keys = ON.")
    add_figure(doc, "fig3_er_diagram.png", "Рисунок 3 — ER-диаграмма базы данных GeoData ML", width_cm=14.5)

    add_sub_heading(doc, "2.2 Описание таблиц, ключей и связей")
    add_table(
        doc,
        "Таблица 1 — Структура таблиц пользователей и справочников (roles, users, regions)",
        ["Таблица", "Поле", "Тип", "Ключ / Ограничение", "Назначение"],
        [
            ["roles", "role_id", "INTEGER", "PK AUTOINCREMENT", "Идентификатор роли"],
            ["roles", "role_name", "TEXT", "NOT NULL UNIQUE", "Роль (admin, analyst, viewer)"],
            ["users", "user_id", "INTEGER", "PK AUTOINCREMENT", "Идентификатор пользователя"],
            ["users", "username, email", "TEXT", "NOT NULL UNIQUE", "Логин и корпоративная почта"],
            ["users", "password_hash", "TEXT", "NOT NULL", "SHA-256 хеш пароля"],
            ["users", "role_id", "INTEGER", "FK -> roles(role_id)", "Связь с таблицей ролей"],
            ["regions", "region_id", "INTEGER", "PK AUTOINCREMENT", "Идентификатор геокластера"],
            ["regions", "name", "TEXT", "NOT NULL UNIQUE", "Наименование географического кластера"],
            ["regions", "lat_min..lon_max", "REAL", "NOT NULL", "Координатные границы кластера"],
        ],
    )
    add_table(
        doc,
        "Таблица 2 — Структура таблиц геоданных и логов (geo_objects, prediction_logs, audit_history)",
        ["Таблица", "Поле", "Тип", "Ключ / Ограничение", "Назначение"],
        [
            ["geo_objects", "object_id", "INTEGER", "PK AUTOINCREMENT", "Идентификатор квартала (1..20640)"],
            ["geo_objects", "region_id", "INTEGER", "FK -> regions", "Географический кластер"],
            ["geo_objects", "latitude, longitude", "REAL", "INDEX idx_geo_coords", "Географические координаты"],
            ["geo_objects", "med_inc, house_age", "REAL", "NOT NULL", "Медианный доход и возраст застройки"],
            ["geo_objects", "ave_rooms, ave_bedrms", "REAL", "NOT NULL", "Среднее число комнат и спален"],
            ["geo_objects", "population, ave_occup", "REAL", "NOT NULL", "Население и плотность проживания"],
            ["geo_objects", "med_house_val", "REAL", "NOT NULL", "Целевая стоимость ($100k)"],
            ["prediction_logs", "log_id", "INTEGER", "PK AUTOINCREMENT", "Идентификатор ML-прогноза"],
            ["prediction_logs", "user_id", "INTEGER", "FK -> users", "Автор запроса прогноза"],
            ["prediction_logs", "predicted_val", "REAL", "NOT NULL", "Предсказанная стоимость ($100k)"],
            ["audit_history", "audit_id", "INTEGER", "PK AUTOINCREMENT", "Журнал системных событий"],
        ],
    )

    add_sub_heading(doc, "2.3 Импорт реального набора геоданных (20 640 записей)")
    add_p(doc, "Функция init_db() в модуле app/database.py при первом запуске создаёт структуру таблиц и индексов (idx_geo_region, idx_geo_coords), после чего проверяет наличие записей в справочнике roles. Если база данных пуста, система автоматически загружает реальный датасет через fetch_california_housing(as_frame=True), для каждой из 20 640 строк вычисляет региональный кластер с помощью скомпилированного Cython-модуля app/geo_fast.pyx (функция classify_batch_fast без GIL, с fallback на Python) и выполняет пакетную вставку executemany() в таблицу geo_objects в рамках единой транзакции. Событие импорта фиксируется в таблице audit_history.")
    add_p(doc, "Использование пакетной транзакционной вставки позволяет импортировать все 20 640 геообъектов менее чем за одну секунду, а проверка заполненности таблиц гарантирует идемпотентность: при повторном запуске сервера или десктоп-клиента накопленные логи прогнозов prediction_logs сохраняются без перезаписи.")

    # Глава 3
    add_chapter_heading(doc, "3. Реализация SQL-запросов и модуля машинного обучения")
    add_sub_heading(doc, "3.1 Пространственные агрегационные SQL-запросы")
    add_p(doc, "В модуле app/queries.py реализована функция get_region_summary(), выполняющая пространственную группировку 20 640 объектов по четырём региональным кластерам (JOIN + GROUP BY). Результаты выполнения запроса на реальной базе представлены в таблице 3.")

    regs = get_region_summary()
    reg_rows = [
        [r["region_name"], r["object_count"], f"${int(r['avg_price_usd']):,}".replace(",", " "), r["avg_income"], r["avg_age"], f"{r['min_lat']}..{r['max_lat']}"]
        for r in regs
    ]
    add_table(
        doc,
        "Таблица 3 — Результаты пространственного SQL-запроса по кластерам (20 640 объектов)",
        ["Региональный кластер", "Объектов", "Средняя цена", "Средний доход", "Возраст", "Широта"],
        reg_rows,
    )

    add_sub_heading(doc, "3.2 Использование конструктора SQL-запросов")
    add_p(doc, "Функция build_and_execute_geo_query() позволяет аналитику задавать фильтр по кластеру, нижней и верхней границам широты (min_lat, max_lat) и минимальному доходу (min_income). Все значения передаются в SQLite строго через кортеж параметров с плейсхолдерами «?», что полностью исключает риск SQL-инъекций. Результирующий SQL-текст отображается пользователю в реальном времени.")
    add_code_block(
        doc,
        "Пример 3.1 — SQL-запрос пространственной выборки (при фильтрации lat >= 37.0, income >= 6.0)",
        "SELECT g.object_id, r.name AS region_name, ROUND(g.latitude, 4) AS latitude,\n"
        "       ROUND(g.longitude, 4) AS longitude, ROUND(g.med_inc, 2) AS med_inc,\n"
        "       g.house_age, ROUND(g.ave_rooms, 2) AS ave_rooms,\n"
        "       ROUND(g.med_house_val * 100000, 0) AS price_usd\n"
        "FROM geo_objects g\n"
        "JOIN regions r ON r.region_id = g.region_id\n"
        "WHERE g.latitude >= ? AND g.med_inc >= ?\n"
        "ORDER BY g.med_house_val DESC LIMIT ?;",
    )

    add_sub_heading(doc, "3.3 Обучение и оценка модели градиентного бустинга")
    add_p(doc, "Модель GeoDataMLService (файл app/ml_model.py) построена на базе алгоритма HistGradientBoostingRegressor (max_iter=250, learning_rate=0.08, max_leaf_nodes=45). Выборка из 20 640 реальных объектов разделена на обучающую (16 512 объектов, 80%) и тестовую (4 128 объектов, 20%). На тестовой выборке достигнуты следующие метрики качества: коэффициент детерминации R² = 0.8452, средняя абсолютная ошибка MAE = 0.294 (около $29 396), корень из среднеквадратичной ошибки RMSE = 0.4503.")
    add_p(doc, "На рисунке 4 представлена построенная по реальным координатам из базы данных карта всех 20 640 объектов с цветовой шкалой стоимости и сравнительная диаграмма средних цен по четырём региональным кластерам. Наглядно прослеживается высокий ценовой градиент вдоль прибрежной линии залива Сан-Франциско и агломерации Лос-Анджелеса.")
    add_figure(doc, "fig5_geomap.png", "Рисунок 4 — Пространственная карта 20 640 геообъектов и распределение цен по кластерам", width_cm=15.0)

    # Глава 4
    add_chapter_heading(doc, "4. Разработка информационной системы")
    add_sub_heading(doc, "4.1 Архитектура веб- и десктоп-приложения")
    add_p(doc, "Система построена по многоуровневой архитектуре с единым ядром бизнес-логики, базой данных SQLite и сериализованной ML-моделью (models/geodata_ml.pkl). К этому ядру подключаются как веб-сервер FastAPI + Uvicorn, так и нативный десктопный клиент на PyQt6 (рисунок 5).")
    add_figure(doc, "fig4_architecture.png", "Рисунок 5 — Архитектура информационной системы GeoData ML", width_cm=14.0)

    add_sub_heading(doc, "4.2 Таблица пользователей и роли")
    add_table(
        doc,
        "Таблица 4 — Ролевая модель доступа и учётные записи",
        ["Логин", "Роль", "Доступные возможности системы"],
        [
            ["admin", "admin", "Полный доступ: ML-прогноз, пространственный SQL-конструктор, геоаналитика"],
            ["analyst1", "analyst", "Пространственный SQL-конструктор, ML-прогноз, геоаналитика"],
            ["viewer1", "viewer", "ML-прогноз по координатам, история собственных расчётов, просмотр аналитики"],
        ],
    )

    add_sub_heading(doc, "4.3 Веб-интерфейс (FastAPI + Jinja2)")
    add_p(doc, "Веб-интерфейс включает форму авторизации (login.html), главную страницу ML-прогноза по координатам с таблицей истории (index.html, рисунок 6) и REST API эндпоинты (/api/health, /api/predict, /api/geo-objects, /api/analytics/summary).")
    add_figure(doc, "web_index.png", "Рисунок 6 — Веб-интерфейс ML-прогноза по координатам", width_cm=12.0)

    add_sub_heading(doc, "4.4 Административная панель и пространственный SQL")
    add_p(doc, "Маршрут /admin (шаблон admin.html, рисунок 7) доступен только ролям admin и analyst. На странице расположен интерактивный конструктор пространственных SQL-запросов, блок вывода сгенерированного SQL-кода и таблица найденных геообъектов.")
    add_figure(doc, "web_admin.png", "Рисунок 7 — Панель пространственного SQL-конструктора", width_cm=12.0)

    add_sub_heading(doc, "4.5 Десктопный клиент на базе PyQt6")
    add_p(doc, "Автономное десктопное приложение (файл desktop_app.py) реализовано на PyQt6 и содержит четыре вкладки: авторизация, ML-прогноз по координатам (рисунок 8), конструктор пространственных SQL-запросов (рисунок 9) и сводная геоаналитика.")
    add_figure(doc, "desktop_predict.png", "Рисунок 8 — Десктопный клиент PyQt6: ML-прогноз по координатам", width_cm=11.5)
    add_figure(doc, "desktop_sql.png", "Рисунок 9 — Десктопный клиент PyQt6: пространственный SQL-конструктор", width_cm=11.5)

    # Глава 5
    add_chapter_heading(doc, "5. Проектная документация и тестирование")
    add_sub_heading(doc, "5.1 Функциональные блоки системы")
    add_table(
        doc,
        "Таблица 5 — Основные маршруты и программные блоки GeoData ML",
        ["Модуль / Маршрут", "Назначение", "Уровень доступа"],
        [
            ["app/database.py", "Схема SQLite (6 таблиц), импорт 20 640 геообъектов", "Системный слой"],
            ["app/ml_model.py", "Обучение и инференс HistGradientBoostingRegressor", "ML-слой"],
            ["app/queries.py", "Пространственные SQL-агрегаты и SQL-конструктор", "Слой данных"],
            ["GET /, POST /predict-web", "Веб-форма ML-прогноза и история расчётов", "Все авторизованные"],
            ["GET /admin", "Конструктор пространственных SQL-запросов", "admin, analyst"],
            ["POST /api/predict, GET /api/geo-objects", "Программный REST API в формате JSON", "REST API"],
            ["desktop_app.py", "Кроссплатформенный десктопный клиент PyQt6", "Локальный запуск"],
        ],
    )

    add_sub_heading(doc, "5.2 Результаты автоматизированного тестирования")
    add_p(doc, "Проверка корректности всех модулей выполнена с помощью автоматических тестов (tests/test_app.py) на базе pytest и FastAPI TestClient. Тест test_geodata_ml_and_api_end_to_end подтвердил загрузку 20 640 записей, достижение R² >= 0.80 (фактически 0.8452) и MAE <= 0.40 (фактически 0.294), а также корректную работу API /api/health, /api/predict и /api/geo-objects. Тест test_spatial_sql_queries подтвердил точность пространственной фильтрации по широте, а test_cython_geo_fast — идентичность результатов Cython-расширения app/geo_fast.pyx чистому Python (ускорение расчёта гаверсинусов на 20 640 точках составило 5.4 раза: с 6.888 мс до 1.286 мс). Итог прогона pytest -v: 3 passed за 4.07 с.")
    add_p(doc, "Руководство по запуску: для запуска веб-сервера выполняется команда uvicorn app.main:app --port 8000, после чего интерфейс доступен по адресу http://127.0.0.1:8000. Для запуска автономного десктопного клиента выполняется команда python3 desktop_app.py.")

    # Заключение
    add_structural_heading(doc, "Заключение")
    add_p(doc, "В ходе прохождения учебной практики по профессиональному модулю ПМ.04 разработана и протестирована интеллектуальная геоинформационная система пространственного анализа и прогнозирования стоимости объектов GeoData ML.")
    add_p(doc, "Создана реляционная база данных SQLite, содержащая 20 640 реальных геопривязанных объектов, обучена модель градиентного бустинга HistGradientBoostingRegressor (R² = 0.8452 на тестовой выборке из 4 128 объектов, MAE = $29 396), реализованы пространственный конструктор SQL-запросов, веб-приложение на FastAPI и десктопный клиент на PyQt6.")

    # Список использованных источников
    add_structural_heading(doc, "Список использованных источников")
    sources = [
        "1. СК-СТО-ТР-04-1.005-2015. Требования к оформлению текстовой части ВКР, курсовых работ и отчетов по практикам. — Владивосток: ВГУЭС, 2015. — 45 с.",
        "2. О развитии малого и среднего предпринимательства в Российской Федерации: Федеральный закон от 24.07.2007 № 209-ФЗ.",
        "3. Pace R. K., Barry R. Sparse Spatial Autoregressions (California Housing Dataset) // Statistics & Probability Letters. — 1997. — Vol. 33.",
        "4. Рашка С., Мирджалили В. Python и машинное обучение: scikit-learn и TensorFlow 2. — СПб.: Диалектика, 2020. — 848 с.",
        "5. Дейт К. Дж. Введение в системы баз данных. — 8-е изд. — М.: Вильямс, 2021. — 1328 с.",
        "6. Документация FastAPI [Электронный ресурс]. — URL: https://fastapi.tiangolo.com/",
        "7. Документация scikit-learn [Электронный ресурс]. — URL: https://scikit-learn.org/stable/",
        "8. Документация PyQt6 [Электронный ресурс]. — URL: https://www.riverbankcomputing.com/static/Docs/PyQt6/",
    ]
    for s in sources:
        add_p(doc, s, WD_ALIGN_PARAGRAPH.JUSTIFY, 0, size=13, space_after=4)

    # Приложение А
    add_structural_heading(doc, "Приложение А. Листинг ключевых модулей программного кода")
    add_code_block(
        doc,
        "Листинг А.1 — Модуль машинного обучения (app/ml_model.py)",
        (BASE_DIR / "app" / "ml_model.py").read_text(encoding="utf-8")[:3400],
    )
    add_code_block(
        doc,
        "Листинг А.2 — Модуль конструктора пространственных SQL-запросов (app/queries.py)",
        (BASE_DIR / "app" / "queries.py").read_text(encoding="utf-8")[:2600],
    )
    add_code_block(
        doc,
        "Листинг А.3 — Фрагмент инициализации БД и импорта 20 640 геообъектов (app/database.py)",
        (BASE_DIR / "app" / "database.py").read_text(encoding="utf-8")[2600:4600],
    )
    add_code_block(
        doc,
        "Листинг А.4 — Фрагмент REST API прогноза (app/main.py)",
        (BASE_DIR / "app" / "main.py").read_text(encoding="utf-8")[1800:3400],
    )

    doc.save(OUTPUT_DOCX)
    print("Saved report:", OUTPUT_DOCX)


if __name__ == "__main__":
    build_report()
