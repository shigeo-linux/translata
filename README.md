# Translata

An AI-powered German-to-English PDF translator for Linux. Open any German PDF, click Translate to English, and get a complete translation — powered by your choice of AI model via OpenRouter.

---

## Features

- **Full translation** — every word translated, not summarised
- **OCR support** — automatically detects scanned PDFs and offers to run OCR using the German Tesseract language pack
- **Large PDF support** — splits documents into chunks at paragraph boundaries and translates each in sequence
- **Save as PDF** — exports a clean A4 document with the translated text
- **Save as TXT** — plain text export
- **Copy to clipboard** — paste the translation anywhere instantly
- **Model choice** — use Claude, GPT-4, Gemini, or any model available on OpenRouter

---

## Requirements

- Ubuntu 24.04 / Linux Mint 22.x (or any GTK3-capable Linux)
- Python 3.10+
- An OpenRouter API key (free tier available at [openrouter.ai/keys](https://openrouter.ai/keys))

---

## Installation

### Option 1 — Installer script (recommended)

```bash
cd translata/
chmod +x install.sh
./install.sh
```

Then launch with:
```bash
translata
```

Or search for **Translata** in your application menu.

### Option 2 — Run directly without installing

Install dependencies:

```bash
sudo apt install \
  python3-gi python3-gi-cairo gir1.2-gtk-3.0 \
  python3-requests \
  gir1.2-poppler-0.18 \
  tesseract-ocr tesseract-ocr-deu python3-pil

pip3 install --user pypdf pytesseract reportlab
```

Then run:

```bash
cd translata/
python3 translata.py
```

---

## First-time setup

1. Launch Translata
2. Click **⚙ Settings** (top-right)
3. Enter your **OpenRouter API key**
4. Choose a model — Claude 3.5 Sonnet is recommended
5. Click **Save**

---

## Usage

1. Click **Open PDF** and select a German PDF file
2. If the PDF is a scanned image, a warning bar appears — click **Run OCR** to extract the text
3. Click **Translate to English**
4. For large PDFs, Translata splits the document and shows progress (e.g. "Translating part 2 of 5…")
5. Once complete, use **Copy**, **Save as TXT**, or **Save as PDF**

---

## OCR (scanned PDFs)

Translata automatically detects PDFs with little or no selectable text and offers to run OCR. It uses the German Tesseract language pack (`tesseract-ocr-deu`) for better accuracy on German text.

OCR requires:
```bash
sudo apt install tesseract-ocr tesseract-ocr-deu python3-pil
pip3 install --user pytesseract
```

---

## Recommended models (via OpenRouter)

| Model | Notes |
|---|---|
| `anthropic/claude-3.5-sonnet` | Best overall translation quality (default) |
| `openai/gpt-4o` | Strong alternative |
| `openai/gpt-4o-mini` | Faster, lower cost |
| `google/gemini-pro-1.5` | Long context window |

---

## Data storage

| Data | Location |
|---|---|
| Settings & API key | `~/.config/translata/config.json` |

---

## Troubleshooting

**"No API key configured"**
Open Settings (⚙) and enter your OpenRouter API key from [openrouter.ai/keys](https://openrouter.ai/keys).

**PDF shows no text / OCR button not appearing**
```bash
sudo apt install tesseract-ocr tesseract-ocr-deu python3-pil
pip3 install --user pytesseract
```

**App won't start**
```bash
python3 /opt/translata/translata.py
```
Run from terminal to see error messages.

---

## Uninstall

```bash
sudo rm -rf /opt/translata
sudo rm -f /usr/local/bin/translata
sudo rm -f /usr/share/applications/translata.desktop
sudo rm -f /usr/share/icons/hicolor/scalable/apps/translata.svg
rm -rf ~/.config/translata
```
