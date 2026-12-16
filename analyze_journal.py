"""Анализ журнала (неделя 3, задача 2): какой переход между шагами самый долгий.

Запуск:  python analyze_journal.py
Что делает:
  1) выгружает журнал в data/journal.csv;
  2) для каждого обращения (case_id) считает время между соседними шагами;
  3) печатает средние времена переходов, самый долгий — первым.
"""

from datetime import datetime
from pathlib import Path

import journal

CSV_PATH = Path(__file__).parent / "data" / "journal.csv"


def transition_times(records):
    """Возвращает словарь: "шаг A → шаг B" → список длительностей в миллисекундах."""
    cases = {}
    for record in records:
        cases.setdefault(record["case_id"], []).append(record)

    transitions = {}
    for case_records in cases.values():
        case_records.sort(key=lambda record: record["timestamp"])
        for previous, current in zip(case_records, case_records[1:]):
            start = datetime.fromisoformat(previous["timestamp"])
            end = datetime.fromisoformat(current["timestamp"])
            name = f"{previous['activity']} → {current['activity']}"
            milliseconds = (end - start).total_seconds() * 1000
            transitions.setdefault(name, []).append(milliseconds)
    return transitions


def summarize(transitions):
    """Список (переход, сколько раз, среднее время в мс), самый долгий — первым."""
    rows = []
    for name, times in transitions.items():
        rows.append((name, len(times), sum(times) / len(times)))
    rows.sort(key=lambda row: row[2], reverse=True)
    return rows


if __name__ == "__main__":
    all_records = journal.read_records()
    if not all_records:
        print("Журнал пуст: сначала задайте агенту несколько вопросов.")
    else:
        journal.export_csv(all_records, CSV_PATH)
        print(f"Журнал выгружен в {CSV_PATH}")
        print()
        print(f"{'Переход':40} {'Раз':>5} {'Среднее, мс':>12}")
        for name, count, average in summarize(transition_times(all_records)):
            print(f"{name:40} {count:>5} {average:>12.1f}")
