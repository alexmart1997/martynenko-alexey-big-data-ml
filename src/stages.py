"""Turn Spark listener events into a DAG that is safe to commit."""

from .common import ROOT


def render_jobs(jobs, completed):
    target = ROOT / "docs" / "spark_dag.md"
    target.parent.mkdir(exist_ok=True)
    done = {row["stage"]: row for row in completed}
    lines = [
        "# Графы заданий Spark из журнала событий",
        "",
        (
            f"Число заданий **{len(jobs)}**. Завершено стадий **{len(done)}**. "
            f"Число выполненных задач **{sum(s['tasks'] for s in completed)}**."
        ),
        "",
        (
            "Рёбра соответствуют зависимостям Parent IDs из SparkListenerJobStart. "
            "Светлые узлы входят в план задания, но для них нет отдельного события "
            "SparkListenerStageCompleted. При повторном использовании результатов обмена "
            "часть стадий не запускается заново. В сумму задач входят только завершённые стадии."
        ),
        "",
        (
            "Длительность стадии измерена от Submission Time до Completion Time. "
            "Сумма этих интервалов может отличаться от полного времени ETL."
        ),
        "",
    ]
    for first in range(0, len(jobs), 4):
        lines += [
            "```mermaid",
            "flowchart LR",
            "  classDef done fill:#d5f3ed,stroke:#007b73,color:#143649",
            "  classDef plan fill:#f2f4f7,stroke:#8c9da9,color:#385162",
        ]
        for job, infos in jobs[first : first + 4]:
            lines += [f'  subgraph J{job}["Задание {job}"]']
            for info in sorted(infos, key=lambda row: row["Stage ID"]):
                sid = info["Stage ID"]
                status = done.get(sid)
                detail = (
                    f"Задач {status['tasks']} · {status['ms']} мс"
                    if status
                    else "в плане"
                )
                style = "done" if status else "plan"
                lines.append(f'    S{job}_{sid}["Стадия {sid} · {detail}"]:::{style}')
                for previous in info["Parent IDs"]:
                    lines.append(f"    S{job}_{previous} --> S{job}_{sid}")
            lines += ["  end"]
        lines += ["```", ""]
    target.write_text("\n".join(lines), encoding="utf-8")
