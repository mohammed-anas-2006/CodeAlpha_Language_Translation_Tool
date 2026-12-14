"""Flask app: serves the UI and a small JSON API."""
import os
import webbrowser
from threading import Timer

from flask import Flask, jsonify, render_template, request

from translator import LANGUAGES, TranslationError, Translator

app = Flask(__name__)
# Optional: set MYMEMORY_EMAIL to raise the free daily quota.
translator = Translator(email=os.environ.get("MYMEMORY_EMAIL"))


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/languages")
def languages():
    return jsonify([{"code": code, "name": name} for code, name in LANGUAGES.items()])


@app.post("/api/translate")
def translate():
    data = request.get_json(silent=True) or {}
    try:
        result = translator.translate(
            data.get("text"), data.get("source"), data.get("target")
        )
    except TranslationError as error:
        return jsonify({"error": error.message}), error.status
    return jsonify({"translation": result})


def open_browser():
    webbrowser.open_new("http://127.0.0.1:5000")


if __name__ == "__main__":
    # WERKZEUG_RUN_MAIN prevents opening two browser tabs when debug=True reloads.
    if not os.environ.get("WERKZEUG_RUN_MAIN"):
        Timer(1.0, open_browser).start()
    app.run(debug=True)