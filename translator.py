import html
import re

import requests

API_URL = "https://api.mymemory.translated.net/get"
MAX_CHUNK_BYTES = 450   # the API accepts at most 500 bytes per request
MAX_INPUT_CHARS = 5000

LANGUAGES = {
    "af": "Afrikaans", "ar": "Arabic", "bn": "Bengali", "zh-CN": "Chinese (Simplified)",
    "zh-TW": "Chinese (Traditional)", "cs": "Czech", "da": "Danish", "nl": "Dutch",
    "en": "English", "fi": "Finnish", "fr": "French", "de": "German", "el": "Greek",
    "gu": "Gujarati", "he": "Hebrew", "hi": "Hindi", "hu": "Hungarian",
    "id": "Indonesian", "it": "Italian", "ja": "Japanese", "kn": "Kannada",
    "ko": "Korean", "ml": "Malayalam", "mr": "Marathi", "ne": "Nepali",
    "no": "Norwegian", "pl": "Polish", "pt": "Portuguese", "pa": "Punjabi",
    "ro": "Romanian", "ru": "Russian", "es": "Spanish", "sv": "Swedish",
    "ta": "Tamil", "te": "Telugu", "th": "Thai", "tr": "Turkish",
    "uk": "Ukrainian", "ur": "Urdu", "vi": "Vietnamese",
}


class TranslationError(Exception):
    """An error message that is safe to show the user, plus an HTTP status."""

    def __init__(self, message, status=502):
        super().__init__(message)
        self.message = message
        self.status = status


def split_into_chunks(line, limit=MAX_CHUNK_BYTES):
    """Split a line into chunks of at most `limit` bytes, keeping sentences together."""
    # Step 1: break the line into small pieces (sentences, or words if a sentence is too long)
    pieces = []
    for sentence in re.split(r"(?<=[.!?\u0964])\s+", line.strip()):
        if len(sentence.encode("utf-8")) <= limit:
            pieces.append(sentence)
            continue
        for word in sentence.split(" "):
            while len(word.encode("utf-8")) > limit:   # a huge word, like a long URL
                pieces.append(word[:limit // 4])       # 4 bytes is the most one character uses
                word = word[limit // 4:]
            pieces.append(word)

    # Step 2: join pieces back together as long as they still fit in one chunk
    chunks = []
    current = ""
    for piece in pieces:
        joined = (current + " " + piece).strip()
        if len(joined.encode("utf-8")) <= limit:
            current = joined
        else:
            chunks.append(current)
            current = piece
    if current:
        chunks.append(current)
    return chunks


class Translator:
    def __init__(self, email=None, timeout=10, session=None):
        self.email = email   # optional: gives a bigger free daily limit
        self.timeout = timeout
        self.session = session or requests.Session()

    def translate(self, text, source, target):
        text = (text or "").strip()
        if not text:
            raise TranslationError("Enter some text to translate.", 400)
        if len(text) > MAX_INPUT_CHARS:
            raise TranslationError(f"Text is too long. The limit is {MAX_INPUT_CHARS} characters.", 400)
        if source not in LANGUAGES or target not in LANGUAGES:
            raise TranslationError("Choose a supported language.", 400)
        if source == target:
            raise TranslationError("Pick two different languages.", 400)

        # Translate line by line so paragraphs and blank lines are kept
        results = []
        for line in text.split("\n"):
            if line.strip():
                parts = [self._translate_chunk(chunk, source, target)
                         for chunk in split_into_chunks(line)]
                results.append(" ".join(parts))
            else:
                results.append("")
        return "\n".join(results)

    def _translate_chunk(self, text, source, target):
        params = {"q": text, "langpair": f"{source}|{target}"}
        if self.email:
            params["de"] = self.email

        try:
            response = self.session.get(API_URL, params=params, timeout=self.timeout)
        except requests.Timeout:
            raise TranslationError("The translation service took too long to respond. Try again.", 504)
        except requests.RequestException:
            raise TranslationError("Could not reach the translation service. Check your internet connection.", 502)

        try:
            data = response.json()
        except ValueError:
            raise TranslationError("The translation service sent an unreadable response.", 502)

        status = str(data.get("responseStatus", response.status_code))
        translated = (data.get("responseData") or {}).get("translatedText") or ""

        # When the free limit is reached, MyMemory puts a warning in the translated text
        if status == "429" or "MYMEMORY WARNING" in translated.upper():
            raise TranslationError("The daily free translation limit is used up. Try again tomorrow.", 429)
        if status != "200" or not translated:
            message = data.get("responseDetails") or "The translation service could not translate this text."
            raise TranslationError(str(message), 502)

        return html.unescape(translated)
