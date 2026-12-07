import re
from pathlib import Path
from pypdf import PdfReader
from langchain_text_splitters import RecursiveCharacterTextSplitter


def sanitize_filename(filename: str) -> str:
    """Sanitize uploaded filename to prevent path traversal or invalid characters."""
    name = Path(filename).name
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", name)
    return name or "brochure.pdf"


def validate_pdf_bytes(file_bytes: bytes, filename: str, max_bytes: int) -> None:
    """Validate extension, file size, and PDF magic header."""
    if not filename.lower().endswith(".pdf"):
        raise ValueError("Only PDF (.pdf) files are allowed.")
    if len(file_bytes) == 0:
        raise ValueError("Uploaded PDF file is empty.")
    if len(file_bytes) > max_bytes:
        max_mb = max_bytes // (1024 * 1024)
        raise ValueError(f"PDF exceeds maximum allowed size of {max_mb} MB.")
    if not file_bytes[:5].startswith(b"%PDF-"):
        raise ValueError("Invalid file content. The uploaded file is not a valid PDF.")


def extract_and_chunk_pdf(
    pdf_path: Path,
    document_id: str,
    document_name: str,
    vehicle_model: str,
    user_id: str,
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
) -> tuple[int, list[dict]]:
    """
    Extract text page-by-page using PyPDF and split into chunks with LangChain.

    Returns (page_count, list_of_chunk_dicts).
    """
    reader = PdfReader(str(pdf_path))
    page_count = len(reader.pages)
    if page_count == 0:
        raise ValueError("PDF contains zero pages.")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    chunks: list[dict] = []
    for page_idx, page in enumerate(reader.pages, start=1):
        raw_text = page.extract_text() or ""
        cleaned_text = re.sub(r"[ \t]+", " ", raw_text).strip()
        if not cleaned_text:
            continue

        split_texts = splitter.split_text(cleaned_text)
        for chunk_idx, chunk_text in enumerate(split_texts):
            # Prefix with vehicle model context so embeddings capture model identity clearly
            enriched_text = f"[Hyundai {vehicle_model} | {document_name} | Page {page_idx}]\n{chunk_text}"
            chunks.append(
                {
                    "chunk_id": f"{document_id}_p{page_idx}_c{chunk_idx}",
                    "document_id": document_id,
                    "document_name": document_name,
                    "vehicle_model": vehicle_model,
                    "user_id": user_id,
                    "page_number": page_idx,
                    "text": enriched_text,
                    "raw_excerpt": chunk_text[:320],
                }
            )

    if not chunks:
        raise ValueError(
            "No selectable text could be extracted from this PDF. "
            "Scanned image-only PDFs require OCR before indexing."
        )

    return page_count, chunks
