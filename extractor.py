"""
Text extraction module for PDF and DOCX documents.
Provides caching to avoid re-processing files on each search.
"""

import json
import os
import hashlib
from pathlib import Path
from typing import Dict, Optional

import pdfplumber
from docx import Document


class DocumentExtractor:
    """Extracts and caches text from PDF and DOCX files."""

    def __init__(self, cache_dir: Optional[str] = None):
        """
        Initialize the extractor.

        Args:
            cache_dir: Directory to store cache files. Defaults to .cache in current dir.
        """
        self.cache_dir = Path(cache_dir) if cache_dir else Path(".cache")
        self.cache_dir.mkdir(exist_ok=True)
        self._cache: Dict[str, str] = {}
        self._cache_file = self.cache_dir / "document_cache.json"
        self._load_cache()

    def _load_cache(self) -> None:
        """Load existing cache from disk."""
        if self._cache_file.exists():
            try:
                with open(self._cache_file, "r", encoding="utf-8") as f:
                    self._cache = json.load(f)
            except (json.JSONDecodeError, IOError):
                self._cache = {}

    def _save_cache(self) -> None:
        """Save cache to disk."""
        try:
            with open(self._cache_file, "w", encoding="utf-8") as f:
                json.dump(self._cache, f, ensure_ascii=False, indent=2)
        except IOError:
            pass

    def _get_file_hash(self, filepath: Path) -> str:
        """Generate a hash key based on filepath and modification time."""
        stat = filepath.stat()
        key = f"{filepath.absolute()}:{stat.st_mtime}:{stat.st_size}"
        return hashlib.md5(key.encode()).hexdigest()

    def extract_pdf(self, filepath: Path) -> str:
        """
        Extract text from a PDF file.

        Args:
            filepath: Path to the PDF file.

        Returns:
            Extracted text content.
        """
        text_parts = []
        try:
            with pdfplumber.open(filepath) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text_parts.append(page_text)
        except Exception as e:
            return f"[Error extracting PDF: {e}]"

        return "\n\n".join(text_parts)

    def extract_docx(self, filepath: Path) -> str:
        """
        Extract text from a DOCX file.

        Args:
            filepath: Path to the DOCX file.

        Returns:
            Extracted text content.
        """
        try:
            doc = Document(filepath)
            paragraphs = [para.text for para in doc.paragraphs if para.text.strip()]
            return "\n\n".join(paragraphs)
        except Exception as e:
            return f"[Error extracting DOCX: {e}]"

    def extract(self, filepath: str | Path) -> str:
        """
        Extract text from a document (PDF or DOCX).
        Uses caching to avoid re-processing.

        Args:
            filepath: Path to the document.

        Returns:
            Extracted text content.
        """
        filepath = Path(filepath)

        if not filepath.exists():
            return "[File not found]"

        file_hash = self._get_file_hash(filepath)

        if file_hash in self._cache:
            return self._cache[file_hash]

        suffix = filepath.suffix.lower()

        if suffix == ".pdf":
            text = self.extract_pdf(filepath)
        elif suffix in (".docx", ".doc"):
            text = self.extract_docx(filepath)
        else:
            return f"[Unsupported file type: {suffix}]"

        self._cache[file_hash] = text
        self._save_cache()

        return text

    def extract_folder(self, folder_path: str | Path) -> Dict[str, str]:
        """
        Extract text from all supported documents in a folder.

        Args:
            folder_path: Path to the folder containing documents.

        Returns:
            Dictionary mapping filenames to extracted text.
        """
        folder = Path(folder_path)
        results = {}

        if not folder.exists() or not folder.is_dir():
            return results

        for filepath in folder.iterdir():
            if filepath.suffix.lower() in (".pdf", ".docx", ".doc"):
                results[filepath.name] = self.extract(filepath)

        return results

    def clear_cache(self) -> None:
        """Clear the document cache."""
        self._cache = {}
        if self._cache_file.exists():
            self._cache_file.unlink()
