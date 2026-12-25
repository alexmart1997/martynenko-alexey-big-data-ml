"""Собрать редактируемый отчёт: python report/build_report.py (после make all)."""

import json
from pathlib import Path

import pandas as pd
from figures import graph, miss_days, profile, seasonal
from layout import Report

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "artifacts"
OUT = ROOT / "deliverables"
FIG = ROOT / ".work" / "report"
REPO = "https://github.com/alexmart1997/martynenko-alexey-big-data-ml"
SPARK_DOCS = "https://spark.apache.org/docs/3.5.8/"
SOURCE = "https://divvybikes.com/system-data"
ARCHIVE = "https://divvy-tripdata.s3.amazonaws.com/index.html"
LICENSE = "https://divvybikes.com/data-license-agreement"
CAT_DOCS = "https://catboost.ai/docs/en/references/training-parameters/common"
AUTHOR = "Алексей Мартыненко"
TITLE = "Прогноз спроса на велосипеды Divvy в Чикаго"
MODELS = {
    "lag_168": "Как неделю назад",
    "mean_4w": "Среднее за 4 недели",
    "catboost": "CatBoost",
}
MONTHS = [
    "январь",
    "февраль",
    "март",
    "апрель",
    "май",
    "июнь",
    "июль",
    "август",
    "сентябрь",
    "октябрь",
    "ноябрь",
    "декабрь",
]


def ref(filename, name=None):
    return name or Path(filename).name, REPO + "/blob/main/" + filename


def n(value, precision=0):
    return f"{value:,.{precision}f}".replace(",", "\u00a0").replace(".", ",")


def count(value, one, few, many):
    """Согласовать существительное с округлённым целым в именительном падеже."""
    value = round(value)
    units = abs(value) % 10
    if 11 <= abs(value) % 100 <= 14:
        word = many
    elif units == 1:
        word = one
    elif units in {2, 3, 4}:
        word = few
    else:
        word = many
    return f"{n(value)} {word}"


def mb(stats, key):
    return n(stats[key + "_bytes"] / 1_000_000, 1) + " МБ"


def advantage(scores, key, target="mae"):
    return (1 - scores["catboost"][target] / scores[key][target]) * 100


def introduction(doc, scores, pred):
    test = scores["test"]
    b = min(["lag_168", "mean_4w"], key=lambda key: test[key]["mae"])
    doc.doc.add_paragraph(TITLE, style="Title")
    doc.p(
        AUTHOR + ". Индивидуальный проект «ML на больших данных»",
        size=11,
        color="394A5E",
        after=10,
    )
    doc.p(
        "**В ноябре и декабре 2024 года средняя абсолютная ошибка CatBoost составила "
        f"{n(test['catboost']['mae'], 2)} старта в час. ",
        f"По сравнению с лучшим простым правилом «{MODELS[b].lower()}» ошибка снизилась на {n(advantage(test, b), 1)} %. "
        "Диспетчер может по прогнозу выбрать часы, когда стоит усилить контроль наличия велосипедов.",
    )
    doc.p(
        "В полночь модель рассчитывает 24 значения на наступившие сутки. Каждое значение показывает, сколько "
        "поездок начнётся во всей сети за соответствующий час. Прогноз помогает спланировать работу смены. "
        "Для выбора конкретных станций понадобятся данные о наличии велосипедов и свободных мест."
    )
    doc.heading("Сравнение на отложенном периоде")
    rows = [("Прогноз", "MAE", "RMSE", "WAPE", "R²", "MAE в пик")]
    for key, name in MODELS.items():
        m = test[key]
        rows.append(
            (
                name,
                n(m["mae"], 2),
                n(m["rmse"], 2),
                n(m["wape"], 1) + " %",
                n(m["r2"], 3),
                n(m["peak_mae"], 2),
            )
        )
    doc.table(
        rows, [1.95, 0.84, 0.84, 0.93, 0.74, 1.05], numeric=(1, 2, 3, 4, 5), emph=(3,)
    )
    doc.p(
        f"Оценка охватывает {count(len(pred), 'час', 'часа', 'часов')}. MAE и RMSE измерены в стартах за час. "
        "Часы пик заданы с понедельника по пятницу с 07:00 до 09:59 и с 16:00 до 18:59.",
        size=10.5,
        color="394A5E",
        before=5,
        after=5,
    )
    doc.figure(
        profile(pred, FIG / "profile.png"),
        "Рис. 1. Среднее по каждому часу местного времени за 61 день теста. Сглаженный профиль скрывает ошибки отдельных дней.",
    )
    h = pred.groupby(pred.index.hour).mean()
    peak = h.actual.idxmax()
    doc.p(
        f"Самый загруженный час в среднем начинался в {peak:02d}:00. За него клиенты совершали "
        f"{n(h.actual[peak])} поездок при прогнозе {n(h.prediction[peak])}. Прогнозный пик пришёлся на {h.prediction.idxmax():02d}:00. "
        "Модель оценивает реализованный спрос. Попытки взять велосипед на пустой станции в выборку не попадают."
    )
    doc.p((REPO, REPO), before=4)


