# Pagewise

Pagewise is a local PDF workbench for extracting text from digital and scanned documents. Open a PDF in your browser, browse the extracted text by page, download a plain-text copy, or ask a question and jump to the pages that contain the matching passages.

The project builds on the PDF extraction and OCR ideas in [Gen-Ai_2Dec](https://github.com/kr-subh/Gen-Ai_2Dec). Pagewise uses Flask for the interface, PyMuPDF to read and render pages, and Tesseract for English OCR.

## Run locally

Requires Python 3.10 or later.

```bash
git clone https://github.com/devashish10079/genAI-project.git
cd genAI-project
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

On Windows PowerShell, activate the environment with `.\.venv\Scripts\Activate.ps1`. Open [localhost:8000](http://127.0.0.1:8000). Select **Try a sample** and ask **When should I water the containers?** to find the guidance on page 2.

To enable OCR, install Tesseract and its English language data, then make sure `tesseract --list-langs` includes `eng`.

- macOS — `brew install tesseract`
- Ubuntu/Debian — `sudo apt install tesseract-ocr tesseract-ocr-eng`
- Windows — follow the [Tesseract installation guide](https://tesseract-ocr.github.io/tessdoc/Installation.html) and add Tesseract to your PATH.

## How it works

1. Extract native text by page. If a page has little or no native text, render it and try OCR.
2. Split the extracted text into overlapping passages and rank them by query term overlap and rarity.
3. Show matching excerpts with page references. You can optionally generate an answer from those excerpts.

Uploads are limited to 15 MB and 40 pages. OCR works best on clear English scans. Pages with a substantial native text layer use that text, so text inside images on those pages may be omitted. The app uses browser memory for the current document and does not maintain a document database.

### Optional AI answers

Set these variables in the terminal before running `python app.py`:

```bash
export OPENAI_API_KEY="your-key"
export OPENAI_MODEL="gpt-4.1-mini"
```

The model variable is optional. When you select the AI option and ask a question, the app sends the question and up to four matching excerpts to OpenAI. Local extraction, OCR, and passage search work without an API key. If the model request fails, the app still shows the matching passages.
