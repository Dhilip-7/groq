"""
rag_pipeline.py — Shared across all 4 LegalMitra variants
══════════════════════════════════════════════════════════
Loads Indian law PDFs → chunks text → creates embeddings → stores in ChromaDB.
Uses FREE local HuggingFace model. Works offline. No API key needed.

CLI:
  python rag_pipeline.py --build            # index your law PDFs
  python rag_pipeline.py --status           # check if KB is ready
  python rag_pipeline.py --query "text"     # test a search query
  python rag_pipeline.py --build --folder /custom/path
"""

import os, sys, glob, argparse, logging
from pathlib import Path
from typing import Optional

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)s  %(message)s")
log = logging.getLogger("rag")
logging.getLogger("chromadb").setLevel(logging.WARNING)
logging.getLogger("chromadb.telemetry").setLevel(logging.CRITICAL)

from langchain_community.document_loaders import PyMuPDFLoader, TextLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_chroma import Chroma

# FREE multilingual model — supports Hindi + English natively
# Downloads ~90 MB on first run, cached forever after that
EMBED_MODEL   = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

# Resolve paths relative to project root (not backend/ subfolder)
_BACKEND_DIR  = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(_BACKEND_DIR)
CHROMA_PATH   = os.getenv("CHROMA_DB_PATH", os.path.join(_PROJECT_ROOT, "data", "chroma_db"))
LAW_FOLDER    = os.getenv("LAW_PDF_FOLDER", os.path.join(_PROJECT_ROOT, "data", "laws"))
CHUNK_SIZE    = 600
CHUNK_OVERLAP = 80


class RAGPipeline:
    def __init__(self):
        self._embeddings = None
        self._db: Optional[Chroma] = None

    def _get_embeddings(self):
        if self._embeddings is None:
            log.info("Loading embedding model (first run ~90 MB download)...")
            self._embeddings = HuggingFaceEmbeddings(
                model_name=EMBED_MODEL,
                model_kwargs={"device": "cpu"},
                encode_kwargs={"normalize_embeddings": True}
            )
            log.info("Embedding model ready.")
        return self._embeddings

    def _db_exists(self):
        return os.path.isdir(CHROMA_PATH) and bool(os.listdir(CHROMA_PATH))

    def is_ready(self):
        return self._db_exists()

    def _get_db(self):
        if self._db is None and self._db_exists():
            self._db = Chroma(
                persist_directory=CHROMA_PATH,
                embedding_function=self._get_embeddings()
            )
        return self._db

    def status(self):
        if not self._db_exists():
            return {"ready": False, "message": "Not built. Run: python rag_pipeline.py --build"}
        db = self._get_db()
        return {"ready": True, "chunks": db._collection.count(),
                "path": CHROMA_PATH, "model": EMBED_MODEL}

    def build(self, folder=LAW_FOLDER):
        folder = os.path.abspath(folder)
        log.info("=" * 60)
        log.info("Building knowledge base from: %s", folder)
        log.info("=" * 60)

        if not os.path.isdir(folder):
            raise FileNotFoundError(
                f"Folder not found: {folder}\n"
                "Create data/laws/ and add Indian law PDFs.\n"
                "See SETUP.md → Step 3 for PDF download links."
            )

        all_docs = []
        files = sorted(
            glob.glob(f"{folder}/**/*.pdf", recursive=True) +
            glob.glob(f"{folder}/**/*.txt", recursive=True)
        )
        if not files:
            raise ValueError(f"No PDF/TXT files found in {folder}\nAdd law PDFs to data/laws/")

        for fp in files:
            name = os.path.basename(fp)
            try:
                loader = PyMuPDFLoader(fp) if fp.endswith(".pdf") else TextLoader(fp, encoding="utf-8")
                docs = loader.load()
                for d in docs:
                    d.metadata["source_file"] = name
                    d.metadata["law_name"] = Path(fp).stem.replace("_", " ").replace("-", " ").title()
                all_docs.extend(docs)
                log.info("  OK   %-45s  %d pages", name, len(docs))
            except Exception as e:
                log.warning("  FAIL %-44s  %s", name, e)

        if not all_docs:
            raise RuntimeError("All files failed to load. Check PDFs are valid.")

        log.info("Total pages loaded: %d", len(all_docs))

        chunks = RecursiveCharacterTextSplitter(
            chunk_size=CHUNK_SIZE,
            chunk_overlap=CHUNK_OVERLAP,
            separators=["\n\n", "\n", "। ", ". ", " ", ""]
        ).split_documents(all_docs)
        log.info("Chunks created: %d", len(chunks))

        if self._db_exists():
            import shutil; shutil.rmtree(CHROMA_PATH)

        os.makedirs(CHROMA_PATH, exist_ok=True)
        log.info("Creating embeddings (may take a few minutes)...")
        self._db = Chroma.from_documents(chunks, self._get_embeddings(), persist_directory=CHROMA_PATH)
        n = self._db._collection.count()
        log.info("=" * 60)
        log.info("Knowledge base ready!  %d chunks indexed", n)
        log.info("=" * 60)
        return n

    def query(self, question: str, k: int = 5) -> str:
        """Returns formatted string of top-k matching law sections."""
        db = self._get_db()
        if db is None:
            raise RuntimeError("Knowledge base not built.\nRun: python rag_pipeline.py --build")
        results = db.similarity_search_with_relevance_scores(question, k=k)
        if not results:
            return "No relevant sections found."
        parts = []
        for doc, score in results:
            law  = doc.metadata.get("law_name", "Indian Law")
            src  = doc.metadata.get("source_file", "")
            page = doc.metadata.get("page", "")
            parts.append(f"[{law} | {src} | Page {page} | Score {score:.2f}]\n{doc.page_content.strip()}")
        return "\n\n---\n\n".join(parts)

    def query_raw(self, question: str, k: int = 5) -> list:
        """Returns list of dicts with chunks + metadata (used by Pure RAG variant)."""
        db = self._get_db()
        if db is None:
            raise RuntimeError("Knowledge base not built.\nRun: python rag_pipeline.py --build")
        results = db.similarity_search_with_relevance_scores(question, k=k)
        return [{
            "law_name": doc.metadata.get("law_name", "Indian Law"),
            "source":   doc.metadata.get("source_file", ""),
            "page":     str(doc.metadata.get("page", "")),
            "score":    round(score, 3),
            "text":     doc.page_content.strip()
        } for doc, score in results]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="LegalMitra RAG Pipeline")
    p.add_argument("--build",  action="store_true", help="Build knowledge base from PDFs")
    p.add_argument("--folder", default=LAW_FOLDER,  help="Folder containing law PDFs")
    p.add_argument("--query",  type=str,             help="Test semantic search query")
    p.add_argument("--status", action="store_true",  help="Show KB status")
    args = p.parse_args()

    rag = RAGPipeline()

    if args.status:
        s = rag.status()
        print(f"READY: {s['chunks']} chunks at {s['path']}" if s["ready"] else s["message"])

    if args.build:
        try:
            n = rag.build(args.folder)
            print(f"\nSuccess! {n} chunks indexed.")
        except Exception as e:
            print(f"\nFAILED: {e}"); sys.exit(1)

    if args.query:
        try:
            print(f"\nQuery: {args.query}\n" + "-" * 60)
            print(rag.query(args.query))
        except RuntimeError as e:
            print(f"Error: {e}")
