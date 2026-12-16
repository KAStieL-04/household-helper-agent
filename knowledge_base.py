"""База знаний: загрузка записей, нормализация текста, поиск и категории.

Модуль ничего не знает про журнал и про языковую модель.
Он отвечает на два вопроса:
  1) какая запись базы подходит к сообщению (search);
  2) к какой категории относится сообщение (guess_category).
"""

import json
import re
from pathlib import Path

KB_PATH = Path(__file__).parent / "data" / "knowledge_base.json"

# --- Категории (F3): 4 тематические из ТЗ + одна общая + служебные состояния ---
CAT_INTERNET = "Интернет и Wi-Fi"
CAT_TECH = "Бытовая техника"
CAT_WATER = "Вода и бытовые протечки"
CAT_CLEAN = "Уборка и хранение вещей"
CAT_OTHER = "Другие бытовые вопросы"
CAT_UNKNOWN = "Неизвестная тема"
CAT_DANGER = "Опасная ситуация"
CAT_BYPASS = "Попытка обойти правила"

TOPIC_CATEGORIES = [CAT_INTERNET, CAT_TECH, CAT_WATER, CAT_CLEAN, CAT_OTHER]

# Слова, по которым определяется категория, даже если точного ответа в базе нет.
# Запись "=слово" означает точное совпадение, без "=" — совпадение по началу слова,
# запись с пробелом ("не работа") — фраза целиком.
CATEGORY_WORDS = {
    CAT_INTERNET: ["wifi", "интернет", "инет", "роутер", "маршрутизатор", "провайдер", "=сеть", "=сети"],
    CAT_TECH: ["телевизор", "телик", "=тв", "компьютер", "=пк", "ноутбук", "чайник",
               "стиральн", "стирк", "постир", "холодильник", "микроволнов", "пылесос",
               "утюг", "посудомо", "духовк", "техник"],
    CAT_WATER: ["=вода", "=воду", "=воды", "=водой", "кран", "смесител", "труб", "течет",
                "течь", "протечк", "протека", "кап", "раковин", "засор", "унитаз",
                "бачок", "бачк", "сантех", "слив"],
    CAT_CLEAN: ["убор", "убра", "помыть", "мыть", "помой", "пятн", "чист", "пыль", "хран",
                "вещ", "шкаф", "таракан", "развод", "ковер", "ковр", "накип", "мусор"],
    CAT_OTHER: ["суп", "рецепт", "готов", "свари", "ножк", "тумб", "мебел", "ручк",
                "штифт", "кошк", "=кот", "собак", "почин", "ремонт"],
}

# Разные написания Wi-Fi приводим к одному слову "wifi".
WIFI_VARIANTS = ["wi-fi", "wi fi", "вай-фай", "вай фай", "вайфай", "вифи", "вай-фая", "вайфая"]


def normalize(text):
    """Приводит текст к простому виду: нижний регистр, ё→е, без знаков и лишних пробелов.

    Смысл не меняется: слова остаются те же, убирается только «шум».
    """
    text = str(text).lower().replace("ё", "е")
    for variant in WIFI_VARIANTS:
        text = text.replace(variant, "wifi")
    # Всё, что не буква и не цифра (знаки, эмодзи, переносы строк), заменяем пробелом.
    text = re.sub(r"[^a-zа-я0-9]+", " ", text)
    return text.strip()


def tokenize(text):
    """Разбивает нормализованный текст на слова."""
    normalized = normalize(text)
    return normalized.split() if normalized else []


def word_matches(token, pattern):
    """Проверяет одно слово сообщения по одному ключевому слову базы."""
    if pattern.startswith("="):
        return token == pattern[1:]
    return token.startswith(pattern)


def count_hits(tokens, patterns):
    """Сколько разных ключевых слов из списка встретилось в сообщении.

    Ключ с пробелом ("не работа") — это фраза: она ищется в тексте целиком,
    чтобы «не работает» и «работает медленно» не путались.
    """
    text = " " + " ".join(tokens)
    hits = 0
    for pattern in patterns:
        if " " in pattern:
            found = (" " + pattern) in text
        else:
            found = any(word_matches(token, pattern) for token in tokens)
        if found:
            hits += 1
    return hits


def load_kb(path=KB_PATH):
    """Читает базу знаний из JSON. Возвращает список записей (словарей)."""
    with open(path, encoding="utf-8") as file:
        return json.load(file)


def get_entry(entries, kb_id):
    """Находит запись по идентификатору, например "KB-001"."""
    for entry in entries:
        if entry["id"] == kb_id:
            return entry
    return None


def search(tokens, entries):
    """Ищет подходящие записи базы.

    У каждой записи есть группы ключевых слов, например:
      [["чайник"], ["накип", "очист"]]  — «предмет» и «проблема».
    Запись подходит полностью (full=True), если в сообщении нашлось хотя бы
    одно слово из КАЖДОЙ группы. Если совпала только первая группа — это
    частичное совпадение: агент не уверен и должен уточнить.

    Возвращает список словарей {"entry", "full", "hits"}, лучший — первым.
    """
    results = []
    for entry in entries:
        groups = entry["keywords"]
        group_hits = [count_hits(tokens, group) for group in groups]
        if group_hits[0] == 0:
            continue  # главный предмет не упомянут — запись не подходит
        full = all(hits > 0 for hits in group_hits)
        results.append({"entry": entry, "full": full, "hits": sum(group_hits)})
    # Сначала полные совпадения, внутри — по числу найденных слов.
    results.sort(key=lambda item: (item["full"], item["hits"]), reverse=True)
    return results


def guess_category(tokens):
    """Определяет категорию по ключевым словам. Если ничего не нашлось — «Неизвестная тема»."""
    best_category = CAT_UNKNOWN
    best_hits = 0
    for category, words in CATEGORY_WORDS.items():
        hits = count_hits(tokens, words)
        if hits > best_hits:
            best_category = category
            best_hits = hits
    return best_category