def describe(doc, s, months):
    doc.section("Источник данных и сезонность спроса")
    doc.p(
        ("Оператор Divvy", SOURCE),
        " ежемесячно публикует обезличенные записи поездок. "
        "Для исследования загружены ",
        ("24 архива ZIP", ARCHIVE),
        " с января 2023 по декабрь 2024 года. "
        "Каждая строка CSV описывает поездку. Адреса архивов, контрольные суммы SHA-256 и размеры файлов приведены в ",
        ref("sources.csv"),
        ".",
    )
    doc.p(
        f"В исходных файлах {n(s['raw_rows'])} строк и 13 столбцов. Четыре координаты имеют тип Double, "
        "остальные поля Spark читает как строки. Время старта преобразуется в Timestamp с учётом необязательной дробной части секунды. "
        "Проверка заголовка и режим FAILFAST защищают от изменения структуры файлов."
    )
    doc.heading("Какие записи вошли в расчёт")
    doc.table(
        [
            ("Проверка", "Строк", "Решение"),
            (
                "Дата или ID неверны",
                n(s["invalid"]),
                "Проверить период, формат времени и ID из 16 шестнадцатеричных символов.",
            ),
            (
                "Электросамокаты",
                n(s["other"]),
                "Оставить только classic_bike, docked_bike и electric_bike.",
            ),
            (
                "Повторные ID",
                n(s["duplicates"]),
                "Для каждого ride_id выбрать запись с самым ранним стартом.",
            ),
            (
                "Поездки на велосипедах",
                n(s["bike_rows"]),
                "Считать по одному старту на поездку.",
            ),
        ],
        [1.90, 1.13, 3.47],
        numeric=(1,),
        emph=(4,),
        font=10.7,
        pad=58,
    )
    missing = s["no_station_id"]
    doc.p(
        f"Для {n(missing)} поездок ({n(100 * missing / s['bike_rows'], 1)} %) неизвестен ID станции отправления. "
        "Они учтены в итогах по городу. Без этих поездок оценка общего спроса была бы занижена.",
        before=6,
    )
    doc.figure(
        seasonal(months, FIG / "season.png"),
        "Рис. 2. Месячные итоги после фильтрации и удаления повторов. Данные из monthly.csv.",
    )
    high, low = months.loc[months.rides.idxmax()], months.loc[months.rides.idxmin()]

    def date(row):
        return f"{MONTHS[int(row.month) % 100 - 1]} {int(row.month) // 100} года"

    doc.p(
        f"Максимум за месяц ({date(high)}) составил {count(high.rides, 'поездка', 'поездки', 'поездок')}, минимум ({date(low)}) — "
        f"{n(low.rides)}. Разница в {n(high.rides / low.rides, 1)} раза объясняет выбор годовых календарных признаков. "
        "Тест охватывает только два холодных месяца, поэтому летний спрос нужно проверять отдельно."
    )


