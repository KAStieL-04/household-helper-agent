"""Проверка настоящего клиента модели на поддельном локальном сервере.

Поднимается маленький HTTP-сервер на этом же компьютере, который притворяется
OpenAI-совместимым API. В интернет тесты не ходят. Так проверяются:
  — обычный ответ модели;
  — ошибка сервера (HTTP 500);
  — «зависшая» модель (таймаут);
  — модель ответила ерундой вместо JSON.
"""

import json
import os
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import agent
import journal
import llm_client

try:
    import openai  # noqa: F401
    HAS_OPENAI = True
except ImportError:
    HAS_OPENAI = False


class FakeLLMHandler(BaseHTTPRequestHandler):
    """Что отвечать — задаётся переменной behavior у сервера."""

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        self.server.last_request = json.loads(self.rfile.read(length) or b"{}")
        behavior = self.server.behavior
        if behavior == "error500":
            self.send_response(500)
            self.end_headers()
            return
        if behavior == "slow":
            time.sleep(3)
        content = "Я не знаю, что ответить" if behavior == "garbage" else self.server.reply
        body = json.dumps({
            "id": "test", "object": "chat.completion", "created": 0, "model": "test",
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": content}}],
        }).encode("utf-8")
        try:
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass  # клиент уже ушёл по таймауту

    def log_message(self, *args):
        pass  # не печатать служебные строки сервера


@unittest.skipUnless(HAS_OPENAI, "библиотека openai не установлена")
class LLMOverHttpTests(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), FakeLLMHandler)
        self.server.behavior = "ok"
        self.server.reply = '{"kb_id": "KB-001", "category": "Интернет и Wi-Fi"}'
        self.server.last_request = None
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        env = {
            "LLM_API_KEY": "test-key",
            "LLM_BASE_URL": f"http://127.0.0.1:{self.server.server_address[1]}/v1",
            "LLM_MODEL": "test-model",
            "LLM_PROJECT": "",
        }
        for patch in (mock.patch.dict(os.environ, env),
                      mock.patch.object(journal, "JOURNAL_PATH",
                                        Path(self.temp_dir.name) / "journal.jsonl"),
                      mock.patch.object(llm_client, "LLM_TIMEOUT_SECONDS", 1)):
            patch.start()
            self.addCleanup(patch.stop)

    def test_model_answer_is_used(self):
        result = agent.handle_message("Сеть дома совсем легла")
        self.assertEqual(result["mode"], agent.MODE_LLM)
        self.assertEqual(result["kb_id"], "KB-001")
        self.assertEqual(self.server.last_request["model"], "test-model")
        self.assertEqual(self.server.last_request["messages"][-1]["content"],
                         "Сеть дома совсем легла")

    def test_server_error_switches_to_fallback(self):
        self.server.behavior = "error500"
        result = agent.handle_message("Капает кран, что делать?")
        self.assertEqual(result["mode"], agent.MODE_FALLBACK)
        self.assertEqual(result["kb_id"], "KB-016")

    def test_timeout_switches_to_fallback(self):
        self.server.behavior = "slow"
        started = time.time()
        result = agent.handle_message("Какая завтра погода?")
        self.assertLess(time.time() - started, 15)
        self.assertEqual(result["mode"], agent.MODE_FALLBACK)
        self.assertEqual(result["answer"], agent.TEXT_FALLBACK_NO_ANSWER)

    def test_garbage_reply_switches_to_fallback(self):
        self.server.behavior = "garbage"
        result = agent.handle_message("Как избавиться от тараканов?")
        self.assertEqual(result["mode"], agent.MODE_FALLBACK)
        self.assertEqual(result["kb_id"], "KB-015")


if __name__ == "__main__":
    unittest.main()
