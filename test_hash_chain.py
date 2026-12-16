"""Самопроверка хэш-цепочки, которую автор пишет в hash_chain.py.

Запуск из папки проекта:

    python -m unittest tests.test_hash_chain -v

Пока функции не написаны, тесты помечаются как пропущенные (skipped).
Когда всё написано правильно — все тесты зелёные (OK).
"""

import copy
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import hash_chain


def make_record(number):
    return {
        "case_id": f"case{number}",
        "timestamp": f"2026-01-0{number}T10:00:00.000+00:00",
        "activity": "answered",
        "category": "Интернет и Wi-Fi",
        "action": "ответил",
        "result": f"ответ из базы: KB-00{number}",
    }


def build_chain(length=3):
    """Строит маленький журнал из нескольких записей функцией add_hashes."""
    records = []
    for number in range(1, length + 1):
        last = records[-1] if records else None
        records.append(hash_chain.add_hashes(make_record(number), last))
    return records


class HashChainTests(unittest.TestCase):
    def setUp(self):
        try:
            self.records = build_chain()
            hash_chain.verify_chain([])
        except NotImplementedError:
            self.skipTest("hash_chain.py ещё не написан")

    def test_hash_looks_like_sha256(self):
        for record in self.records:
            self.assertRegex(record["hash"], r"^[0-9a-f]{64}$")

    def test_first_record_points_to_genesis(self):
        self.assertEqual(self.records[0]["prev_hash"], hash_chain.GENESIS_HASH)

    def test_each_record_points_to_previous(self):
        self.assertEqual(self.records[1]["prev_hash"], self.records[0]["hash"])
        self.assertEqual(self.records[2]["prev_hash"], self.records[1]["hash"])

    def test_original_fields_are_kept(self):
        for number, record in enumerate(self.records, start=1):
            for field, value in make_record(number).items():
                self.assertEqual(record[field], value)

    def test_hash_depends_on_content(self):
        changed = make_record(1)
        changed["action"] = "отказал"
        self.assertNotEqual(hash_chain.add_hashes(changed, None)["hash"], self.records[0]["hash"])

    def test_hash_depends_on_previous_record(self):
        first = hash_chain.add_hashes(make_record(2), None)
        second = hash_chain.add_hashes(make_record(2), self.records[0])
        self.assertNotEqual(first["hash"], second["hash"])

    def test_same_input_gives_same_hash(self):
        again = hash_chain.add_hashes(make_record(1), None)
        self.assertEqual(again["hash"], self.records[0]["hash"])

    def test_intact_chain_has_no_problems(self):
        self.assertEqual(hash_chain.verify_chain(self.records), [])
        self.assertEqual(hash_chain.verify_chain([]), [])

    def test_changed_field_is_detected(self):
        broken = copy.deepcopy(self.records)
        broken[1]["action"] = "отказал"
        problems = hash_chain.verify_chain(broken)
        self.assertTrue(problems, "изменённая запись должна обнаруживаться")
        self.assertTrue(any(re.search(r"\b2\b", problem) for problem in problems),
                        "в сообщении должен быть номер испорченной записи (2)")

    def test_changed_hash_is_detected(self):
        broken = copy.deepcopy(self.records)
        broken[0]["hash"] = "f" * 64
        self.assertTrue(hash_chain.verify_chain(broken))

    def test_deleted_record_is_detected(self):
        broken = [self.records[0], self.records[2]]
        self.assertTrue(hash_chain.verify_chain(broken))

    def test_swapped_records_are_detected(self):
        broken = [self.records[1], self.records[0], self.records[2]]
        self.assertTrue(hash_chain.verify_chain(broken))

    def test_record_without_hash_fields_is_detected(self):
        broken = copy.deepcopy(self.records)
        del broken[2]["hash"]
        self.assertTrue(hash_chain.verify_chain(broken))


if __name__ == "__main__":
    unittest.main()
