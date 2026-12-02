"""Text extraction, optional OCR, and page-aware retrieval."""

import math
import re
import shutil
import subprocess
import time
from collections import Counter

import pymupdf

MAX_PAGES = 40
MAX_PAGE_TEXT = 16_000
OCR_MIN_CHARACTERS = 30
OCR_BUDGET_SECONDS = 45

STOP_WORDS = frozenset(
    "a an and are as at be by can could do does for from had has have how i "
    "in is it me my of on or please should show tell that the their this to "
    "was were what when where which who why will with would you your".split()
)


def extract_pages(pdf_bytes):
    """Return page text and extraction method without changing the original PDF."""
    try:
        document = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    except (pymupdf.FileDataError, ValueError) as exc:
        raise ValueError("This file could not be opened as a PDF.") from exc

    with document:
        if document.needs_pass:
            raise ValueError("Password-protected PDFs are unsupported.")
        if not 1 <= len(document) <= MAX_PAGES:
            raise ValueError(f"Upload a PDF with 1 to {MAX_PAGES} pages.")

        tesseract = shutil.which("tesseract")
        deadline = time.monotonic() + OCR_BUDGET_SECONDS
        pages = []
        for page in document:
            native = page.get_text(sort=True).strip()
            text, method, note = native, "text" if native else "empty", None
            if sum(char.isalnum() for char in native) < OCR_MIN_CHARACTERS:
                if not tesseract:
                    note = "Install Tesseract to extract text from scanned pages."
                elif time.monotonic() >= deadline:
                    note = "The document OCR time limit was reached."
                else:
                    try:
                        # Keep unusually large pages within a predictable pixel budget.
                        scale = min(2.5, 2400 / max(page.rect.width, page.rect.height, 1))
                        pixels = page.get_pixmap(
                            matrix=pymupdf.Matrix(scale, scale),
                            colorspace=pymupdf.csGRAY,
                            alpha=False,
                        )
                        result = subprocess.run(
                            [tesseract, "stdin", "stdout", "-l", "eng"],
                            input=pixels.tobytes("png"),
                            capture_output=True,
                            check=True,
                            timeout=max(0.1, min(12, deadline - time.monotonic())),
                        )
                        scanned = result.stdout.decode("utf-8", errors="replace").strip()
                        if len(scanned) > len(native):
                            text, method = scanned, "ocr"
                    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError):
                        note = "OCR could not finish for this page."
            if len(text) > MAX_PAGE_TEXT:
                note = f"Text was limited to {MAX_PAGE_TEXT:,} characters on this page."
            pages.append({"number": page.number + 1, "text": text[:MAX_PAGE_TEXT],
                          "method": method, "note": note})
    return pages


def terms(text):
    return [word for word in re.findall(r"[^\W_]+", text.casefold())
            if word not in STOP_WORDS]


def retrieve(question, pages, limit=4):
    query = set(terms(question))
    if not query:
        return []

    passages = []
    for number, page in enumerate(pages, 1):
        words = page.split()
        for start in range(0, len(words), 100):
            excerpt = " ".join(words[start:start + 130])
            counts = Counter(terms(excerpt))
            passages.append((number, excerpt, counts))

    if not passages:
        return []

    frequency = Counter(word for _, _, counts in passages for word in query & counts.keys())
    weights = {word: math.log1p(len(passages) / (1 + count))
               for word, count in frequency.items()}
    ranking = []
    for number, excerpt, counts in passages:
        matches = query & counts.keys()
        if matches:
            score = sum(weights[word] * (1 + math.log(counts[word])) for word in matches)
            ranking.append((score, number, excerpt))

    sources = []
    for _, number, excerpt in sorted(ranking, key=lambda item: -item[0]):
        if any(source["page"] == number for source in sources):
            continue
        sources.append({"page": number, "excerpt": excerpt})
        if len(sources) == limit:
            break
    return sources
