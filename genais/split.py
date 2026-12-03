from pathlib import Path
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from rag_app import load_pdfs


def split_documents(
    docs: list[Document],
    chunk_size: int = 2000,
    chunk_overlap: int = 200,
) -> list[Document]:
    """Split documents into overlapping text chunks."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    return splitter.split_documents(docs)


if __name__ == "__main__":
    docs = load_pdfs(Path("sample.pdf"))
    chunks = split_documents(docs)

    print(f"Loaded {len(docs)} pages -> Split into {len(chunks)} chunks")
    print("\n--- First Chunk Preview ---")
    print(chunks[0].metadata)
    print(chunks[0].page_content[:300])
