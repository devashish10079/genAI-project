"use strict";

const get = (id) => document.getElementById(id);
const file = get("pdf");
const dropzone = get("dropzone");
const documentPanel = get("document-heading").closest("section");
const sample = get("sample");
const uploadStatus = get("upload-status");
const reader = get("reader");
const pageSelect = get("page-select");
const question = get("question");
const ask = get("ask");
const generate = get("generate");
const answerText = get("answer-text");
const answerWarning = get("answer-warning");
const sources = get("sources");

let currentDocument;
let loading = false;
let asking = false;

async function fetchJSON(url, options) {
  const response = await fetch(url, options);
  const data = await response.json().catch(() => null);
  if (!response.ok || !data) {
    throw new Error(data?.error ?? "The request could not be completed. Try again.");
  }
  return data;
}

function toggleControls() {
  const unavailable = loading || asking || !currentDocument?.pages.some((page) => page.text);
  question.disabled = ask.disabled = unavailable;
  if (generate) generate.disabled = unavailable;
  file.disabled = sample.disabled = loading || asking;
}

function showPage() {
  const page = currentDocument.pages[Number(pageSelect.value) - 1];
  get("page-text").textContent = page.text || "No readable text on this page.";
  get("method").textContent = { text: "Digital text", ocr: "OCR", empty: "No text" }[page.method];
  get("note").textContent = page.note ?? "";
}

async function openDocument(url, options) {
  if (loading || asking) return;
  loading = true;
  toggleControls();
  documentPanel.setAttribute("aria-busy", "true");
  uploadStatus.classList.remove("error");
  uploadStatus.textContent = "Reading pages. Scanned pages can take a little longer.";
  try {
    currentDocument = await fetchJSON(url, options);
    get("filename").textContent = currentDocument.name;
    pageSelect.replaceChildren(...currentDocument.pages.map((page) => new Option(page.number, page.number)));
    showPage();
    reader.hidden = false;
    question.value = "";
    answerText.textContent = currentDocument.pages.some((page) => page.text)
      ? "Ask a question about this document."
      : "No readable text was found. Try another PDF.";
    answerWarning.hidden = true;
    sources.replaceChildren();
    uploadStatus.textContent = "";
  } catch (error) {
    uploadStatus.classList.add("error");
    uploadStatus.textContent = error.message;
  } finally {
    loading = false;
    file.value = "";
    documentPanel.setAttribute("aria-busy", "false");
    toggleControls();
  }
}

function openFile(pdf) {
  if (!pdf || loading || asking) return;
  const form = new FormData();
  form.append("pdf", pdf);
  void openDocument("/api/extract", { method: "POST", body: form });
}

file.addEventListener("change", () => openFile(file.files[0]));
sample.addEventListener("click", () => openDocument("/api/sample"));
pageSelect.addEventListener("change", showPage);
for (const event of ["dragover", "drop"]) {
  window.addEventListener(event, (e) => {
    if (e.dataTransfer.types.includes("Files")) e.preventDefault();
  });
}
dropzone.addEventListener("dragover", (e) => {
  if (e.dataTransfer.types.includes("Files") && !loading && !asking) dropzone.classList.add("dragging");
});
dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragging"));
dropzone.addEventListener("drop", (e) => {
  e.preventDefault();
  dropzone.classList.remove("dragging");
  openFile(e.dataTransfer.files[0]);
});

get("download").addEventListener("click", () => {
  const content = currentDocument.pages.map((page) => `Page ${page.number}\n${page.text}`).join("\n\n");
  const url = URL.createObjectURL(new Blob([content], { type: "text/plain;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = currentDocument.name.replace(/\.pdf$/i, "") + ".txt";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});

get("question-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const query = question.value.trim();
  if (!query || ask.disabled) return;
  asking = true;
  toggleControls();
  answerText.textContent = "Looking for relevant passages…";
  answerWarning.hidden = true;
  sources.replaceChildren();
  try {
    const result = await fetchJSON("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question: query,
        pages: currentDocument.pages.map((page) => page.text),
        generate: Boolean(generate?.checked),
      }),
    });
    answerText.textContent = result.answer;
    if (result.warning) {
      answerWarning.textContent = result.warning;
      answerWarning.hidden = false;
    }
    for (const source of result.sources) {
      const item = document.createElement("li");
      const link = document.createElement("button");
      const excerpt = document.createElement("p");
      link.type = "button";
      link.className = "source-link";
      link.textContent = `Page ${source.page} ↗`;
      link.addEventListener("click", () => {
        pageSelect.value = source.page;
        showPage();
        get("page-text").focus();
      });
      excerpt.textContent = source.excerpt;
      item.append(link, excerpt);
      sources.append(item);
    }
  } catch (error) {
    answerText.textContent = error.message;
  } finally {
    asking = false;
    toggleControls();
  }
});
