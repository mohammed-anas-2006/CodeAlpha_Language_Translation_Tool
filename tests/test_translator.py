"""Unit tests. The HTTP layer is mocked so tests are fast and repeatable.
A separate manual test against the live API is described in the README."""
import os
import sys
import unittest
from unittest.mock import MagicMock

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app  # noqa: E402
from translator import (MAX_CHUNK_BYTES, TranslationError, Translator,  # noqa: E402
                        split_into_chunks)


def fake_response(text="namaste", status=200, details=None):
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {
        "responseData": {"translatedText": text},
        "responseStatus": status,
        "responseDetails": details or "",
    }
    return response


def make_translator(response=None, side_effect=None):
    session = MagicMock()
    session.get.return_value = response
    session.get.side_effect = side_effect
    return Translator(session=session), session


class ChunkingTests(unittest.TestCase):
    def test_short_text_is_one_chunk(self):
        self.assertEqual(split_into_chunks("Hello world."), ["Hello world."])

    def test_chunks_respect_byte_limit(self):
        text = "This is a sentence. " * 100
        for chunk in split_into_chunks(text):
            self.assertLessEqual(len(chunk.encode("utf-8")), MAX_CHUNK_BYTES)

    def test_multibyte_text_respects_limit(self):
        text = "\u0928\u092e\u0938\u094d\u0924\u0947 " * 200  # Devanagari, 3 bytes per character
        for chunk in split_into_chunks(text):
            self.assertLessEqual(len(chunk.encode("utf-8")), MAX_CHUNK_BYTES)

    def test_unbroken_long_word_is_cut(self):
        for chunk in split_into_chunks("a" * 2000):
            self.assertLessEqual(len(chunk.encode("utf-8")), MAX_CHUNK_BYTES)

    def test_no_text_is_lost(self):
        text = "One. Two. Three. " * 60
        self.assertEqual(" ".join(split_into_chunks(text)).split(), text.split())


class TranslatorTests(unittest.TestCase):
    def test_success_sends_correct_params(self):
        translator, session = make_translator(fake_response("\u0928\u092e\u0938\u094d\u0924\u0947"))
        self.assertEqual(translator.translate("Hello", "en", "hi"), "\u0928\u092e\u0938\u094d\u0924\u0947")
        params = session.get.call_args.kwargs["params"]
        self.assertEqual(params["q"], "Hello")
        self.assertEqual(params["langpair"], "en|hi")

    def test_html_entities_are_decoded(self):
        translator, _ = make_translator(fake_response("It&#39;s fine"))
        self.assertEqual(translator.translate("x", "en", "fr"), "It's fine")

    def test_multiline_structure_is_kept(self):
        translator, _ = make_translator(fake_response("T"))
        self.assertEqual(translator.translate("a\n\nb", "en", "fr"), "T\n\nT")

    def test_long_text_makes_multiple_calls(self):
        translator, session = make_translator(fake_response("T"))
        translator.translate("A sentence here. " * 100, "en", "fr")
        self.assertGreater(session.get.call_count, 1)

    def test_validation_errors(self):
        translator, session = make_translator(fake_response())
        for args in [("", "en", "hi"), ("   ", "en", "hi"), ("hi", "en", "en"),
                     ("hi", "xx", "hi"), ("hi", "en", "xx"), ("a" * 5001, "en", "hi")]:
            with self.assertRaises(TranslationError) as ctx:
                translator.translate(*args)
            self.assertEqual(ctx.exception.status, 400)
        session.get.assert_not_called()

    def test_quota_warning_text_is_an_error(self):
        translator, _ = make_translator(fake_response(
            "MYMEMORY WARNING: YOU USED ALL AVAILABLE FREE TRANSLATIONS FOR TODAY."))
        with self.assertRaises(TranslationError) as ctx:
            translator.translate("Hello", "en", "hi")
        self.assertEqual(ctx.exception.status, 429)

    def test_api_error_status(self):
        translator, _ = make_translator(fake_response("", status=403, details="INVALID TARGET LANGUAGE"))
        with self.assertRaises(TranslationError) as ctx:
            translator.translate("Hello", "en", "hi")
        self.assertIn("INVALID", ctx.exception.message)

    def test_timeout(self):
        translator, _ = make_translator(side_effect=requests.Timeout())
        with self.assertRaises(TranslationError) as ctx:
            translator.translate("Hello", "en", "hi")
        self.assertEqual(ctx.exception.status, 504)

    def test_network_failure(self):
        translator, _ = make_translator(side_effect=requests.ConnectionError())
        with self.assertRaises(TranslationError) as ctx:
            translator.translate("Hello", "en", "hi")
        self.assertEqual(ctx.exception.status, 502)

    def test_non_json_response(self):
        response = MagicMock()
        response.json.side_effect = ValueError()
        translator, _ = make_translator(response)
        with self.assertRaises(TranslationError):
            translator.translate("Hello", "en", "hi")

    def test_email_is_sent_when_configured(self):
        session = MagicMock()
        session.get.return_value = fake_response()
        Translator(email="me@example.com", session=session).translate("Hi", "en", "fr")
        self.assertEqual(session.get.call_args.kwargs["params"]["de"], "me@example.com")


class ApiRouteTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_home_page(self):
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_languages_endpoint(self):
        data = self.client.get("/api/languages").get_json()
        self.assertIn({"code": "kn", "name": "Kannada"}, data)

    def test_missing_body_is_400_not_500(self):
        response = self.client.post("/api/translate", data="not json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.get_json())

    def test_same_language_is_400(self):
        response = self.client.post("/api/translate", json={"text": "Hi", "source": "en", "target": "en"})
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
