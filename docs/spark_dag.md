# Графы заданий Spark из журнала событий

Число заданий **14**. Завершено стадий **14**. Число выполненных задач **233**.

Рёбра соответствуют зависимостям Parent IDs из SparkListenerJobStart. Светлые узлы входят в план задания, но для них нет отдельного события SparkListenerStageCompleted. При повторном использовании результатов обмена часть стадий не запускается заново. В сумму задач входят только завершённые стадии.

Длительность стадии измерена от Submission Time до Completion Time. Сумма этих интервалов может отличаться от полного времени ETL.

```mermaid
flowchart LR
  classDef done fill:#d5f3ed,stroke:#007b73,color:#143649
  classDef plan fill:#f2f4f7,stroke:#8c9da9,color:#385162
  subgraph J0["Задание 0"]
    S0_0["Стадия 0 · Задач 51 · 7094 мс"]:::done
  end
  subgraph J1["Задание 1"]
    S1_1["Стадия 1 · Задач 51 · 420 мс"]:::done
  end
  subgraph J2["Задание 2"]
    S2_2["Стадия 2 · в плане"]:::plan
    S2_3["Стадия 3 · Задач 1 · 31 мс"]:::done
    S2_2 --> S2_3
  end
  subgraph J3["Задание 3"]
    S3_4["Стадия 4 · Задач 51 · 2292 мс"]:::done
  end
```

```mermaid
flowchart LR
  classDef done fill:#d5f3ed,stroke:#007b73,color:#143649
  classDef plan fill:#f2f4f7,stroke:#8c9da9,color:#385162
  subgraph J4["Задание 4"]
    S4_5["Стадия 5 · в плане"]:::plan
    S4_6["Стадия 6 · Задач 8 · 2229 мс"]:::done
    S4_5 --> S4_6
  end
  subgraph J5["Задание 5"]
    S5_7["Стадия 7 · в плане"]:::plan
    S5_8["Стадия 8 · в плане"]:::plan
    S5_7 --> S5_8
    S5_9["Стадия 9 · Задач 48 · 3156 мс"]:::done
    S5_8 --> S5_9
  end
  subgraph J6["Задание 6"]
    S6_10["Стадия 10 · Задач 1 · 15 мс"]:::done
  end
  subgraph J7["Задание 7"]
    S7_11["Стадия 11 · Задач 6 · 1269 мс"]:::done
  end
```

```mermaid
flowchart LR
  classDef done fill:#d5f3ed,stroke:#007b73,color:#143649
  classDef plan fill:#f2f4f7,stroke:#8c9da9,color:#385162
  subgraph J8["Задание 8"]
    S8_12["Стадия 12 · Задач 6 · 188 мс"]:::done
  end
  subgraph J9["Задание 9"]
    S9_13["Стадия 13 · в плане"]:::plan
    S9_14["Стадия 14 · Задач 1 · 9 мс"]:::done
    S9_13 --> S9_14
  end
  subgraph J10["Задание 10"]
    S10_15["Стадия 15 · в плане"]:::plan
    S10_16["Стадия 16 · Задач 1 · 10 мс"]:::done
    S10_15 --> S10_16
  end
  subgraph J11["Задание 11"]
    S11_17["Стадия 17 · в плане"]:::plan
    S11_18["Стадия 18 · в плане"]:::plan
    S11_17 --> S11_18
    S11_19["Стадия 19 · Задач 1 · 10 мс"]:::done
    S11_18 --> S11_19
  end
```

```mermaid
flowchart LR
  classDef done fill:#d5f3ed,stroke:#007b73,color:#143649
  classDef plan fill:#f2f4f7,stroke:#8c9da9,color:#385162
  subgraph J12["Задание 12"]
    S12_20["Стадия 20 · Задач 6 · 362 мс"]:::done
  end
  subgraph J13["Задание 13"]
    S13_21["Стадия 21 · в плане"]:::plan
    S13_22["Стадия 22 · Задач 1 · 25 мс"]:::done
    S13_21 --> S13_22
  end
```
