"""
Document Keyword Search Tool - Streamlit Web Application

A search interface for finding keywords across PDF and DOCX documents.
"""

import os
import platform
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple, Optional

import streamlit as st

from extractor import DocumentExtractor


def native_folder_dialog(start_path: Optional[str] = None) -> Optional[str]:
    """
    Open a native folder picker dialog.

    Works on macOS (Finder), Windows (Explorer), and Linux (zenity/kdialog).

    Args:
        start_path: Initial directory to open in the dialog.

    Returns:
        Selected folder path, or None if cancelled.
    """
    system = platform.system()
    start = start_path or str(Path.home())

    try:
        if system == "Darwin":  # macOS
            script = f'''
            set defaultPath to POSIX file "{start}"
            try
                set selectedFolder to choose folder with prompt "Select Document Folder" default location defaultPath
                return POSIX path of selectedFolder
            on error
                return ""
            end try
            '''
            result = subprocess.run(
                ["osascript", "-e", script],
                capture_output=True,
                text=True
            )
            path = result.stdout.strip()
            return path if path else None

        elif system == "Windows":
            # PowerShell folder browser dialog
            script = '''
            Add-Type -AssemblyName System.Windows.Forms
            $dialog = New-Object System.Windows.Forms.FolderBrowserDialog
            $dialog.Description = "Select Document Folder"
            $dialog.ShowNewFolderButton = $false
            if ($dialog.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) {
                Write-Output $dialog.SelectedPath
            }
            '''
            result = subprocess.run(
                ["powershell", "-Command", script],
                capture_output=True,
                text=True
            )
            path = result.stdout.strip()
            return path if path else None

        else:  # Linux
            # Try zenity first (GTK), then kdialog (KDE)
            for cmd in [
                ["zenity", "--file-selection", "--directory", f"--filename={start}/"],
                ["kdialog", "--getexistingdirectory", start]
            ]:
                try:
                    result = subprocess.run(cmd, capture_output=True, text=True)
                    if result.returncode == 0:
                        path = result.stdout.strip()
                        return path if path else None
                except FileNotFoundError:
                    continue
            return None

    except Exception:
        return None


@dataclass
class SearchTerm:
    """A search term with its matching mode."""
    text: str
    exact: bool  # If True, match whole word/phrase only

    def get_pattern(self) -> re.Pattern:
        """Get compiled regex pattern for this term."""
        if self.exact:
            # Word boundary matching for exact terms
            return re.compile(r'\b' + re.escape(self.text) + r'\b', re.IGNORECASE)
        else:
            # Substring matching for regular terms
            return re.compile(re.escape(self.text), re.IGNORECASE)

    def matches(self, text: str) -> bool:
        """Check if this term matches the given text."""
        return bool(self.get_pattern().search(text))

    def count_matches(self, text: str) -> int:
        """Count occurrences of this term in text."""
        return len(self.get_pattern().findall(text))


def parse_search_query(query: str) -> List[SearchTerm]:
    """
    Parse search query to extract keywords and exact phrases.

    Quoted text (e.g., "machine learning") is treated as an exact phrase with word boundaries.
    Unquoted text is split by commas into individual keywords (substring matching).

    Args:
        query: The search query string.

    Returns:
        List of SearchTerm objects.
    """
    terms = []

    # Extract quoted phrases first (exact matching)
    quoted_pattern = r'"([^"]+)"'
    for match in re.finditer(quoted_pattern, query):
        terms.append(SearchTerm(text=match.group(1), exact=True))

    # Remove quoted phrases from query
    remaining = re.sub(quoted_pattern, "", query)

    # Split remaining by commas (substring matching)
    for part in remaining.split(","):
        part = part.strip()
        if part:
            terms.append(SearchTerm(text=part, exact=False))

    return terms


def highlight_text(text: str, terms: List[SearchTerm]) -> str:
    """
    Wrap matching terms in text with HTML mark tags for highlighting.

    Args:
        text: The text to highlight.
        terms: List of SearchTerm objects.

    Returns:
        Text with matches wrapped in <mark> tags.
    """
    for term in terms:
        pattern = term.get_pattern()
        text = pattern.sub(lambda m: f"<mark>{m.group()}</mark>", text)
    return text


