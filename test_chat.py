import io
import json
import unittest
from unittest.mock import patch

from chat import ask_openai, has_place_hint, needs_live_search


class ChatSearchTests(unittest.TestCase):
    def test_current_and_local_questions_require_search(self):
        for message in (
            "¿Cómo está el clima?",
            "Where can I buy a fan?",
            "¿Cómo llego al hospital?",
        ):
            with self.subTest(message=message):
                self.assertTrue(needs_live_search(message))
        self.assertFalse(needs_live_search("Contame un chiste"))

    def test_local_search_needs_a_real_area_or_city(self):
        self.assertFalse(has_place_hint("Where to buy a fan?"))
        self.assertTrue(has_place_hint("Where can I buy a fan in Córdoba?"))

    def test_weather_sends_web_search_and_returns_clickable_sources(self):
        api_result = {
            "output": [{
                "type": "message",
                "content": [{
                    "type": "output_text",
                    "text": "Hoy hará fresco.",
                    "annotations": [{
                        "type": "url_citation",
                        "title": "Pronóstico",
                        "url": "https://weather.example/cordoba",
                    }],
                }],
            }],
        }
        with patch("chat.urlopen", return_value=io.BytesIO(json.dumps(api_result).encode())) as open_url:
            answer = ask_openai("test-key", [], "¿Cómo está el clima?", "Córdoba, Argentina")
        request = open_url.call_args.args[0]
        sent = json.loads(request.data)
        self.assertEqual(sent["tools"], [{"type": "web_search", "search_context_size": "low"}])
        self.assertEqual(sent["tool_choice"], "required")
        self.assertIn("Córdoba, Argentina", sent["instructions"])
        self.assertIn("[Pronóstico](https://weather.example/cordoba)", answer)

    def test_weather_without_configured_area_is_allowed_to_ask_first(self):
        api_result = {"output": [{"type": "message", "content": [{
            "type": "output_text", "text": "¿En qué ciudad estás?", "annotations": [],
        }]}]}
        with patch("chat.urlopen", return_value=io.BytesIO(json.dumps(api_result).encode())) as open_url:
            answer = ask_openai("test-key", [], "¿Cómo está el clima?")
        self.assertIn("¿En qué ciudad", answer)
        self.assertEqual(json.loads(open_url.call_args.args[0].data)["tool_choice"], "none")

    def test_route_without_origin_asks_before_searching(self):
        api_result = {"output": [{"type": "message", "content": [{
            "type": "output_text", "text": "¿Desde dónde salís?", "annotations": [],
        }]}]}
        with patch("chat.urlopen", return_value=io.BytesIO(json.dumps(api_result).encode())) as open_url:
            ask_openai("test-key", [], "¿Cómo llego al hospital?")
        self.assertEqual(json.loads(open_url.call_args.args[0].data)["tool_choice"], "none")

    def test_follow_up_city_answer_starts_the_live_search(self):
        api_result = {"output": [{"type": "message", "content": [{
            "type": "output_text", "text": "El pronóstico de Rosario...", "annotations": [],
        }]}]}
        history = [
            {"role": "user", "content": "¿Cómo está el clima?"},
            {"role": "assistant", "content": "¿En qué ciudad estás?"},
        ]
        with patch("chat.urlopen", return_value=io.BytesIO(json.dumps(api_result).encode())) as open_url:
            ask_openai("test-key", history, "Rosario")
        self.assertEqual(json.loads(open_url.call_args.args[0].data)["tool_choice"], "required")


if __name__ == "__main__":
    unittest.main()
