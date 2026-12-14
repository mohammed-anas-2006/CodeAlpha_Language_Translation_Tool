const sourceSelect = document.getElementById("source");
const targetSelect = document.getElementById("target");
const swapButton = document.getElementById("swap");
const inputBox = document.getElementById("input");
const outputBox = document.getElementById("output");
const countText = document.getElementById("count");
const clearButton = document.getElementById("clear");
const translateButton = document.getElementById("translate");
const copyButton = document.getElementById("copy");
const speakButton = document.getElementById("speak");
const statusBox = document.getElementById("status");
const historySection = document.getElementById("history-section");
const historyList = document.getElementById("history");
const clearHistoryButton = document.getElementById("clear-history");

const HISTORY_KEY = "translation-history";
const MAX_HISTORY = 8;
let lastTranslation = "";

// Show a message under the buttons. type is "ok", "error" or empty.
function setStatus(message, type) {
  statusBox.textContent = message;
  statusBox.className = "status " + (type || "");
}

// Show the translated text (or the placeholder when text is empty).
function showOutput(text) {
  lastTranslation = text;
  if (text) {
    outputBox.textContent = text;
    outputBox.classList.remove("placeholder");
  } else {
    outputBox.textContent = "The translation appears here";
    outputBox.classList.add("placeholder");
  }
  copyButton.disabled = !text;
  speakButton.disabled = !text;
}

function selectedName(select) {
  return select.options[select.selectedIndex].textContent;
}

function updateCount() {
  countText.textContent = inputBox.value.length + " / 5000";
}

// Fill both dropdowns with the languages from our Flask server.
async function loadLanguages() {
  try {
    const response = await fetch("/api/languages");
    const languages = await response.json();
    for (const language of languages) {
      sourceSelect.add(new Option(language.name, language.code));
      targetSelect.add(new Option(language.name, language.code));
    }
    sourceSelect.value = "en";
    targetSelect.value = "hi";
  } catch (error) {
    setStatus("Could not load the language list. Refresh the page.", "error");
  }
}

// Send the text to our Flask server, which calls the MyMemory API.
async function translate() {
  const text = inputBox.value.trim();
  if (!text) {
    setStatus("Enter some text to translate.", "error");
    return;
  }
  if (sourceSelect.value === targetSelect.value) {
    setStatus("Pick two different languages.", "error");
    return;
  }

  translateButton.disabled = true;
  translateButton.textContent = "Translating...";
  setStatus("", "");

  try {
    const response = await fetch("/api/translate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        text: text,
        source: sourceSelect.value,
        target: targetSelect.value,
      }),
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || "Translation failed.");
    }
    showOutput(data.translation);
    saveHistory(text, data.translation);
    setStatus("Translated.", "ok");
  } catch (error) {
    showOutput("");
    setStatus(error.message || "Something went wrong. Try again.", "error");
  }

  translateButton.disabled = false;
  translateButton.textContent = "Translate";
}

async function copyText() {
  try {
    await navigator.clipboard.writeText(lastTranslation);
    setStatus("Copied to clipboard.", "ok");
  } catch (error) {
    setStatus("Could not copy. Select the text and press Ctrl + C.", "error");
  }
}

// Read the translation aloud with the browser's built-in voices.
function speakText() {
  if (!("speechSynthesis" in window)) {
    setStatus("Your browser does not support speech.", "error");
    return;
  }
  const utterance = new SpeechSynthesisUtterance(lastTranslation);
  utterance.lang = targetSelect.value;
  speechSynthesis.cancel();
  speechSynthesis.speak(utterance);

  // Some devices have no voice for every language, so warn the user.
  const languageCode = utterance.lang.split("-")[0];
  const hasVoice = speechSynthesis.getVoices().some(function (voice) {
    return voice.lang.toLowerCase().startsWith(languageCode.toLowerCase());
  });
  if (hasVoice) {
    setStatus("", "");
  } else {
    setStatus("No " + selectedName(targetSelect) + " voice found on this device, so you may hear nothing.", "error");
  }
}

// ----- History (saved in the browser with localStorage) -----

function loadHistory() {
  try {
    return JSON.parse(localStorage.getItem(HISTORY_KEY)) || [];
  } catch (error) {
    return [];
  }
}

function saveHistory(text, translation) {
  const entry = {
    text: text,
    translation: translation,
    source: sourceSelect.value,
    target: targetSelect.value,
    sourceName: selectedName(sourceSelect),
    targetName: selectedName(targetSelect),
  };
  // remove an older copy of the same translation, then add the new one on top
  const items = loadHistory().filter(function (item) {
    return !(item.text === text && item.source === entry.source && item.target === entry.target);
  });
  items.unshift(entry);
  try {
    localStorage.setItem(HISTORY_KEY, JSON.stringify(items.slice(0, MAX_HISTORY)));
  } catch (error) {
    // history is optional, so ignore storage errors
  }
  showHistory();
}

function showHistory() {
  const items = loadHistory();
  historyList.replaceChildren();
  historySection.hidden = items.length === 0;

  for (const item of items) {
    const row = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";

    const pair = document.createElement("span");
    pair.className = "pair";
    pair.textContent = item.sourceName + " to " + item.targetName;

    const snippet = document.createElement("span");
    snippet.className = "snippet";
    snippet.textContent = item.text + "  \u2192  " + item.translation;

    button.append(pair, snippet);
    button.addEventListener("click", function () {
      sourceSelect.value = item.source;
      targetSelect.value = item.target;
      inputBox.value = item.text;
      updateCount();
      showOutput(item.translation);
      setStatus("", "");
    });
    row.appendChild(button);
    historyList.appendChild(row);
  }
}

// ----- Button and keyboard events -----

inputBox.addEventListener("input", updateCount);
inputBox.addEventListener("keydown", function (event) {
  if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
    translate();
  }
});
translateButton.addEventListener("click", translate);
copyButton.addEventListener("click", copyText);
speakButton.addEventListener("click", speakText);

clearButton.addEventListener("click", function () {
  inputBox.value = "";
  updateCount();
  showOutput("");
  setStatus("", "");
  inputBox.focus();
});

swapButton.addEventListener("click", function () {
  const oldSource = sourceSelect.value;
  sourceSelect.value = targetSelect.value;
  targetSelect.value = oldSource;
  // the old translation becomes the new input text
  if (lastTranslation) {
    inputBox.value = lastTranslation;
    updateCount();
    showOutput("");
  }
  swapButton.classList.toggle("spin");
});

clearHistoryButton.addEventListener("click", function () {
  try {
    localStorage.removeItem(HISTORY_KEY);
  } catch (error) {
    // ignore
  }
  showHistory();
});

// Start
loadLanguages();
showHistory();
