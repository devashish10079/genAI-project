"""Live PDF RAG CLI using Google Gemini API, Chroma, and pypdf."""

import os
from pathlib import Path
import shutil
import sys
import time

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader


DEFAULT_PDF_SOURCE = Path("sample.pdf")
CHROMA_DIR = Path("chroma_db")

PROMPT = ChatPromptTemplate.from_template(
    "You are a helpful assistant. Answer the question using only the context below.\n"
    "If the answer is not in the context, say you do not know based on the provided PDFs.\n\n"
    "Context:\n{context}\n\n"
    "Question: {question}"
)


def get_api_key() -> str:
    """Return the Gemini API key from environment variables or exit with instructions."""
    load_dotenv()
    api_key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
    if not api_key or api_key == "your_gemini_api_key_here":
        raise SystemExit(
            "Missing API key. Add GOOGLE_API_KEY=your_key to a .env file "
            "or run: export GOOGLE_API_KEY='your_key'"
        )
    return api_key


def load_pdfs(source_path: Path) -> list[Document]:
    """Read text page-by-page from a PDF file or a directory containing PDFs."""
    if not source_path.exists():
        raise FileNotFoundError(f"PDF path not found: {source_path}")

    pdf_files = [source_path] if source_path.is_file() else sorted(source_path.glob("*.pdf"))
    if not pdf_files:
        raise FileNotFoundError(f"No .pdf files found in: {source_path}")

    documents: list[Document] = []
    for pdf_path in pdf_files:
        reader = PdfReader(str(pdf_path))
        for page_num, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if text:
                documents.append(
                    Document(
                        page_content=text,
                        metadata={"source": pdf_path.name, "page": page_num},
                    )
                )
    return documents


def build_vectorstore(
    source_path: Path,
    embeddings: GoogleGenerativeAIEmbeddings,
    rebuild: bool = False,
) -> Chroma:
    """Load an existing Chroma index or build one from the PDF files."""
    if rebuild and CHROMA_DIR.exists():
        shutil.rmtree(CHROMA_DIR)

    if CHROMA_DIR.exists() and not rebuild:
        vectorstore = Chroma(
            persist_directory=str(CHROMA_DIR),
            embedding_function=embeddings,
        )
        if vectorstore._collection.count() > 0:
            print(f"Loaded existing vector index ({vectorstore._collection.count()} chunks).")
            return vectorstore

    docs = load_pdfs(source_path)
    splitter = RecursiveCharacterTextSplitter(chunk_size=2000, chunk_overlap=200)
    chunks = splitter.split_documents(docs)
    print(f"Indexing {len(chunks)} chunks from {source_path}...")

    vectorstore = Chroma(
        embedding_function=embeddings,
        persist_directory=str(CHROMA_DIR),
    )

    # Batch additions and wait on 429 so Gemini free-tier limits succeed cleanly.
    batch_size = 20
    max_retries = 5
    for start in range(0, len(chunks), batch_size):
        batch = chunks[start : start + batch_size]
        for attempt in range(1, max_retries + 1):
            try:
                vectorstore.add_documents(batch)
                done = min(start + batch_size, len(chunks))
                print(f"Indexed {done}/{len(chunks)} chunks.")
                break
            except Exception as exc:
                if ("429" not in str(exc) and "RESOURCE_EXHAUSTED" not in str(exc)) or attempt == max_retries:
                    raise
                print(f"Gemini embedding rate limit reached (attempt {attempt}/{max_retries}); waiting 62s...")
                time.sleep(62)

    return vectorstore


def format_docs(docs: list[Document]) -> str:
    """Join retrieved document chunks into a single prompt context string."""
    return "\n\n---\n\n".join(
        f"[{doc.metadata.get('source', 'unknown')} p.{doc.metadata.get('page', '?')}]\n{doc.page_content}"
        for doc in docs
    )


def ask_question(chain, retriever, question: str) -> None:
    """Retrieve matching chunks, query Gemini, and print the answer with sources."""
    docs = retriever.invoke(question)
    if not docs:
        print("No relevant passages found in the indexed PDFs.")
        return

    answer = chain.invoke({"context": format_docs(docs), "question": question})
    print(f"\nAnswer:\n{answer}")

    sources = sorted(
        {(doc.metadata.get("source", "unknown"), doc.metadata.get("page", "?")) for doc in docs}
    )
    citations = ", ".join(f"{src} (p.{page})" for src, page in sources)
    print(f"\nSources: {citations}")


def main() -> None:
    """Initialize Gemini RAG pipeline and run an interactive Q&A loop."""
    args = [arg for arg in sys.argv[1:] if arg != "--rebuild"]
    rebuild = "--rebuild" in sys.argv[1:]
    source_path = Path(args[0]) if args else DEFAULT_PDF_SOURCE

    api_key = get_api_key()
    chat_model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    embed_model = os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")

    embeddings = GoogleGenerativeAIEmbeddings(model=embed_model, api_key=api_key)
    llm = ChatGoogleGenerativeAI(model=chat_model, api_key=api_key)
    chain = PROMPT | llm | StrOutputParser()

    vectorstore = build_vectorstore(source_path, embeddings, rebuild=rebuild)
    retriever = vectorstore.as_retriever(search_kwargs={"k": 4})

    print("\nLive PDF RAG ready. Type your question, 'reload' to re-index PDFs, or 'exit' to quit.")
    while True:
        try:
            question = input("\nAsk> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not question:
            continue
        if question.lower() in {"exit", "quit", "q"}:
            break
        if question.lower() == "reload":
            vectorstore = build_vectorstore(source_path, embeddings, rebuild=True)
            retriever = vectorstore.as_retriever(search_kwargs={"k": 4})
            continue
        ask_question(chain, retriever, question)


if __name__ == "__main__":
    main()
