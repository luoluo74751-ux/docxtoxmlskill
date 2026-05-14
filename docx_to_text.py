"""
Extract plain text from DOCX files.

Pure Python implementation that mirrors the logic in docconv's docx.go.
Reads DOCX as ZIP, parses Content_Types.xml, extracts text from
WordprocessingML XML parts (body, headers, footers).

This is the "docconv-compatible" text extraction path. For raw XML,
use docx_to_xml.py instead.

Usage:
    python docx_to_text.py <input.docx> [--meta] [--json]
"""

import argparse
import json
import os
import sys
import xml.etree.ElementTree as ET
import zipfile


# WordprocessingML namespace
NS_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
# Core properties namespace for metadata
NS_CP = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
NS_DC = "http://purl.org/dc/elements/1.1/"
NS_DCTERMS = "http://purl.org/dc/terms/"


def extract_text_from_docx(docx_path):
    """Extract text from DOCX. Returns (body_text, meta_dict)."""
    if not os.path.exists(docx_path):
        raise FileNotFoundError(f"File not found: {docx_path}")
    if not zipfile.is_zipfile(docx_path):
        raise ValueError(f"Not a valid DOCX file: {docx_path}")

    with zipfile.ZipFile(docx_path, 'r') as zf:
        files = {f: f for f in zf.namelist()}
        files.update({"/" + f: f for f in files})

        # Parse Content_Types.xml to find part types
        content_types = _read_file(zf, files, "[Content_Types].xml")
        part_types = _parse_content_types(content_types)

        meta = {}
        text_header = ""
        text_body = ""
        text_footer = ""

        for part_name, ct in part_types.items():
            fname = files.get(part_name) or files.get("/" + part_name)
            if fname is None:
                continue

            try:
                data = zf.read(fname)
            except Exception:
                continue

            if ct == "application/vnd.openxmlformats-package.core-properties+xml":
                meta = _parse_core_properties(data)
            elif ct == "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml":
                text_body += _wordprocessingml_to_text(data) + "\n"
            elif ct == "application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml":
                text_header += _wordprocessingml_to_text(data) + "\n"
            elif ct == "application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml":
                text_footer += _wordprocessingml_to_text(data) + "\n"

        full_text = (text_header + "\n" + text_body + "\n" + text_footer).strip()
        return full_text, meta


def _read_file(zf, files, name):
    """Read a file from ZIP by name."""
    key = files.get(name) or files.get("/" + name)
    if key is None:
        return None
    try:
        return zf.read(key)
    except Exception:
        return None


def _parse_content_types(xml_data):
    """Parse [Content_Types].xml to get part type mapping."""
    parts = {}
    if xml_data is None:
        return parts
    try:
        root = ET.fromstring(xml_data)
        for override in root.findall("{http://schemas.openxmlformats.org/package/2006/content-types}Override"):
            ct = override.get("ContentType", "")
            part = override.get("PartName", "")
            if ct and part:
                parts[part] = ct
    except Exception:
        pass
    return parts


def _parse_core_properties(xml_data):
    """Parse core.xml/docProps/core.xml for metadata."""
    meta = {}
    if xml_data is None:
        return meta

    # Map of element local names to metadata keys
    tag_map = {
        "creator": "Author",
        "lastModifiedBy": "LastModifiedBy",
        "created": "CreatedDate",
        "modified": "ModifiedDate",
        "title": "Title",
        "description": "Description",
        "subject": "Subject",
        "language": "Language",
        "revision": "Revision",
        "keywords": "Keywords",
        "category": "Category",
    }

    try:
        root = ET.fromstring(xml_data)
        for elem in root.iter():
            tag = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag
            if tag in tag_map and elem.text:
                meta[tag_map[tag]] = elem.text.strip()
    except Exception:
        pass
    return meta


def _wordprocessingml_to_text(xml_data):
    """Convert WordprocessingML XML to plain text.

    Mirrors docconv's DocxXMLToText() + XMLToText() logic:
    - Breaks on <w:br/>, <w:p>, <w:tab/>
    - Skips content inside <w:instrText>, <w:script> (field codes, macros)
    - Accumulates all <w:t> text content
    """
    if xml_data is None:
        return ""

    # Build a simple tokenizer that respects the same skip/break rules
    result = []

    try:
        root = ET.fromstring(xml_data)
    except ET.ParseError:
        return ""

    # Namespace helpers
    def tag(elem):
        return elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag

    # Traverse the tree
    _traverse_wpml(root, result, skip_tags={"instrText", "script"}, break_tags={"br", "p", "tab"})

    text = "".join(result)
    # Clean up whitespace
    lines = [line.strip() for line in text.split("\n")]
    return "\n".join(line for line in lines if line)


def _traverse_wpml(elem, result, skip_tags, break_tags):
    """Traverse WordprocessingML element tree and accumulate text."""
    tag_name = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag

    # Handle break elements
    if tag_name in break_tags:
        result.append("\n")

    # Skip these elements entirely (field instruction text, scripts)
    if tag_name in skip_tags:
        return

    # Accumulate text from <w:t> elements
    if tag_name == "t":
        if elem.text:
            result.append(elem.text)
        return

    # Handle paragraph for proper line breaks
    if tag_name == "p":
        # Process children, then add line break
        for child in elem:
            _traverse_wpml(child, result, skip_tags, break_tags)
        result.append("\n")
        return

    # Handle tabs
    if tag_name == "tab":
        result.append("\n")
        return

    # Recurse into children
    for child in elem:
        _traverse_wpml(child, result, skip_tags, break_tags)


def main():
    parser = argparse.ArgumentParser(description="Extract plain text from DOCX files")
    parser.add_argument("input", help="Input DOCX file path")
    parser.add_argument("--meta", "-m", action="store_true", help="Only print metadata")
    parser.add_argument("--json", "-j", action="store_true", help="Output as JSON")
    args = parser.parse_args()

    try:
        text, meta = extract_text_from_docx(args.input)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    if args.meta:
        for k, v in sorted(meta.items()):
            print(f"{k}: {v}")
    elif args.json:
        output = {
            "body": text,
            "meta": meta,
        }
        print(json.dumps(output, ensure_ascii=False, indent=2))
    else:
        print(text)


if __name__ == "__main__":
    main()
