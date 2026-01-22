# Document Keyword Search Tool

A Streamlit web application for searching keywords across PDF and DOCX documents (resumes, cover letters, etc.).

## Features

- **PDF and DOCX support**: Extract text from both PDF and DOCX files
- **Keyword search**: Search for single or multiple keywords
- **AND/OR matching**: Find documents containing all keywords or any keyword
- **Highlighted snippets**: View matching text with keywords highlighted
- **Document caching**: Extracted text is cached to speed up subsequent searches
- **File type filtering**: Filter results by PDF or DOCX

## Installation

```bash
# Clone the repository
git clone https://github.com/YOUR_USERNAME/document-keyword-search.git
cd document-keyword-search

# Install dependencies
pip install -r requirements.txt
```

## Usage

1. Start the application:
   
   ```bash
   streamlit run app.py
   ```

2. Open your browser to `http://localhost:8501`

3. In the sidebar:
   
   - Enter the path to your documents folder
   - Click "Load Documents" to extract text from all PDF/DOCX files

4. Enter search keywords in the main search box (comma-separated for multiple keywords)

5. View results:
   
   - Documents are ranked by number of matches
   - Click on a result to see highlighted snippets
   - Click "Show full text" to view the complete document content

## Search Options

- **Any keyword (OR)**: Returns documents containing at least one of the keywords
- **All keywords (AND)**: Returns only documents containing all specified keywords
- **Exact phrase matching**: Use quotes for exact phrases, e.g., `"project management"` matches only that exact phrase, not partial matches
- **File type filters**: Show/hide PDF or DOCX results

## Project Structure

```
document-keyword-search/
├── app.py              # Main Streamlit application
├── extractor.py        # Text extraction from PDF/DOCX
├── requirements.txt    # Python dependencies
└── README.md           # This file
```

## Dependencies

- `streamlit>=1.30.0` - Web interface
- `pdfplumber>=0.10.0` - PDF text extraction
- `python-docx>=1.0.0` - DOCX text extraction

## Caching

Extracted document text is cached in a `.cache` directory to avoid re-processing files. The cache automatically detects when files have been modified. Use the "Clear Cache" button in the sidebar to force re-extraction.
