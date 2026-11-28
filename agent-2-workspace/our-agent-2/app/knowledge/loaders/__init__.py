from .base import DocumentLoader
from .text_loader import TextDocumentLoader

# Keep text ingestion usable when optional binary/document dependencies are
# absent. Import only the loader whose file type the configured corpus uses.
try:
    from .docx_loader import DOCXDocumentLoader
except ModuleNotFoundError as error:
    if error.name != "docx":
        raise
    DOCXDocumentLoader = None

try:
    from .html_loader import HTMLDocumentLoader
except ModuleNotFoundError as error:
    if error.name != "bs4":
        raise
    HTMLDocumentLoader = None

try:
    from .pdf_loader import PDFDocumentLoader
except ModuleNotFoundError as error:
    if error.name != "pypdf":
        raise
    PDFDocumentLoader = None

__all__ = [
    "DocumentLoader",
    "DOCXDocumentLoader",
    "HTMLDocumentLoader",
    "PDFDocumentLoader",
    "TextDocumentLoader",
]
