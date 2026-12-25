"""Static charts for the README. No browser, fonts or network required."""

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import FuncFormatter

from .common import OUT, ROOT

NAVY, TEAL, RUST = "#16334a", "#007b73", "#bb5427"
PLOTS = ROOT / "docs"
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 10.5,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.bottom": False,
        "axes.spines.left": False,
        "axes.labelcolor": NAVY,
        "text.color": NAVY,
        "xtick.color": "#486174",
        "ytick.color": "#486174",
    }
)


def canvas(title, subtitle, width=12, height=4.6):
    fig = plt.figure(figsize=(width, height))
    ax = fig.add_axes([0.075, 0.14, 0.89, 0.61])
    ax.set_axisbelow(True)
    ax.grid(axis="y", color="#dee6eb", linewidth=0.8)
    ax.tick_params(length=0, pad=7)
    fig.text(0.05, 0.888, title, weight="bold", fontsize=17)
    fig.text(0.05, 0.811, subtitle, fontsize=11, color="#486174")
    return fig, ax


def save(fig, name):
    fig.savefig(PLOTS / name, dpi=160)
    plt.close(fig)


def main():
    PLOTS.mkdir(exist_ok=True)
    df = pd.read_csv(OUT / "predictions.csv", index_col=0, parse_dates=True)
    daily = df.resample("D").sum()
    fig, ax = canvas(
        "Спрос на велосипеды в Чикаго в конце 2024 года",
        "Число стартов за сутки, тыс.  •  Прогноз составлен в полночь на 24 часа вперёд",
    )
    for col, label, color, width, line in [
        ("lag_168", "Неделю назад", RUST, 1.4, "--"),
        ("prediction", "CatBoost", TEAL, 2.3, "-"),
        ("actual", "Факт", NAVY, 2, "-"),
    ]:
        ax.plot(
            daily.index, daily[col] / 1000, color=color, label=label, lw=width, ls=line
        )
    ax.set_ylim(0, 25)
    ax.set_xlim(daily.index[0], daily.index[-1])
    ax.set_xticks(daily.index[::6], [t.strftime("%d.%m") for t in daily.index[::6]])
    ax.legend(frameon=False, loc="upper right", ncols=3)
    save(fig, "demand.png")

    hourly = df[df.index.weekday < 5].groupby(lambda t: t.hour).mean()
    fig, ax = canvas(
        "В будни модель переоценивает вечерний спрос",
        "Среднее число стартов по часам за 43 будних дня ноября и декабря 2024 года",
    )
    ax.bar(hourly.index, hourly.actual, color=NAVY, width=0.7, label="Факт")
    ax.plot(
        hourly.index,
        hourly.prediction,
        color=TEAL,
        marker="o",
        lw=2.2,
        label="CatBoost",
    )
    ax.set_xticks(hourly.index)
    ax.set_ylim(0, 1190)
    ax.set_xlim(-0.7, 23.7)
    ax.yaxis.set_major_formatter(
        FuncFormatter(lambda v, _: f"{v:,.0f}".replace(",", " "))
    )
    ax.legend(loc="upper left", frameon=False)
    delta = hourly.loc[17, "prediction"] - hourly.loc[17, "actual"]
    ax.text(17, 1080, f"17:00   +{delta:.0f}", color=RUST, weight="bold", ha="center")
    save(fig, "weekday.png")

    df = pd.read_csv(OUT / "learning.csv")
    metrics = json.loads((OUT / "metrics.json").read_text(encoding="utf-8"))
    best = metrics["trees"]
    fig, ax = canvas(
        "Как выбрано число деревьев",
        "Средняя абсолютная ошибка в стартах за час  •  Валидация на сентябре и октябре 2024 года",
    )
    ax.plot(df.trees, df.learn, label="Обучение", color=NAVY)
    ax.plot(df.trees, df.validation, label="Валидация", color=TEAL)
    ax.axvline(best, color=RUST, lw=1.2, ls="--")
    ax.set_ylim(50, max(df.learn.max(), df.validation.max()) * 1.05)
    ax.set_xlim(0, df.trees.max())
    ax.text(best - 9, 290, f"Минимум на {best}-м дереве", color=RUST, ha="right")
    ax.legend(frameon=False, loc="upper center", ncols=2)
    save(fig, "training.png")


if __name__ == "__main__":
    main()
