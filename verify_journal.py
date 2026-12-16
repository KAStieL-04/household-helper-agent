"""Проверка целостности журнала (F6).

Запуск:  python verify_journal.py            (проверяет data/journal.jsonl)
         python verify_journal.py путь.jsonl  (проверяет другой файл)

Этот скрипт только читает файл и печатает результат.
Сама проверка цепочки — функция verify_chain в hash_chain.py (её пишет автор).
"""

import json
import sys
from pathlib import Path

import hash_chain
import journal


def load_lines(path):
    """Читает журнал построчно. Возвращает (записи, проблемы чтения)."""
    records = []
    problems = []
    with open(path, encoding="utf-8") as file:
        for number, line in enumerate(file, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                problems.append(f"Строка {number}: это не JSON — запись испорчена")
    return records, problems


def check_journal(path=None):
    """Проверяет журнал. Возвращает (всё ли в порядке, список строк для показа)."""
    path = Path(path or journal.JOURNAL_PATH)
    if not path.exists():
        return True, [f"Журнал {path.name} пока не создан — проверять нечего."]

    records, problems = load_lines(path)
    try:
        problems += hash_chain.verify_chain(records)
    except NotImplementedError:
        return False, ["Хэш-цепочка ещё не написана: заполните функции в hash_chain.py "
                       "(подсказка — docs/hash_chain_howto.md)."]

    if problems:
        return False, ["ЦЕПОЧКА НАРУШЕНА:"] + problems
    return True, [f"Цепочка цела. Проверено записей: {len(records)}."]


if __name__ == "__main__":
    journal_path = sys.argv[1] if len(sys.argv) > 1 else None
    is_ok, messages = check_journal(journal_path)
    for message in messages:
        print(message)
    sys.exit(0 if is_ok else 1)
