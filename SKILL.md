---
name: docconv
description: >
  Document format conversion toolkit. Extracts text and raw XML from DOCX, PPTX, ODT,
  PDF, DOC, RTF, HTML, XML, and images. Powered by Sajari docconv (Go) with pure
  Python fallbacks. Use when user needs to read/parse/convert document files,
  especially DOCX or PPTX files. Provides XML extraction mode - since DOCX/PPTX are
  ZIP archives of XML files, extracting raw XML makes content much easier for AI to
  parse than binary formats.
---

# docconv Skill

> Document-to-text extraction and DOCX-to-XML export toolkit. Based on the [Sajari docconv](https://github.com/sajari/docconv) Go library with pure Python fallbacks.

## Core Principle

AI/LLMs read **XML** much more easily than binary formats like DOCX. Since DOCX files are actually ZIP archives containing WordprocessingML XML, this skill provides:
1. **Raw XML extraction** from DOCX (AI's preferred format)
2. **Plain text extraction** from DOCX and other formats (human-readable output)

**Preferred workflow for AI reading documents**: DOCX → extract raw XML → AI reads structured XML.

---

## Scripts Overview

| Script | Purpose |
|--------|---------|
| `${SKILL_DIR}/scripts/docx_to_xml.py` | Extract raw XML from DOCX (body, headers, footers, metadata, styles) |
| `${SKILL_DIR}/scripts/docx_to_text.py` | Extract plain text from DOCX (WordprocessingML → text, docconv-compatible) |
| `${SKILL_DIR}/scripts/pptx_to_text.py` | Extract text from PPTX slides |
| `${SKILL_DIR}/scripts/odt_to_text.py` | Extract text from ODT files |
| `${SKILL_DIR}/scripts/xml_to_text.py` | Extract text from raw XML files |
| `${SKILL_DIR}/scripts/convert.py` | Multi-format converter (auto-detects format, tries Go binary then Python fallback) |

All scripts are pure Python 3 with **zero external dependencies** (stdlib only).

---

## Primary Workflow: DOCX to XML (AI-optimized)

This is the recommended path when an AI needs to read a DOCX file. DOCX files are ZIP archives containing structured XML files that AI can parse much more accurately than binary.

### Quick extract (AI reads the XML body):

```bash
python ${SKILL_DIR}/scripts/docx_to_xml.py document.docx --body-only
```

Outputs the raw `word/document.xml` (WordprocessingML) to stdout for the AI to parse directly.

### Full extraction (all XML parts):

```bash
python ${SKILL_DIR}/scripts/docx_to_xml.py document.docx --all -o xml_output/
```

Extracts ALL XML files from the DOCX into `xml_output/`, preserving the internal directory structure.

### Structured extraction (default mode):

```bash
python ${SKILL_DIR}/scripts/docx_to_xml.py document.docx -o output_dir/
```

Outputs:
- `document.xml` — Main body content (WordprocessingML)
- `core.xml` — Document metadata (author, dates, title)
- `app.xml` — Application metadata
- `styles.xml` — Style definitions
- `header_1.xml`, `footer_1.xml` — Headers and footers
- `Content_Types.xml` — Internal content type manifest

### Pretty-printing for readability:

```bash
python ${SKILL_DIR}/scripts/docx_to_xml.py document.docx --body-only --pretty
```

## Secondary Workflow: DOCX to Text (human-readable)

```bash
python ${SKILL_DIR}/scripts/docx_to_text.py document.docx
```

Outputs plain text with:
- Paragraph breaks preserved
- Headers and footers included
- Field instruction text (`instrText`) and scripts removed (matching docconv behavior)
- Metadata accessible via `--meta` or `--json` flags

```bash
python ${SKILL_DIR}/scripts/docx_to_text.py document.docx --json
# Returns: {"body": "...", "meta": {"Author": "...", "ModifiedDate": "..."}}
```

## Other Format Conversions

### PPTX slides to text:
```bash
python ${SKILL_DIR}/scripts/pptx_to_text.py presentation.pptx
```

### ODT (OpenDocument) to text:
```bash
python ${SKILL_DIR}/scripts/odt_to_text.py document.odt
```

### General multi-format converter:
```bash
python ${SKILL_DIR}/scripts/convert.py document.docx --json
python ${SKILL_DIR}/scripts/convert.py document.pdf  # requires pdftotext
python ${SKILL_DIR}/scripts/convert.py document.html
python ${SKILL_DIR}/scripts/convert.py document.xml
python ${SKILL_DIR}/scripts/convert.py image.jpg     # requires OCR (Go + tesseract)
```

---

## Go docconv Integration (optional)

If the Go `docd` binary is installed, scripts prefer it for conversion. Install via:

```bash
go install code.sajari.com/docconv/docd@latest
```

System dependencies for the Go binary (Linux):
```bash
sudo apt-get install poppler-utils wv unrtf tidy
```

Start as HTTP service:
```bash
docd -addr :8888 &
curl -s -F input=@document.docx http://localhost:8888/convert
```

Or use CLI mode:
```bash
docd -input document.docx
```

---

## Supported Formats

| Format | Extension | XML Extract | Text Extract | Method |
|--------|-----------|-------------|--------------|--------|
| **DOCX** | .docx | docx_to_xml.py | docx_to_text.py | Pure Python (ZIP + XML) |
| **PPTX** | .pptx | (use --all) | pptx_to_text.py | Pure Python (ZIP + XML) |
| **ODT** | .odt | (use --all) | odt_to_text.py | Pure Python (ZIP + XML) |
| **DOC** | .doc | N/A | convert.py | Requires wvText |
| **PDF** | .pdf | N/A | convert.py | Requires pdftotext |
| **RTF** | .rtf | N/A | convert.py | Requires unrtf |
| **HTML** | .html/.htm | N/A | convert.py | Pure Python / tidy |
| **XML** | .xml | N/A (already XML) | xml_to_text.py | Pure Python |
| **TXT** | .txt | N/A | Direct read | - |
| **Images** | .jpg/.png | N/A | Go docconv (OCR) | Requires tesseract |
| **Pages** | .pages | N/A | Go docconv only | Requires Go binary |
| **URL** | (web) | N/A | Go docconv only | Requires Go binary |

---

## AI Usage Guidelines

### When to use this skill:

1. **User uploads a DOCX file** → Extract raw XML first (`--body-only`). The XML structure preserves formatting, tables, lists, and relationships that are lost in plain text extraction. AI can parse XML much more accurately than binary formats.

2. **User wants document content as text** → Use `docx_to_text.py` for clean plain text output.

3. **User asks "what's in this document?"** → Extract XML first, then fall back to text if needed.

4. **User mentions document metadata** (author, dates) → Use `--json` flag.

5. **User needs to process PPTX, ODT, PDF, etc.** → Use the appropriate script or `convert.py`.

### Key insight: XML > Plain text for AI

DOCX files internally store content as WordprocessingML XML. The raw XML:
- Preserves structural hierarchy (paragraphs, runs, tables, lists)
- Contains formatting information (bold, italic, headings)
- Includes relationships (images, hyperlinks, embedded objects)
- Is easily queryable with XPath or regex

Plain text extraction loses all of this. **Always prefer XML extraction when the AI needs to understand document structure.**

### What to do after extracting XML:

After running `docx_to_xml.py --body-only`, the AI receives WordprocessingML XML like:

```xml
<w:document>
  <w:body>
    <w:p>
      <w:r><w:t>Paragraph text</w:t></w:r>
    </w:p>
    <w:tbl>
      <w:tr>
        <w:tc><w:p><w:r><w:t>Cell 1</w:t></w:r></w:p></w:tc>
        <w:tc><w:p><w:r><w:t>Cell 2</w:t></w:r></w:p></w:tc>
      </w:tr>
    </w:tbl>
  </w:body>
</w:document>
```

Key elements:
- `<w:p>` — Paragraph (contains `<w:r>` text runs)
- `<w:r>` — Text run (contains `<w:t>` text nodes)
- `<w:t>` — Text content
- `<w:tbl>` — Table
- `<w:tr>` — Table row
- `<w:tc>` — Table cell
- `<w:pPr>` — Paragraph properties
- `<w:rPr>` — Run properties (bold, italic, font, size)

---

## Source Code Reference

The original Go implementation is at the workspace root (`docconv-1.3.8/`). Key files:

| File | Line | Purpose |
|------|------|---------|
| `docconv.go:58` | `Convert()` | Main entry, routes by MIME type to specific converters |
| `docx.go:25` | `ConvertDocx()` | DOCX → text: opens ZIP, processes Content_Types, extracts header/body/footer |
| `docx.go:152` | `DocxXMLToText()` | WordprocessingML XML → text via XMLToText |
| `xml.go:25` | `XMLToText()` | Core XML tokenizer: extracts text with configurable break/skip elements |
| `xml.go:77` | `XMLToMap()` | Flattens simple XML to `map[string]string` for metadata |
| `pptx.go:13` | `ConvertPptx()` | PPTX → text (same pattern as DOCX) |
| `odt.go:12` | `ConvertODT()` | ODT → text (ZIP + content.xml + meta.xml) |
| `docd/main.go:45` | `main()` | HTTP server (port 8888) or CLI mode with `-input` flag |
| `docd/convert.go:24` | `convert()` | HTTP handler: accepts multipart uploads or path parameter |
| `client/client.go:85` | `Convert()` | HTTP client for remote docd servers |