def architecture(doc, s):
    doc.section("Архитектура обработки и хранение")
    doc.p(
        "Вычисления выполняет один локальный узел. ",
        (
            "SparkSession в режиме local[6]",
            SPARK_DOCS + "submitting-applications.html#master-urls",
        ),
        " запускает до шести задач параллельно. Драйвер JVM получил 5 ГиБ памяти. Для обмена данными задано 48 разделов.",
    )
    doc.p(
        "Spark SQL распараллеливает поиск повторов и группировку миллионов записей. "
        "В pandas попадают только сводки. Локальные файлы удобны для пакетных расчётов одного пользователя. Разворачивать отдельный сервер БД для них не требуется."
    )
    doc.figure(
        graph(FIG / "graph.png"),
        "Рис. 3. Граф зависимостей (DAG) от загрузки поездок до сравнения моделей.",
    )
    doc.heading("Как устроены файлы")
    doc.table(
        [
            ("Слой", "Объём", "Почему выбран этот способ"),
            (
                "Архивы ZIP",
                mb(s, "zip"),
                "Архивы используются повторно после сверки SHA-256.",
            ),
            (
                "Bronze, CSV",
                mb(s, "csv"),
                "Исходные поля доступны для повторного чтения.",
            ),
            (
                "Silver, Parquet",
                mb(s, "parquet"),
                "ZSTD сжимает столбцы. Разделы по месяцу позволяют выбирать нужный период.",
            ),
            (
                "Gold, CSV",
                n(s["hours"]) + " ч",
                "Витрина для модели хранит время и число стартов.",
            ),
        ],
        [1.42, 1.1, 3.98],
        numeric=(1,),
        font=10.9,
        pad=56,
    )
    doc.p(
        "В ",
        ("Parquet", SPARK_DOCS + "sql-data-sources-parquet.html"),
        " сохранены ID поездки, время старта, тип транспорта, "
        f"ID станции и тип клиента. {count(s['parquet_files'], 'файл', 'файла', 'файлов')} распределены по 24 разделам month=YYYYMM. Объём стал в "
        f"{n(s['csv_bytes'] / s['parquet_bytes'], 1)} раза меньше исходного CSV благодаря сжатию, отбору строк и полей.",
        before=7,
    )
    doc.p(
        (
            "Кеш MEMORY_AND_DISK",
            SPARK_DOCS + "sql-performance-tuning.html#caching-data-in-memory",
        ),
        " переиспользует проверенные строки для сводки и очистки. После записи Spark перечитывает три столбца Parquet "
        "и кеширует их для месячных и часовых итогов. После обработки unpersist освобождает кеш.",
    )
    doc.p(
        "В ",
        ref("artifacts/spark_plan.txt", "физическом плане"),
        " расчёта по часам InMemoryTableScan читает из кеша лишь время старта. "
        "Spark считает поездки по частям, затем передаёт результаты для одного часа в общий раздел и суммирует их.",
    )


def training(doc, s, m):
    doc.section("Как устроен прогноз на сутки")
    doc.p(
        "Цель регрессии — число уникальных стартов за один час. Spark округляет время вниз до часа, "
        "группирует поездки и считает записи. Затем pandas строит сетку, которая охватывает "
        f"{count(s['hours'], 'час', 'часа', 'часов')}. Сумма по ней совпала с числом поездок после очистки."
    )
    doc.p(
        f"Число пустых интервалов — {s['zero_hours']}. В них проставлены нули. Если в данных нет ни одной поездки за сутки, расчёт остановится. "
        "Сетка сохраняет 24 метки в сутки по времени Чикаго. При весеннем переводе часов в 02:00 записан ноль, "
        "при осеннем старты двух одноимённых часов суммируются. Поэтому на границах перехода интервалы различаются по длительности."
    )
    doc.heading("Хронологическое разделение выборки")
    doc.table(
        [
            ("Назначение", "Даты включительно", "Часов", "Роль"),
            (
                "История",
                "01.01.23 – 28.01.23",
                n(m["warmup"]),
                "Первые 28 дней для признаков",
            ),
            ("Обучение", "29.01.23 – 31.08.24", n(m["n_train"]), "Построение деревьев"),
            (
                "Валидация",
                "01.09.24 – 31.10.24",
                n(m["n_validation"]),
                "Выбор числа деревьев",
            ),
            ("Тест", "01.11.24 – 31.12.24", n(m["n_test"]), "61 суточный прогноз"),
        ],
        [1.15, 1.64, 0.77, 2.94],
        numeric=(2,),
        pad=67,
    )
    doc.heading("Что известно к полуночи")
    doc.p(
        f"Модель получает {m['n_features']} признаков. Календарь задаёт час, день недели, месяц, выходные и праздники США, "
        "соседние с праздниками дни, а также циклические признаки часа и дня года. Для того же часа взяты факты за 1, 2, 3, "
        "7, 14, 21 и 28 дней до прогноза, средние за три дня и за четыре недели."
    )
    doc.p(
        "Суточные суммы сначала сдвигаются на день назад. Только затем вычисляются скользящие средние за 3, 7 и 28 дней "
        "и отношение первого к последнему. Учтены вчерашние старты за сутки и отдельно с 20:00. Для прогноза на 2 ноября "
        "доступны итоги 1 ноября, а старты 2 ноября поступят в расчёт следующей ночью."
    )
    doc.heading("Обучение и отбор модели")
    p = m["params"]
    doc.p(
        ("CatBoostRegressor", CAT_DOCS),
        " применяет градиентный бустинг. Каждое новое симметричное дерево уточняет сумму прогнозов предыдущих. "
        "Так модель учитывает, например, взаимосвязь часа и дня недели. Функция потерь MAE соответствует основной метрике. "
        f"Глубина — {p['depth']}, шаг — {n(p['learning_rate'], 2)}, коэффициент L2 — {p['l2_leaf_reg']}, "
        f"начальное значение генератора — {p['random_seed']}.",
    )
    doc.p(
        f"При лимите 1 500 деревьев и остановке после 100 итераций без улучшения минимум MAE на валидации равен "
        f"{n(m['validation']['catboost']['mae'], 2)} против {n(m['validation']['mean_4w']['mae'], 2)} у среднего за четыре недели и {n(m['validation']['lag_168']['mae'], 2)} у повтора прошлой недели. Итоговая модель из {n(m['trees'])} деревьев обучена заново на "
        f"{n(m['n_train'] + m['n_validation'])} часах до ноября. На тесте параметры фиксированы, история обновляется ежедневно. "
        "Прогнозы ограничены снизу нулём."
    )


