"""Load Agent 2's existing knowledge implementation and configured corpus."""

from __future__ import annotations

import os
import importlib
from pathlib import Path


def create_knowledge_agent(corpus_dir: str | Path | None = None, *, source_files=None):
    """Create Agent 2's KnowledgeAgent and ingest configured source documents.

    Agent 2 lives in a nested workspace but publishes its Python package as
    ``app.knowledge``. Extend the existing app namespace lazily so the
    implementation and its public imports remain unchanged.
    """
    import app

    agent2_app = Path(__file__).resolve().parents[2] / "agent-2-workspace" / "our-agent-2" / "app"
    if not agent2_app.is_dir():
        raise RuntimeError(f"Agent 2 source package not found: {agent2_app}")
    if str(agent2_app) not in app.__path__:
        app.__path__.append(str(agent2_app))

    from app.knowledge.agent.knowledge_agent import KnowledgeAgent
    from app.knowledge.chunking.chunker import DocumentChunker
    from app.knowledge.parsers.section_parser import MarkdownSectionParser
    from app.knowledge.retrieval.embeddings import HashEmbeddingProvider

    agent = KnowledgeAgent(HashEmbeddingProvider())
    configured_dir = corpus_dir or os.environ.get("KNOWLEDGE_CORPUS_DIR")
    if not configured_dir:
        return agent

    root = Path(configured_dir).expanduser().resolve()
    if not root.is_dir():
        raise RuntimeError(f"KNOWLEDGE_CORPUS_DIR is not a directory: {root}")
    loaders = {
        ".md": ("text_loader", "TextDocumentLoader"),
        ".markdown": ("text_loader", "TextDocumentLoader"),
        ".txt": ("text_loader", "TextDocumentLoader"),
        ".rst": ("text_loader", "TextDocumentLoader"),
        ".pdf": ("pdf_loader", "PDFDocumentLoader"),
        ".docx": ("docx_loader", "DOCXDocumentLoader"),
        ".html": ("html_loader", "HTMLDocumentLoader"),
        ".htm": ("html_loader", "HTMLDocumentLoader"),
    }
    parser = MarkdownSectionParser()
    chunker = DocumentChunker()
    chunks = []
    if source_files is None:
        paths = sorted(root.rglob("*"))
    else:
        from app.agents.workspace import safe_file

        paths = [safe_file(root, name) for name in source_files]
    for path in paths:
        if not path.is_file() or path.suffix.lower() not in loaders:
            continue
        module_name, class_name = loaders[path.suffix.lower()]
        module = importlib.import_module(f"app.knowledge.loaders.{module_name}")
        document = getattr(module, class_name)().load(path)
        sections = parser.parse(document.content)
        chunks.extend(chunker.chunk(document, sections))
    if not chunks:
        raise RuntimeError(f"No supported documents found in KNOWLEDGE_CORPUS_DIR: {root}")
    agent.add_document_chunks(chunks)
    return agent
