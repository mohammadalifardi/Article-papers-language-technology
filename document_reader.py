
from pathlib import Path
from pypdf import PdfReader
from docx import Document

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}


class DocumentReaderError(ValueError):
    """Raised when an uploaded document cannot be safely read."""


def extract_text(file_storage, filename: str) -> str:
    """
    Extract text from an uploaded Flask file.

    Supports text-based PDF, DOCX, and UTF-8 TXT files.
    The file is processed in memory and is not saved to disk.
    """
    if not filename or not filename.strip():
        raise DocumentReaderError("No filename was provided.")

    extension = Path(filename).suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        raise DocumentReaderError(
            "Unsupported file type. Upload a PDF, DOCX, or TXT file."
        )

    if file_storage is None:
        raise DocumentReaderError("No file was provided.")

    stream = file_storage.stream

    try:
        stream.seek(0)
        content = stream.read(MAX_FILE_SIZE + 1)
        stream.seek(0)
    except (OSError, AttributeError) as exc:
        raise DocumentReaderError("The uploaded file could not be read.") from exc

    if not content:
        raise DocumentReaderError("The uploaded file is empty.")

    if len(content) > MAX_FILE_SIZE:
        raise DocumentReaderError("The maximum allowed file size is 10 MB.")

    try:
        if extension == ".txt":
            text = content.decode("utf-8-sig")

        elif extension == ".pdf":
            from io import BytesIO

            reader = PdfReader(BytesIO(content), strict=True)

            if reader.is_encrypted:
                raise DocumentReaderError(
                    "Password-protected PDF files are not supported."
                )

            if len(reader.pages) > 200:
                raise DocumentReaderError(
                    "The PDF exceeds the limit of 200 pages."
                )

            extracted_pages = []
            for page in reader.pages:
                extracted_pages.append(page.extract_text() or "")

            text = "\n\n".join(extracted_pages)

        else:  # .docx
            from io import BytesIO

            document = Document(BytesIO(content))
            paragraphs = [
                paragraph.text
                for paragraph in document.paragraphs
                if paragraph.text.strip()
            ]

            table_text = []
            for table in document.tables:
                for row in table.rows:
                    table_text.append(
                        " | ".join(cell.text.strip() for cell in row.cells)
                    )

            text = "\n".join(paragraphs + table_text)

    except DocumentReaderError:
        raise
    except UnicodeDecodeError as exc:
        raise DocumentReaderError(
            "The TXT file must use UTF-8 encoding."
        ) from exc
    except Exception as exc:
        raise DocumentReaderError(
            "The document is invalid, damaged, or could not be parsed."
        ) from exc

    text = text.strip()

    if not text:
        raise DocumentReaderError(
            "No readable text was found. Scanned PDFs may require OCR."
        )

    return text