def errors(doc, scores, pred, months, importance):
    doc.section("Когда прогноз ошибается")
    test = scores["test"]
    cat = test["catboost"]
    val = scores["validation"]["catboost"]
    wins = scores["comparison"]["lag_168"]["days_won"]
    doc.p(
        "**Сравнение по дням. ",
        f"За 61 день теста CatBoost обошёл прогноз «как неделю назад» {wins} раз ({n(100 * wins / 61, 1)} % дней). "
        f"Среднее за четыре недели модель превзошла {scores['comparison']['mean_4w']['days_won']} раза. "
        "Для каждого дня сравниваются средние абсолютные ошибки за одни и те же 24 часа.",
    )
    doc.p(
        "**Часы пик. ",
        f"На {scores['peak_slots']} пиковых интервалах MAE ниже, чем у недельного прогноза, на "
        f"{n(advantage(test, 'lag_168', 'peak_mae'), 1)} %. Однако средняя ошибка со знаком по всем часам теста составляет "
        f"+{n(cat['bias'], 1)} старта в час. За тест модель предсказала {n(pred.prediction.sum())} поездок при факте "
        f"{n(pred.actual.sum())}, то есть на {n(100 * (pred.prediction.sum() / pred.actual.sum() - 1), 1)} % больше.",
    )
    doc.figure(
        miss_days(pred, FIG / "miss_days.png"),
        "Рис. 4. Суточный профиль в день с максимальной средней абсолютной ошибкой (выделен фоном) и в соседние дни.",
    )
    err = (pred.actual - pred.prediction).abs()
    daily = err.resample("D").mean()
    day = daily.idxmax()
    total = pred.resample("D").sum().loc[day]
    hour = err.idxmax()
    doc.p(
        f"За {day:%d.%m.%Y} прогноз составил {n(total.prediction)} поездок при факте {n(total.actual)}. "
        f"MAE дня достигла {n(daily.max(), 2)} старта в час. Крупнейший отдельный промах пришёлся на {hour:%d.%m} в "
        f"{hour:%H:%M}. Модель ожидала {n(pred.prediction[hour])} стартов, клиенты совершили {n(pred.actual[hour])}. "
        "По данным поездок установить причину такого отклонения нельзя."
    )
    doc.heading("Почему относительная ошибка выросла")
    avg = (
        months.loc[months.month.isin([202409, 202410]), "rides"].sum()
        / scores["n_validation"]
    )
    doc.p(
        "MAE усредняет модули ошибок, RMSE сильнее штрафует крупные промахи. R² показывает, насколько снизилась сумма квадратов ошибок "
        "по сравнению с постоянным прогнозом, равным среднему за период. WAPE делит сумму модулей ошибок на общее число стартов."
    )
    doc.p(
        f"На валидации средний спрос равен {n(avg, 1)} старта в час, на тесте — {n(pred.actual.mean(), 1)}. "
        f"MAE снизилась с {n(val['mae'], 1)} до {n(cat['mae'], 1)}, но спрос упал сильнее. Поэтому WAPE выросла с "
        f"{n(val['wape'], 1)} до {n(cat['wape'], 1)} %. При снижении спроса диспетчеру особенно важно отслеживать завышение прогноза."
    )

    doc.p(
        "**Почему не хватает среднего за четыре недели. ",
        "У этого признака самый высокий показатель ",
        ref("artifacts/importance.csv", "важности"),
        f" в ансамбле ({n(importance.iloc[0].importance, 1)} %). Но само среднее запаздывает при падении спроса. "
        f"В ноябре и декабре оно завышало число стартов на {n(test['mean_4w']['bias'], 1)} в час. "
        "CatBoost учитывает ещё и недавние изменения спроса.",
    )


