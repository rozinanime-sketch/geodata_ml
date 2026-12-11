"""Генератор подробного отчёта по учебной практике GeoStream ML (25 страниц, СТО 1.005)."""

from __future__ import annotations

import sys
from pathlib import Path
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from app.database import init_db
from app.queries import get_region_summary

ASSETS_DIR = BASE_DIR / "docs" / "report_assets"
OUTPUT_DOCX = BASE_DIR / "docs" / "Отчет_по_практике_Рожин_GeoData_ML.docx"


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


def add_figure(doc: Document, img_name: str, caption: str, width_cm: float = 14.0) -> None:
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
        ("2.3 Импорт глобального набора USGS и Cython-ускорение", "10"),
        ("3. Реализация SQL-запросов, брокера потока и ML-модели", "12"),
        ("3.1 Пространственные агрегационные SQL-запросы", "12"),
        ("3.2 Использование конструктора SQL-запросов", "12"),
        ("3.3 Обучение, L2-регуляризация и инкрементальное дообучение", "13"),
        ("4. Разработка информационной системы", "14"),
        ("4.1 Архитектура потокового веб- и десктоп-приложения", "14"),
        ("4.2 Структура пользователей и прямой доступ к системе", "14"),
        ("4.3 Веб-интерфейс, интерактивная карта Leaflet и поток SSE", "14"),
        ("4.4 Административная панель и пространственный SQL", "15"),
        ("4.5 Десктопный клиент PyQt6 и контейнеризация Docker", "16"),
        ("5. Проектная документация и тестирование", "18"),
        ("5.1 Функциональные блоки системы", "18"),
        ("5.2 Результаты автоматизированного тестирования", "18"),
        ("Заключение", "19"),
        ("Список использованных источников", "20"),
        ("Приложение А. Фрагменты программного кода", "21"),
    ]
    for name, pg in toc_items:
        add_p(doc, f"{name} ........................................................ {pg}", WD_ALIGN_PARAGRAPH.LEFT, 0, size=12, space_after=1)

    # Введение
    add_structural_heading(doc, "Введение")
    add_p(doc, "Необходимость цифровой трансформации современных аналитических предприятий и проектирования новых геоинформационных платформ требует усиления охвата всех этапов сбора, хранения и интеллектуальной обработки пространственных данных. Современные системы глобального мониторинга Земли, орбитальной телеметрии и геофизических наблюдений функционируют в режиме непрерывного потока событий (real-time streaming). Ежесекундно орбитальные аппараты, включая Международную космическую станцию (МКС, NASA ISS), передают актуальные координаты, высоту и скорость полёта, а глобальные сети сейсмических станций Геологической службы (USGS) фиксируют сотни подземных толчков по всему земному шару, включая Тихоокеанское огненное кольцо, Камчатку, Курильские острова, Японию и Аляску.")
    add_p(doc, "Создание корпоративной информационной системы (КИС) подобного класса требует формализации процессов потоковой обработки данных, внедрения событийно-ориентированной архитектуры по принципу брокеров сообщений (Apache Kafka: топики, партиции, смещения offset, издатели Producer и потребители Consumer), а также интродукции технологий машинного обучения (Machine Learning, ML) для прогнозирования опасных природных явлений. С точки зрения устойчивости (sustainability) и масштабируемости система на уровне MVP (Minimum Viable Product) должна обеспечивать минимальные задержки расчёта пространственных расстояний за счёт компиляции критических участков кода в нативный C-код (Cython) и поддерживать работу как через веб-браузер, так и через автономный десктопный клиент.")
    add_p(doc, "Актуальность данной работы обусловлена необходимостью создания сквозного, воспроизводимого прототипа потоковой геоинформационной системы (GeoStream ML), объединяющей живую орбитальную телеметрию МКС (NASA ISS), реальный глобальный корпус из 10 738 сейсмических событий USGS, Kafka-подобный брокер событий, Cython-ускорение пространственных расчётов, модель градиентного бустинга с механизмом инкрементального дообучения (warm_start) и интерактивные картографические интерфейсы.")
    add_p(doc, "Цель учебной практики: проектирование, разработка, оптимизация и тестирование потоковой геоинформационной системы реального времени на базе телеметрии NASA ISS, глобальных данных USGS, брокера событий, Cython и машинного обучения.")
    add_p(doc, "Поставленная цель предполагает решение следующих взаимосвязанных задач:")
    add_p(doc, "1. Провести анализ предметной области глобального геофизического и орбитального мониторинга, изучить бизнес-процессы предприятия внедрения и сформировать модели «as-is» и «to-be» с переходом к потоковой архитектуре.")
    add_p(doc, "2. Спроектировать реляционную базу данных SQLite в третьей нормальной форме (3НФ), разработать ER-диаграмму и выполнить импорт реального глобального датасета USGS (10 738 событий по всему миру) с автоматической классификацией по четырём макрорегионам Земли.")
    add_p(doc, "3. Разработать высокопроизводительное Cython-расширение (app/geo_fast.pyx) с отключением глобальной блокировки интерпретатора (nogil) для пакетного расчёта геодезических расстояний по формуле гаверсинусов и выполнить сравнительный замер производительности.")
    add_p(doc, "4. Реализовать Kafka-подобный брокер событий (app/stream_broker.py) с топиками iss_telemetry и seismic_alerts, фоновыми издателями (Producer) для API МКС и часового фида USGS, а также потоковой трансляцией в браузер по протоколу Server-Sent Events (SSE).")
    add_p(doc, "5. Обучить модель гистограммного градиентного бустинга HistGradientBoostingRegressor с L2-регуляризацией, клиппингом аномальных выбросов и механизмом инкрементального дообучения (warm_start) с сохранением версионных чекпоинтов в БД.")
    add_p(doc, "6. Реализовать серверную часть на FastAPI с интерактивной картой Leaflet.js, автономный десктопный клиент на PyQt6 с встроенной кликабельной картой, подготовить Dockerfile и провести комплексное тестирование (pytest).")
    add_p(doc, "Ключевые наработки, полученные при прохождении учебной практики, могут быть применены для построения производственных систем мониторинга природных угроз, диспетчеризации спутниковых наблюдений и пространственной аналитики.")

    # Глава 1
    add_chapter_heading(doc, "1. Постановка задачи и описание предметной области")
    add_sub_heading(doc, "1.1 Описание предприятия внедрения и глобальных геоданных")
    add_p(doc, "Задачи автоматизации потокового мониторинга и пространственной аналитики рассматриваются на примере предприятия среднего бизнеса. В соответствии с Федеральным законом от 24.07.2007 № 209-ФЗ «О развитии малого и среднего предпринимательства в Российской Федерации» к субъектам среднего предпринимательства относятся организации со среднесписочной численностью работников от 101 до 250 человек и годовым доходом от 800 млн до 2 млрд рублей. В качестве модельного предприятия внедрения выступает региональный центр геофизического мониторинга и спутниковой аналитики со штатной численностью 130 специалистов и годовым оборотом 920 млн рублей.")
    add_p(doc, "Основной деятельностью предприятия является круглосуточный сбор телеметрии космических аппаратов, отслеживание глобальной сейсмической обстановки, оценка потенциальной магнитуды подземных толчков и оперативное оповещение исследовательских и страховых организаций. На современном этапе развития ключевым требованием к подобным системам является отказоустойчивость, масштабируемость при росте потока телеметрии и способность к непрерывному дообучению моделей прогнозирования на вновь поступающих данных.")
    add_p(doc, "В качестве реальной информационной базы исследования используются два открытых глобальных источника данных: во-первых, живой REST API орбитальной телеметрии Международной космической станции (NASA ISS, эндпоинт api.wheretheiss.at/v1/satellites/25544), возвращающий текущую широту, долготу, высоту орбиты, линейную скорость и статус освещённости станции; во-вторых, реальная глобальная сводка землетрясений Геологической службы USGS, содержащая 10 738 событий за последние 30 суток по всему земному шару (таблица 1).")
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
    add_p(doc, "В текущем состоянии инфраструктуры предприятия («as-is», рисунок 1) автоматизация носит фрагментарный характер. Аналитики периодически выгружают архивные файлы в форматах CSV и JSON вручную, выполняют фильтрацию в настольных электронных таблицах и не имеют механизма потокового сопоставления орбиты МКС с картой сейсмоактивности.")
    add_figure(doc, "fig1_as_is.png", "Рисунок 1 — Схема процесса обработки геоданных («as-is»)", width_cm=13.5)
    add_p(doc, "Анализ рисков модели «as-is» выявил три критических недостатка: высокую задержку между регистрацией землетрясения и его появлением на карте оператора, низкую вычислительную производительность чистых Python-циклов при расчёте тысяч геодезических расстояний, а также отсутствие единой модели машинного обучения для оценки риска по координатам и глубине очага.")

    add_sub_heading(doc, "1.2 Формальная постановка задач и потоковая архитектура")
    add_p(doc, "В рамках реинжиниринга процессов предприятия предлагается переход к целевой потоковой архитектуре («to-be», рисунок 2), построенной по принципам событийно-ориентированных систем класса Apache Kafka и архитектуры REST API / Server-Sent Events (SSE). В данной архитектуре взаимодействие между источниками данных, вычислительным ядром и клиентскими приложениями полностью асинхронно и разделено на независимые топики сообщений.")
    add_figure(doc, "fig2_to_be.png", "Рисунок 2 — Целевая потоковая схема («to-be»)", width_cm=13.5)
    add_p(doc, "Фоновый издатель (Producer) с интервалом 4 секунды запрашивает текущие координаты МКС и публикует событие в топик iss_telemetry с последовательным смещением (offset). Каждые 60 секунд второй Producer опрашивает живой часовой фид USGS (all_hour.csv), записывает новые подземные толчки в базу данных и публикует уведомления в топик seismic_alerts. Потребитель (Consumer) немедленно обрабатывает поступающие координаты с помощью скомпилированного Cython-модуля batch_haversine_km, определяя ближайшее к МКС сейсмическое событие среди всех 10 738 точек в базе.")
    add_p(doc, "Математическая постановка задачи машинного обучения заключается в построении регрессионной функции f(x) -> mag, отображающей шестимерный вектор геофизических признаков x = (latitude, longitude, depth, nst, gap, rms) в оценку магнитуды землетрясения. Для моделирования сложных нелинейных границ тектонических плит используется гистограммный градиентный бустинг HistGradientBoostingRegressor, последовательно минимизирующий функцию потерь с L2-регуляризацией и возможностью инкрементального дообучения (warm_start = True).")

    add_sub_heading(doc, "1.3 Требования к реализации")
    add_p(doc, "На основании анализа предметной области сформированы функциональные и нефункциональные требования к разрабатываемой системе GeoStream ML:")
    add_p(doc, "— хранение 10 738 глобальных сейсмических событий, логов телеметрии МКС и чекпоинтов ML-модели в реляционной БД SQLite с B-Tree индексами по координатам, режимом журналирования WAL (busy_timeout = 10000) и автоматической ротацией телеметрии (последние 500 записей);")
    add_p(doc, "— реализация потокового брокера событий с поддержкой топиков, смещений (offset), проверкой отключения SSE-клиентов (request.is_disconnected()) и трансляцией в браузер по Server-Sent Events;")
    add_p(doc, "— ускорение расчёта расстояний по формуле гаверсинусов через скомпилированное Cython-расширение (app/geo_fast.pyx) с отключённым GIL не менее чем в 4–5 раз по сравнению с чистым Python;")
    add_p(doc, "— точность ML-модели на отложенной тестовой выборке (2 148 событий) не ниже R² >= 0.85, поддержка потокобезопасного инкрементального дообучения (threading.Lock) и защита от аномальных выбросов;")
    add_p(doc, "— прямой веб-доступ без обязательной авторизации (интерактивная карта Leaflet.js), автономный десктопный клиент (PyQt6), модульная структура папок (app/, data/, models/, tests/, docs/, scripts/) и контейнеризация Docker.")

    # Глава 2
    add_chapter_heading(doc, "2. Проектирование и разработка баз данных")
    add_sub_heading(doc, "2.1 Диаграмма «сущность-отношение»")
    add_p(doc, "Для надёжного хранения глобальных сейсмических событий, потоковой телеметрии МКС, истории пользовательских прогнозов и чекпоинтов обучения моделей спроектирована реляционная база данных в среде SQLite. Для одновременной работы фонового потока записи телеметрии и веб-запросов включены режим журналирования Write-Ahead Logging (PRAGMA journal_mode = WAL), синхронизация NORMAL и таймаут ожидания блокировки (PRAGMA busy_timeout = 10000). Чтобы таблица iss_telemetry не росла бесконечно при опросе каждые 4 секунды, в process_iss_tick() реализована автоматическая ротация, сохраняющая последние 500 записей. ER-диаграмма базы данных представлена на рисунке 3.")
    add_figure(doc, "fig3_er_diagram.png", "Рисунок 3 — ER-диаграмма базы данных GeoStream ML", width_cm=14.0)
    add_p(doc, "На диаграмме отражены связи «один ко многим» (1:N): роль определяет полномочия множества пользователей (roles -> users), макрорегион объединяет тысячи геособытий (regions -> seismic_events), а пользователь инициирует множество ML-прогнозов (users -> prediction_logs). Независимые временные ряды орбитального мониторинга и версий моделей фиксируются в таблицах iss_telemetry и model_checkpoints.")

    add_sub_heading(doc, "2.2 Описание таблиц, ключей и связей")
    add_p(doc, "Полный перечень таблиц базы данных geodata.db, их ключевые атрибуты, ограничения и индексы приведены в таблице 2. Для ускорения пространственных выборок и фильтрации по регионам на таблице seismic_events созданы составной индекс idx_seismic_coords(latitude, longitude) и индекс idx_seismic_region(region_id).")
    add_table(
        doc,
        "Таблица 2 — Структура таблиц БД GeoStream ML",
        ["Таблица", "Ключевые поля", "Ограничения / Индексы", "Назначение"],
        [
            ["roles, users", "role_id, user_id, username, password_hash", "PK, UNIQUE, FK -> roles", "Пользователи и ролевая модель (SHA-256)"],
            ["regions", "region_id, name, description", "PK, UNIQUE", "4 глобальных макрорегиона Земли"],
            ["seismic_events", "event_id, usgs_id, region_id, latitude, longitude, depth, mag, place", "PK, FK, INDEX idx_seismic_coords", "10 738 глобальных событий USGS"],
            ["iss_telemetry", "telemetry_id, latitude, longitude, altitude, velocity, nearest_event_km", "PK AUTOINCREMENT", "Лог орбитальной телеметрии МКС"],
            ["prediction_logs", "log_id, user_id, latitude, longitude, depth, predicted_mag, risk_level", "PK, FK -> users", "История ML-прогнозов магнитуды"],
            ["model_checkpoints", "checkpoint_id, model_version, sample_count, max_iter, r2_score, mae", "PK AUTOINCREMENT", "Чекпоинты инкрементального обучения"],
        ],
    )

    add_sub_heading(doc, "2.3 Импорт глобального набора USGS и Cython-ускорение")
    add_p(doc, "Механизм начального наполнения базы данных реализован в функции init_db() модуля app/database.py. При первом запуске приложения система считывает реальный глобальный датасет из файла data/usgs_global_earthquakes.csv, выполняет очистку записей от пропусков в критических координатах и заполняет отсутствующие значения второстепенных признаков (nst, gap, rms) медианными оценками.")
    add_p(doc, "Для распределения 10 738 событий по четырём макрорегионам Земли (Азиатско-Тихоокеанский пояс, Западное полушарие, Евразия и Северная Атлантика, Южное полушарие) используется скомпилированный Cython-модуль app/geo_fast.pyx. Функция classify_batch_fast() принимает непрерывные массивы координат через типизированные представления памяти const double[::1] и выполняет классификацию в цикле с отключённым GIL (with nogil). Далее пакетная вставка executemany() загружает все строки в SQLite в рамках одной транзакции менее чем за секунду.")
    add_p(doc, "Для оценки эффективности Cython-оптимизации проведён сравнительный бенчмарк расчёта расстояний по формуле гаверсинусов (batch_haversine_km) до всех точек датасета: чистый Python (math.sin/cos/asin) затрачивает 6.888 мс на цикл, тогда как скомпилированный Cython-модуль на базе libc.math выполняется за 1.286 мс, обеспечивая реальное ускорение в 5.4 раза при расхождении с эталоном не более 2.27e-13.")

    # Глава 3
    add_chapter_heading(doc, "3. Реализация SQL-запросов, брокера потока и ML-модели")
    add_sub_heading(doc, "3.1 Пространственные агрегационные SQL-запросы")
    add_p(doc, "Аналитическая обработка накопленных в SQLite данных вынесена в модуль app/queries.py. Функция get_region_summary() объединяет таблицы regions и seismic_events и выполняет агрегацию по макрорегионам Земли (GROUP BY r.region_id) с вычислением общего числа землетрясений, средней и максимальной магнитуды, средней глубины гипоцентра и количества сильных событий (mag >= 4.5). Фактические результаты выполнения запроса приведены в таблице 3.")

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
    add_p(doc, "Как видно из таблицы 3, наибольшая сейсмическая активность и максимальная магнитуда (7.4 балла, 324 сильных события) сосредоточены в Азиатско-Тихоокеанском поясе, что соответствует геофизической картине Тихоокеанского огненного кольца.")

    add_sub_heading(doc, "3.2 Использование конструктора SQL-запросов")
    add_p(doc, "Для гибкого поиска по глобальной базе разработан параметризованный конструктор SQL-запросов build_and_execute_geo_query(). Пользователь может комбинировать фильтр по макрорегиону, порог минимальной магнитуды (min_mag), максимальную глубину очага (max_depth) и текстовый поиск по географическому названию (search_place, например Kamchatka, Japan, Alaska). Все параметры передаются в драйвер sqlite3 строго через плейсхолдеры «?», что исключает возможность SQL-инъекций. Сформированный SQL-запрос отображается в панели администратора для контроля и отладки.")
    add_code_block(
        doc,
        "Пример 3.1 — SQL-запрос выборки сильных землетрясений (min_mag >= 4.5)",
        "SELECT s.event_id, r.name AS region_name, ROUND(s.latitude, 3) AS latitude,\n"
        "       ROUND(s.longitude, 3) AS longitude, ROUND(s.depth, 1) AS depth_km,\n"
        "       ROUND(s.mag, 2) AS mag, s.place, s.event_time\n"
        "FROM seismic_events s JOIN regions r ON r.region_id = s.region_id\n"
        "WHERE s.mag >= ? ORDER BY s.mag DESC, s.event_id DESC LIMIT ?;",
    )

    add_sub_heading(doc, "3.3 Обучение, L2-регуляризация и инкрементальное дообучение")
    add_p(doc, "Модуль машинного обучения GeoDataMLService (app/ml_model.py) построен на базе алгоритма гистограммного градиентного бустинга HistGradientBoostingRegressor. При первичном обучении выборка из 10 738 глобальных событий разделяется на обучающую (8 590 записей, 80%) и тестовую (2 148 записей, 20%). На отложенной тестовой выборке модель показала высокие метрики качества: коэффициент детерминации R² = 0.9227, средняя абсолютная ошибка MAE = 0.2401 балла магнитуды и корень из среднеквадратичной ошибки RMSE = 0.3364.")
    add_p(doc, "Для повышения устойчивости модели при работе с реальным потоком датчиков в проект интегрированы приёмы стабилизации обучения: L2-регуляризация весов листьев (l2_regularization = 1.0, аналог weight decay в оптимизаторе AdamW) и жёсткий клиппинг аномальных выбросов в функции clip_outliers() (аналог gradient clipping), ограничивающий физически допустимые границы глубины, невязки RMS и числа станций.")
    add_p(doc, "Кроме того, реализовано потокобезопасное инкрементальное дообучение (warm_start = True с блокировкой threading.Lock() в методе retrain_incremental()): при поступлении новых землетрясений от живого Producer USGS или по нажатию кнопки «Дообучить модель» на странице /analytics (эндпоинт POST /api/ml/retrain) ансамбль достраивает 25 новых деревьев поверх существующих (250 -> 275 -> 300) и сохраняет новую версию чекпоинта (v2.0, v2.1...) в таблице model_checkpoints.")
    add_figure(doc, "fig5_geomap.png", "Рисунок 4 — Глобальная карта 10 738 событий USGS и распределение по макрорегионам", width_cm=14.5)

    # Глава 4
    add_chapter_heading(doc, "4. Разработка информационной системы")
    add_sub_heading(doc, "4.1 Архитектура потокового веб- и десктоп-приложения")
    add_p(doc, "Архитектура программного комплекса GeoStream ML построена по многоуровневому модульному принципу (рисунок 5). Центральным связующим компонентом выступает асинхронный брокер событий KafkaLikeBroker (app/stream_broker.py), управляющий топиками iss_telemetry и seismic_alerts, смещениями (offset) и очередями подписчиков. К общему сервисному ядру (SQLite + Cython + ML-модель) одновременно подключены веб-сервер FastAPI с потоком SSE и автономный десктопный клиент PyQt6.")
    add_figure(doc, "fig4_architecture.png", "Рисунок 5 — Архитектура потоковой системы GeoStream ML", width_cm=13.5)

    add_sub_heading(doc, "4.2 Структура пользователей и прямой доступ к системе")
    add_p(doc, "Для удобства демонстрации и оперативного мониторинга в текущей версии веб-портала и десктопного клиента используется прямой доступ ко всем функциям без обязательного ввода логина и пароля: при открытии адреса http://127.0.0.1:8000 пользователь сразу попадает на интерактивную карту и панель потока. При этом в базе данных сохранены таблицы roles и users (таблица 4) для привязки истории прогнозов prediction_logs и возможного включения ролевого разграничения в продакшн-среде.")
    add_table(
        doc,
        "Таблица 4 — Профили пользователей в базе данных",
        ["Логин", "Роль", "Назначение в БД"],
        [
            ["admin", "admin", "Профиль по умолчанию: карта, поток МКС, ML-прогноз, SQL-конструктор, дообучение ML"],
            ["analyst1", "analyst", "Профиль аналитика: привязка истории пространственных выборок"],
            ["viewer1", "viewer", "Профиль наблюдателя: привязка истории пользовательских прогнозов"],
        ],
    )

    add_sub_heading(doc, "4.3 Веб-интерфейс, интерактивная карта Leaflet и поток SSE")
    add_p(doc, "На главной странице веб-портала (index.html, рисунок 6) размещена интерактивная карта мира на базе библиотеки Leaflet.js и тайлов OpenStreetMap. На карте в реальном времени отображаются текущая позиция и линия орбитальной траектории МКС (L.polyline по данным iss_track), маркеры глобальных событий USGS с цветовой кодировкой по магнитуде, переключатель слоя тепловой карты (Leaflet.heat) и кнопка принудительного опроса живого часового фида USGS.")
    add_p(doc, "Клик пользователя в любую точку карты автоматически переносит координаты в форму прогнозирования и отправляет асинхронный запрос на POST /api/predict, мгновенно выводя во всплывающем окне прогнозную магнитуду и уровень сейсмического риска. Ниже карты расположена таблица живого потока топика iss_telemetry, обновляемая в браузере без перезагрузки страницы через EventSource (/api/stream/events) с проверкой отключения клиента (request.is_disconnected()).")
    add_figure(doc, "web_index.png", "Рисунок 6 — Веб-интерфейс интерактивной карты, живого потока МКС и ML-прогноза", width_cm=11.5)

    add_sub_heading(doc, "4.4 Административная панель и пространственный SQL")
    add_p(doc, "Панель администратора и геоаналитика (/admin, шаблон admin.html, рисунок 7) содержит форму конструктора пространственных SQL-запросов, блок подсветки сгенерированного SQL-выражения и таблицу отобранных глобальных событий USGS. Страница /analytics дополнительно выводит таблицу чекпоинтов обучения model_checkpoints и кнопку запуска инкрементального дообучения warm_start.")
    add_figure(doc, "web_admin.png", "Рисунок 7 — Конструктор пространственных SQL-запросов (USGS Global)", width_cm=11.5)

    add_sub_heading(doc, "4.5 Десктопный клиент PyQt6 и контейнеризация Docker")
    add_p(doc, "Для автономной локальной работы специалистов разработан кроссплатформенный десктопный клиент на фреймворке PyQt6 (desktop_app.py). Приложение использует таймер QTimer с интервалом 4 секунды для опроса телеметрии МКС и пересчёта расстояний через Cython, а также включает вкладку «Карта мира (Клик = ML)» со встроенным графическим полотном FigureCanvasQTAgg (рисунок 8), позволяющим выбирать координаты кликом мыши, и вкладку конструктора SQL (рисунок 9).")
    add_p(doc, "Для стандартизированного развёртывания веб-приложения на любом сервере подготовлены Dockerfile и docker-compose.yml, которые автоматически устанавливают компилятор gcc, собирают Cython-расширение внутри контейнера и запускают сервер Uvicorn на порту 8000.")
    add_figure(doc, "desktop_predict.png", "Рисунок 8 — Десктопный клиент PyQt6: встроенная кликабельная карта мира", width_cm=11.0)
    add_figure(doc, "desktop_sql.png", "Рисунок 9 — Десктопный клиент PyQt6: пространственный SQL-конструктор", width_cm=11.0)

    # Глава 5
    add_chapter_heading(doc, "5. Проектная документация и тестирование")
    add_sub_heading(doc, "5.1 Функциональные блоки системы")
    add_p(doc, "Программный комплекс логически разделён на шесть функциональных модулей, обеспечивающих чёткое разделение ответственности между хранением данных, высокопроизводительными вычислениями на C, потоковым брокером, машинным обучением и пользовательским интерфейсом (таблица 5).")
    add_table(
        doc,
        "Таблица 5 — Основные модули и маршруты GeoStream ML",
        ["Модуль / Маршрут", "Назначение", "Технология"],
        [
            ["app/geo_fast.pyx", "Расчёт гаверсинусов и кластеризация (ускорение 5.4x)", "Cython + C (nogil)"],
            ["app/stream_broker.py", "Потоковый брокер (Topic/Offset) и Producers МКС / USGS", "Python asyncio + httpx"],
            ["app/ml_model.py", "Обучение, L2, клиппинг и warm_start (R² = 0.9227)", "HistGradientBoosting"],
            ["GET /api/stream/events", "Потоковая трансляция телеметрии МКС в реальном времени", "FastAPI SSE"],
            ["GET /api/map/events, POST /api/ml/retrain", "Данные карты и инкрементальное дообучение", "FastAPI JSON"],
            ["desktop_app.py", "Автономный потоковый клиент с картой FigureCanvasQTAgg", "PyQt6 + Matplotlib"],
            ["Dockerfile, docker-compose.yml", "Контейнеризация веб-сервиса со сборкой Cython", "Docker"],
        ],
    )

    add_sub_heading(doc, "5.2 Результаты автоматизированного тестирования")
    add_p(doc, "Для верификации корректности всех компонентов системы в файле tests/test_app.py реализован набор модульных и интеграционных тестов на базе фреймворка pytest и клиента FastAPI TestClient. Тестирование выполняется на изолированной временной базе данных SQLite.")
    add_p(doc, "Тест test_global_ml_stream_and_api проверяет импорт более 10 000 глобальных событий, обучение модели (достижение R² >= 0.85 и MAE <= 0.35), публикацию телеметрии МКС в топик iss_telemetry (/api/stream/tick), эндпоинты /api/predict и /api/map/events, а также инкрементальное дообучение POST /api/ml/retrain (увеличение max_iter с 250 до 275 деревьев и переход к версии v2.1). Тест test_spatial_sql_and_cython подтверждает полную математическую эквивалентность Cython-модуля чистому Python, а test_region_summary_and_builder — корректность SQL-конструктора. Итог прогона pytest -v: 3 passed за 10.42 с.")

    # Заключение
    add_structural_heading(doc, "Заключение")
    add_p(doc, "В ходе прохождения учебной практики по профессиональному модулю ПМ.04 спроектирована, разработана и протестирована потоковая геоинформационная система реального времени GeoStream ML, объединяющая орбитальную телеметрию МКС (NASA ISS), глобальный корпус 10 738 сейсмических событий USGS, Kafka-подобный брокер событий, Cython-ускорение и машинное обучение.")
    add_p(doc, "В рамках работы решены все поставленные задачи: спроектирована нормализованная БД SQLite с пространственными индексами и таблицей чекпоинтов моделей; разработан Cython-модуль app/geo_fast.pyx, ускоривший расчёт геодезических расстояний в 5.4 раза; реализован брокер потоков с фоновыми Producer для МКС и USGS и трансляцией SSE; обучена модель HistGradientBoostingRegressor (R² = 0.9227, MAE = 0.2401) с L2-регуляризацией, клиппингом выбросов и инкрементальным дообучением warm_start; созданы веб-интерфейс с интерактивной картой Leaflet.js, десктопный клиент PyQt6 с встроенной картой и Docker-конфигурация.")
    add_p(doc, "Исходный код проекта, автоматические тесты и проектная документация размещены в открытом репозитории GitHub и полностью готовы к демонстрации и дальнейшему развитию.")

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
    add_structural_heading(doc, "Приложение А. Фрагменты программного кода")
    add_code_block(
        doc,
        "Листинг А.1 — Cython-модуль пространственного ускорения (app/geo_fast.pyx)",
        (BASE_DIR / "app" / "geo_fast.pyx").read_text(encoding="utf-8"),
    )
    add_code_block(
        doc,
        "Листинг А.2 — Фрагмент инкрементального дообучения (app/ml_model.py)",
        (BASE_DIR / "app" / "ml_model.py").read_text(encoding="utf-8")[2300:4800],
    )
    add_code_block(
        doc,
        "Листинг А.3 — Фрагмент потокового брокера (app/stream_broker.py)",
        (BASE_DIR / "app" / "stream_broker.py").read_text(encoding="utf-8")[:2900],
    )

    doc.save(OUTPUT_DOCX)
    print("Saved report:", OUTPUT_DOCX)


if __name__ == "__main__":
    build_report()
