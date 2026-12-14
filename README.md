# Language Translation Tool

A web app that translates text between 40 languages, built for the CodeAlpha
Artificial Intelligence Internship (Task 1).

## Features
- Real translations from the [MyMemory Translation API](https://mymemory.translated.net/doc/spec.php) (no hardcoded text)
- 40 languages, including Kannada, Hindi, Tamil, Telugu and Urdu
- Swap languages in one click
- Copy the result to the clipboard
- Listen to the result with the browser's text-to-speech
- Recent translations, saved in your browser
- Long text is split automatically to fit the API's 500-byte limit
- Clear error messages for network problems, timeouts and quota limits
- Clean white design that works on phones and desktops

## Tech stack
Python 3, Flask, Requests, HTML, CSS, JavaScript.

## Project structure
```
app.py            Flask routes (UI and JSON API)
translator.py     API client: validation, chunking, error handling
templates/        index.html
static/           style.css, app.js
tests/            unit tests
```

## Run it
```bash
git clone https://github.com/<your-username>/CodeAlpha_Language_Translation_Tool.git
cd CodeAlpha_Language_Translation_Tool
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000.

The free API allows about 5,000 characters a day per IP. To raise this, set an
email address before starting the app: `export MYMEMORY_EMAIL=you@example.com`
(Windows PowerShell: `$env:MYMEMORY_EMAIL="you@example.com"`).

## Tests
```bash
python -m unittest discover tests -v
```
The unit tests mock the HTTP layer. To check the live API, run the app and
translate "Hello, how are you?" from English to Hindi.

## Limits
- Maximum 5,000 characters per translation.
- Voice playback depends on the voices installed in your browser or operating system.

## Credits
Translations by MyMemory.