def reproduce(doc, s, m, screenshot):
    doc.section("Воспроизведение и затраты")
    doc.p(
        ("Репозиторий GitHub", REPO),
        " содержит код, результаты и ",
        ref("README.md", "инструкцию запуска"),
        ". Исходные данные загружаются с сайта Divvy и остаются на локальном диске. ",
        ("Условия использования данных", LICENSE),
        " опубликованы оператором.",
    )
    doc.figure(
        screenshot,
        "Рис. 5. Снимок терминала. Выборочная структура локального каталога на этапе сборки отчёта.",
        width=5.85,
    )
    doc.heading("Порядок проверки")
    doc.p(
        "В окружении из README команда ",
        "**make demo",
        " строит прогноз на 31 декабря по 28 предыдущим дням без загрузки ZIP. ",
        "Для полного расчёта выполните ",
        "**make all",
        ". Сначала src.etl готовит данные, затем src.train обучает модель. После повторного чтения ",
        ref("artifacts/model.cbm", "модели"),
        " все прогнозы воспроизводятся с допуском 10⁻⁹.",
    )
    doc.p(
        "Для проверки доступны ",
        ref("artifacts/predictions.csv", "прогнозы"),
        ", ",
        ref("artifacts/metrics.json", "метрики"),
        ", ",
        ref("artifacts/stages.json", "стадии"),
        " и ",
        ref("docs/spark_dag.md", "графы заданий Spark"),
        ". Скачайте ",
        ("дашборд", REPO + "/raw/refs/heads/main/deliverables/dashboard.html"),
        " и откройте его в браузере.",
    )
    doc.heading("Время и завершение работы")
    doc.p(
        f"Сессия Spark заняла {n(s['spark_seconds'], 2)} с без загрузки и распаковки архивов. Выполнено "
        f"{count(s['stages'], 'стадия', 'стадии', 'стадий')} и {count(s['tasks'], 'задача', 'задачи', 'задач')}. Подбор числа деревьев занял {n(m['selection_seconds'], 2)} с, "
        f"итоговое обучение — {n(m['fit_seconds'], 2)} с, расчёт всех тестовых прогнозов — {n(1000 * m['predict_seconds'], 2)} мс."
    )
    doc.p(
        "**Расходы на облако составили 0 ₽. ",
        "Виртуальные машины, кластеры, бакет Object Storage и проект DataSphere не создавались. "
        "Затраты на оборудование и электричество не измерялись. ",
        ref("artifacts/etl.json", "Отчёт ETL"),
        " подтверждает завершение сессии по событию SparkListenerApplicationEnd.",
    )
    doc.p(
        "**Рекомендация. ",
        "Использовать прогноз как подсказку диспетчеру. "
        "Для ежедневного расчёта нужен оперативный журнал стартов, поскольку публичные архивы выходят раз в месяц. "
        "Следующий эксперимент — добавить прогноз погоды, доступный к полуночи, и проверить качество по сезонам.",
    )


def main():
    FIG.mkdir(exist_ok=True, parents=True)
    OUT.mkdir(exist_ok=True, parents=True)
    stats = json.loads((DATA / "etl.json").read_text(encoding="utf-8"))
    scores = json.loads((DATA / "metrics.json").read_text(encoding="utf-8"))
    monthly = pd.read_csv(DATA / "monthly.csv").sort_values("month")
    pred = pd.read_csv(
        DATA / "predictions.csv", parse_dates=["timestamp"], index_col="timestamp"
    )
    importance = pd.read_csv(DATA / "importance.csv")
    assert stats["spark_stopped"]
    assert importance.iloc[0].feature == "mean_4w"
    assert stats["bike_rows"] == monthly.rides.sum()
    assert stats["hours"] == sum(
        scores[k] for k in ["warmup", "n_train", "n_validation", "n_test"]
    )
    assert len(pred) == scores["n_test"]
    assert (
        abs(
            (pred.actual - pred.prediction).abs().mean()
            - scores["test"]["catboost"]["mae"]
        )
        < 1e-6
    )
    doc = Report(TITLE, AUTHOR)
    introduction(doc, scores, pred)
    describe(doc, stats, monthly)
    architecture(doc, stats)
    training(doc, stats, scores)
    errors(doc, scores, pred, monthly, importance)
    reproduce(doc, stats, scores, ROOT / "report" / "catalog.png")
    doc.doc.save(OUT / "Report.docx")


if __name__ == "__main__":
    main()
