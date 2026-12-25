"""Графики по данным запуска и логический граф зависимостей."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import ticker
from matplotlib.patches import FancyArrowPatch, Rectangle

INK = "#193C55"
TEAL = "#008378"
GOLD = "#B95624"
MUTE = "#415A70"
PALE = "#DCE5EB"

plt.rcParams.update(
    {
        "font.family": ["Times New Roman", "DejaVu Serif"],
        "font.size": 10.5,
        "text.color": INK,
        "axes.spines.top": False,
        "axes.spines.left": False,
        "axes.spines.right": False,
        "axes.edgecolor": PALE,
        "axes.axisbelow": True,
        "axes.labelcolor": MUTE,
        "xtick.color": MUTE,
        "ytick.color": MUTE,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
    }
)


def chart(ylabel, height=2.36):
    fig, ax = plt.subplots(figsize=(6.5, height))
    fig.subplots_adjust(
        top=1 - 0.35 / height, bottom=0.24 / height, left=0.071, right=0.976
    )
    ax.grid(visible=True, axis="y", color=PALE, linewidth=0.58)
    ax.yaxis.set_major_locator(ticker.MaxNLocator(nbins=5, integer=True))
    ax.set_ylim(bottom=0)
    fig.text(
        0.0, 1 - 0.12 / height, ylabel, ha="left", va="center", color=MUTE, size=10.5
    )
    return fig, ax


def save(fig, path, legend=True):
    if legend:
        fig.legend(
            loc="center right",
            bbox_to_anchor=(1, 1 - 0.12 / fig.get_figheight()),
            borderaxespad=0,
            frameon=False,
            ncol=3,
            borderpad=0.2,
            fontsize=10.5,
            columnspacing=1.2,
            handlelength=1.75,
            handletextpad=0.5,
        )
    fig.savefig(path, dpi=260, facecolor="white")
    plt.close(fig)
    return path


def profile(pred, path):
    fig, ax = chart("Стартов в час", height=2.23)
    hourly = pred.groupby(pred.index.hour).mean()
    h = hourly.index
    ax.plot(
        h, hourly.actual, "-o", markersize=3.5, color=INK, linewidth=1.8, label="Факт"
    )
    ax.plot(h, hourly.prediction, "--", color=GOLD, linewidth=2.2, label="CatBoost")
    ax.set_xticks([*range(0, 22, 3), 23], [f"{x:02d}" for x in [*range(0, 22, 3), 23]])
    ax.set_xlim(-0.15, 23.15)
    ax.set_ylim(0, max(hourly.actual.max(), hourly.prediction.max()) * 1.12)
    return save(fig, path)


def seasonal(months, path):
    fig, ax = chart("Тысяч поездок в месяц", height=2.00)
    x = np.arange(12)
    totals = months.rides.to_numpy().reshape(2, 12) / 1000
    ax.bar(x - 0.19, totals[0], 0.37, color=INK, label="2023")
    ax.bar(x + 0.19, totals[1], 0.37, color=TEAL, label="2024")
    ax.set_xticks(
        x,
        [
            "Янв",
            "Фев",
            "Мар",
            "Апр",
            "Май",
            "Июн",
            "Июл",
            "Авг",
            "Сен",
            "Окт",
            "Ноя",
            "Дек",
        ],
    )
    ax.set_xlim(-0.55, 11.55)
    ax.set_ylim(0, totals.max() * 1.075)
    return save(fig, path)


def miss_days(pred, path):
    """Самый большой средний промах за сутки и соседние дни."""
    day = (pred.prediction - pred.actual).abs().resample("D").mean().idxmax()
    start = max(
        pred.index[0],
        min(
            day - np.timedelta64(1, "D"),
            pred.index[-1].normalize() - np.timedelta64(2, "D"),
        ),
    )
    subset = pred.loc[start:].iloc[:72]
    fig, ax = chart("Стартов в час", height=2.27)
    fig.subplots_adjust(bottom=0.165, left=0.077)
    t = np.arange(len(subset))
    start_pos = int((day - start).days * 24)
    ax.axvspan(start_pos - 0.5, start_pos + 23.5, color="#FDF0E3", zorder=-2)
    ax.plot(t, subset.actual, color=INK, linewidth=1.8, label="Факт")
    ax.plot(t, subset.prediction, "--", color=GOLD, linewidth=1.75, label="CatBoost")
    for x in (23.5, 47.5):
        ax.axvline(x, color=MUTE, linewidth=0.7, alpha=0.4)
    ax.set_xticks(
        [11.5, 35.5, 59.5], [d.strftime("%d.%m.%Y") for d in subset.index[::24]]
    )
    ax.set_xlim(-0.5, 71.5)
    ax.set_ylim(0, max(subset.actual.max(), subset.prediction.max()) * 1.075)
    return save(fig, path)


def graph(path):
    """Зависимости задач ETL и анализа. Цвет указывает на среду выполнения."""
    fig, ax = plt.subplots(figsize=(6.5, 2.36))
    fig.subplots_adjust(0, 0, 1, 1)
    ax.axis("off")
    ax.set_xlim(0, 4)
    ax.set_ylim(0, 3.34)
    blocks = [
        (0, 2, "Divvy", "24 архива ZIP", 0),
        (1, 2, "Bronze", "SHA-256, CSV", 1),
        (2, 2, "Проверки", "Схема и кеш", 2),
        (3, 2, "Контроль", "Сводка типов", 2),
        (2, 1, "Фильтрация", "Уникальные ID", 2),
        (1, 1, "Silver", "Parquet ZSTD", 2),
        (0, 1, "Чтение", "Кеш 3 полей", 2),
        (0, 0, "Группировка", "По часам", 2),
        (1, 0, "Gold", "Сетка часов", 1),
        (2, 0, "Обучение", "CatBoost", 1),
        (3, 0, "Результаты", "Оценка и графики", 1),
    ]
    edge_colors = ["#708391", TEAL, INK]
    fills = ["#F3F5F6", "#E5F4F1", "#EAF0F6"]
    for i, (x, y, name, detail, kind) in enumerate(blocks):
        xc, yc = x + 0.5, y + 0.385
        ax.add_patch(
            Rectangle(
                (xc - 0.426, yc - 0.346),
                0.852,
                0.692,
                facecolor=fills[kind],
                edgecolor=edge_colors[kind],
                linewidth=0.64,
            )
        )
        ax.text(
            xc,
            yc + 0.132,
            name,
            color=INK,
            ha="center",
            va="center",
            size=10.4,
            weight="bold",
        )
        ax.text(xc, yc - 0.145, detail, color=INK, ha="center", va="center", size=9.8)
    for i, j in [
        (0, 1),
        (1, 2),
        (2, 3),
        (2, 4),
        (4, 5),
        (5, 6),
        (6, 7),
        (7, 8),
        (8, 9),
        (9, 10),
    ]:
        x, y = blocks[i][:2]
        X, Y = blocks[j][:2]
        start = (x + 0.5 + (X - x) * 0.426, y + 0.385 + (Y - y) * 0.346)
        end = (X + 0.5 - (X - x) * 0.426, Y + 0.385 - (Y - y) * 0.346)
        ax.add_patch(
            FancyArrowPatch(
                start,
                end,
                arrowstyle="-|>",
                mutation_scale=8,
                color=INK,
                lw=0.92,
                shrinkA=0.8,
                shrinkB=0.5,
            )
        )
    for x, text, kind in [
        (0.08, "Публичный архив", 0),
        (1.35, "Python на одном узле", 1),
        (2.89, "Spark local[6]", 2),
    ]:
        ax.add_patch(
            Rectangle(
                (x, 3.014),
                0.093,
                0.21,
                edgecolor=edge_colors[kind],
                facecolor=fills[kind],
                linewidth=0.8,
            )
        )
        ax.text(x + 0.14, 3.12, text, ha="left", va="center", fontsize=10.1)
    return save(fig, path, legend=False)
