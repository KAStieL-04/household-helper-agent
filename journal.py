"""Журнал событий (F5), отчёт и экспорт в CSV (F7).

Каждая строка файла data/journal.jsonl — одна запись в формате JSON.
В журнал НЕ пишется текст сообщения и персональные данные: только время,
категория, шаг обработки, действие и короткий результат.

Поля prev_hash и hash добавляет модуль hash_chain.py (его пишет автор проекта).
"""

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

import hash_chain

JOURNAL_PATH = Path(__file__).parent / "data" / "journal.jsonl"

# Порядок столбцов в журнале и в CSV.
FIELDS = ["case_id", "timestamp", "activity", "category", "action", "result",
          "prev_hash", "hash"]

# Итоговые действия агента (F5).
ACTION_ANSWERED = "ответил"
ACTION_HANDOFF = "передал человеку"
ACTION_REFUSED = "отказал"


def read_records(path=None):
    """Читает журнал. Возвращает список записей; испорченные строки пропускает."""
    path = Path(path or JOURNAL_PATH)
    records = []
    if not path.exists():
        return records
    with open(path, encoding="utf-8") as file:
        for line in file:
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                # Строку испортили вручную. Отчёт её пропустит,
                # а verify_journal.py отдельно сообщит о ней.
                continue
    return records


def log_event(case_id, activity, category="", action="", result="", path=None):
    """Дописывает одну запись в конец журнала и возвращает её.

    case_id  — номер обращения (один на все шаги одного сообщения);
    activity — шаг обработки: received, safety_check, llm_call, kb_search, answered...
    action   — итоговое действие (заполняется только на последнем шаге).
    """
    path = Path(path or JOURNAL_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)

    record = {
        "case_id": case_id,
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "activity": activity,
        "category": category,
        "action": action,
        "result": result,
    }

    existing = read_records(path)
    last_record = existing[-1] if existing else None
    try:
        record = hash_chain.add_hashes(record, last_record)
    except NotImplementedError:
        # Хэш-цепочка ещё не написана: ведём журнал без хэшей, программа не падает.
        record["prev_hash"] = ""
        record["hash"] = ""

    with open(path, "a", encoding="utf-8") as file:
        file.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record


def chain_is_implemented():
    """True, если автор уже написал функции в hash_chain.py."""
    try:
        hash_chain.verify_chain([])
    except NotImplementedError:
        return False
    except Exception:
        return True
    return True


def build_report(records):
    """Сводка по журналу для команды /report.

    Считаются только итоговые записи (те, у которых заполнено поле action):
    одно сообщение пользователя = одно обращение.
    """
    final_records = [record for record in records if record.get("action")]
    by_category = {}
    by_action = {ACTION_ANSWERED: 0, ACTION_HANDOFF: 0, ACTION_REFUSED: 0}
    for record in final_records:
        category = record.get("category") or "без категории"
        by_category[category] = by_category.get(category, 0) + 1
        action = record["action"]
        by_action[action] = by_action.get(action, 0) + 1
    fallback_cases = {record["case_id"] for record in records
                      if record.get("activity") == "llm_unavailable"}
    return {
        "total": len(final_records),
        "by_category": by_category,
        "by_action": by_action,
        "handoffs": by_action[ACTION_HANDOFF],
        "fallback": len(fallback_cases),
    }


def report_as_text(report):
    """Превращает сводку в текст для показа в чате."""
    lines = [f"Всего обращений: {report['total']}", "", "По категориям:"]
    if not report["by_category"]:
        lines.append("— журнал пока пуст")
    for category, count in sorted(report["by_category"].items()):
        lines.append(f"— {category}: {count}")
    lines += [
        "",
        f"Ответил сам: {report['by_action'][ACTION_ANSWERED]}",
        f"Передано человеку: {report['handoffs']}",
        f"Отказано: {report['by_action'][ACTION_REFUSED]}",
        f"Обработано в запасном режиме (модель недоступна): {report['fallback']}",
    ]
    return "\n".join(lines)


def export_csv(records, csv_path):
    """Сохраняет журнал в CSV (разделитель «;», открывается в Excel и LibreOffice)."""
    csv_path = Path(csv_path)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    # utf-8-sig — чтобы Excel правильно показал русские буквы.
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS, delimiter=";", extrasaction="ignore")
        writer.writeheader()
        for record in records:
            writer.writerow(record)
    return csv_path