def extract_snippets(text: str, terms: List[SearchTerm], context_chars: int = 100) -> List[str]:
    """
    Extract text snippets containing the search terms with surrounding context.

    Args:
        text: Full document text.
        terms: List of SearchTerm objects.
        context_chars: Number of characters to include before/after match.

    Returns:
        List of snippet strings.
    """
    snippets = []
    seen_positions = set()

    for term in terms:
        pattern = term.get_pattern()
        for match in pattern.finditer(text):
            start = max(0, match.start() - context_chars)
            end = min(len(text), match.end() + context_chars)

            position_key = (start // 50, end // 50)
            if position_key in seen_positions:
                continue
            seen_positions.add(position_key)

            snippet = text[start:end]
            if start > 0:
                snippet = "..." + snippet
            if end < len(text):
                snippet = snippet + "..."

            snippets.append(snippet)

            if len(snippets) >= 5:
                return snippets

    return snippets


def count_matches(text: str, terms: List[SearchTerm]) -> int:
    """Count total matches for all search terms in text."""
    count = 0
    for term in terms:
        count += term.count_matches(text)
    return count


def search_documents(
    documents: Dict[str, str],
    terms: List[SearchTerm],
    match_all: bool = False
) -> List[Tuple[str, int, List[str]]]:
    """
    Search documents for search terms.

    Args:
        documents: Dictionary mapping filenames to text content.
        terms: List of SearchTerm objects.
        match_all: If True, all terms must match (AND). Otherwise any term (OR).

    Returns:
        List of tuples: (filename, match_count, snippets), sorted by match count.
    """
    results = []

    for filename, text in documents.items():
        if not text or text.startswith("[Error") or text.startswith("[File"):
            continue

        if match_all:
            if not all(term.matches(text) for term in terms):
                continue
        else:
            if not any(term.matches(text) for term in terms):
                continue

        match_count = count_matches(text, terms)
        snippets = extract_snippets(text, terms)
        results.append((filename, match_count, snippets))

    results.sort(key=lambda x: x[1], reverse=True)
    return results


def main():
    st.set_page_config(
        page_title="Document Keyword Search",
        page_icon="",
        layout="wide"
    )

    st.title("Document Keyword Search")
    st.markdown("Search for keywords across PDF and DOCX documents.")

    if "extractor" not in st.session_state:
        st.session_state.extractor = DocumentExtractor()
    if "documents" not in st.session_state:
        st.session_state.documents = {}
    if "folder_path" not in st.session_state:
        st.session_state.folder_path = ""

    with st.sidebar:
        st.header("Settings")

        folder_path = st.text_input(
            "Document Folder Path",
            value=st.session_state.folder_path,
            placeholder="/path/to/documents",
            help="Enter the full path to the folder containing documents"
        )

        if st.button("Browse...", help="Open native folder picker"):
            selected = native_folder_dialog(st.session_state.folder_path or None)
            if selected:
                st.session_state.folder_path = selected.rstrip("/\\")
                st.rerun()

        col1, col2 = st.columns(2)
        with col1:
            if st.button("Load Documents", type="primary"):
                if folder_path:
                    path = Path(folder_path)
                    if path.exists() and path.is_dir():
                        with st.spinner("Extracting text from documents..."):
                            st.session_state.folder_path = folder_path
                            st.session_state.documents = st.session_state.extractor.extract_folder(path)
                        st.success(f"Loaded {len(st.session_state.documents)} documents")
                    else:
                        st.error("Invalid folder path")
                else:
                    st.error("Please enter a folder path")

        with col2:
            if st.button("Clear Cache"):
                st.session_state.extractor.clear_cache()
                st.session_state.documents = {}
                st.success("Cache cleared")

        st.divider()

        st.subheader("Filter by Type")
        show_pdf = st.checkbox("PDF files", value=True)
        show_docx = st.checkbox("DOCX files", value=True)

        st.divider()

        st.subheader("Search Options")
        match_mode = st.radio(
            "Keyword matching",
            ["Any keyword (OR)", "All keywords (AND)"],
            help="OR: Show documents containing any keyword. AND: Show only documents containing all keywords."
        )

        st.divider()

        if st.session_state.documents:
            st.info(f"{len(st.session_state.documents)} documents loaded")

    search_query = st.text_input(
        "Search Keywords",
        placeholder='e.g., python, "machine learning", data science',
        help='Enter keywords separated by commas. Use quotes for exact phrases: "project management"'
    )

    if search_query and st.session_state.documents:
        terms = parse_search_query(search_query)

        if terms:
            filtered_docs = {}
            for filename, text in st.session_state.documents.items():
                suffix = Path(filename).suffix.lower()
                if suffix == ".pdf" and show_pdf:
                    filtered_docs[filename] = text
                elif suffix in (".docx", ".doc") and show_docx:
                    filtered_docs[filename] = text

            match_all = match_mode == "All keywords (AND)"
            results = search_documents(filtered_docs, terms, match_all)

            st.markdown(f"### Found {len(results)} matching documents")

            for filename, match_count, snippets in results:
                with st.expander(f"**{filename}** ({match_count} matches)", expanded=False):
                    st.markdown("**Matching snippets:**")
                    for snippet in snippets:
                        highlighted = highlight_text(snippet, terms)
                        st.markdown(
                            f'''<div style="
                                background-color: var(--secondary-background-color);
                                color: var(--text-color);
                                padding: 10px;
                                margin: 5px 0;
                                border-radius: 5px;
                                border: 1px solid var(--secondary-background-color);
                            ">{highlighted}</div>''',
                            unsafe_allow_html=True
                        )

                    st.divider()

                    # Initialize visibility state for this file if not exists
                    visibility_key = f"show_full_{filename}"
                    if visibility_key not in st.session_state:
                        st.session_state[visibility_key] = False

                    # Toggle button with dynamic text
                    button_text = "Hide Full Text" if st.session_state[visibility_key] else "Show Full Text"
                    if st.button(button_text, key=f"btn_{filename}"):
                        st.session_state[visibility_key] = not st.session_state[visibility_key]
                        st.rerun()

                    # Show text area only when visible
                    if st.session_state[visibility_key]:
                        full_text = st.session_state.documents.get(filename, "")
                        st.text_area(
                            "Full Document Text",
                            value=full_text,
                            height=400,
                            key=f"text_{filename}"
                        )

    elif search_query and not st.session_state.documents:
        st.warning("Please load documents first using the sidebar.")

    elif not search_query and st.session_state.documents:
        st.info("Enter keywords above to search through the loaded documents.")

    else:
        st.info("Enter a folder path in the sidebar and click 'Load Documents' to get started.")


if __name__ == "__main__":
    main()
