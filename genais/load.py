from pathlib import Path
import sys
from pypdf import PdfReader


source = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("sample.pdf")
pdf_files = [source] if source.is_file() else sorted(source.glob("*.pdf"))

for pdf_path in pdf_files:
    reader = PdfReader(str(pdf_path))

    print(f"\n=== {pdf_path.name} ({len(reader.pages)} pages) ===")

    first_page = (reader.pages[0].extract_text() or "").strip() if reader.pages else ""
    
    print(first_page[:300])
