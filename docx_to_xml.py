"""
Extract raw XML from DOCX files.

A DOCX file is a ZIP archive containing multiple XML files.
This script extracts the key XML content, making it easy for AI/LLMs to read
the structured document content.

Usage:
    python docx_to_xml.py <input.docx> [--output <dir>] [--all] [--body-only] [--pretty]

Modes:
    --body-only   Output only word/document.xml body text (default: structured summary)
    --all         Extract ALL XML files from the DOCX
    --pretty      Pretty-print the XML output (requires lxml)

Default mode: prints a structured summary with metadata, body XML, headers, footers.
"""

import argparse
import os
import sys
import zipfile
import xml.dom.minidom
from io import StringIO

NS_WPML = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS_CORE = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
NS_DC = "http://purl.org/dc/elements/1.1/"
NS_DCTERMS = "http://purl.org/dc/terms/"
NS_CP = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
NS_RELS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def extract_docx_xml(docx_path, output_dir=None, extract_all=False, body_only=False, pretty=False):
    if not os.path.exists(docx_path):
        print(f"Error: file not found: {docx_path}", file=sys.stderr)
        sys.exit(1)

    if not zipfile.is_zipfile(docx_path):
        print(f"Error: not a valid DOCX/ZIP file: {docx_path}", file=sys.stderr)
        sys.exit(1)

    with zipfile.ZipFile(docx_path, 'r') as zf:
        files = zf.namelist()

        if extract_all:
            _extract_all(zf, files, output_dir or "docx_xml_output")
            return

        # Build file lookup
        file_map = {f: f for f in files}
        file_map.update({"/" + f: f for f in files})

        # Get parts from [Content_Types].xml
        content_types = _read_zip_file(zf, file_map, "[Content_Types].xml")
        if content_types is None:
            print("Warning: [Content_Types].xml not found", file=sys.stderr)

        # Find document body
        main_part = "word/document.xml"
        if "word/document.xml" not in file_map:
            # Try to find main document part from content types
            main_part = _find_part_by_type(content_types, "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml")
            if main_part is None:
                main_part = "word/document.xml"

        # Extract body XML
        body_xml = _read_zip_file(zf, file_map, main_part)
        if body_xml is None:
            print(f"Error: main document part not found: {main_part}", file=sys.stderr)
            sys.exit(1)

        if body_only:
            _emit_body_only(body_xml, pretty)
            return

        # Extract metadata
        core_xml = _read_zip_file(zf, file_map, "docProps/core.xml")
        app_xml = _read_zip_file(zf, file_map, "docProps/app.xml")

        # Find headers and footers
        headers = _find_parts_by_type(content_types, "application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml")
        footers = _find_parts_by_type(content_types, "application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml")

        # Find styles (useful for understanding formatting)
        styles_xml = _read_zip_file(zf, file_map, "word/styles.xml")

        # Output directory
        out_dir = output_dir or os.path.splitext(os.path.basename(docx_path))[0] + "_xml"
        os.makedirs(out_dir, exist_ok=True)

        # Write body
        _write_xml_file(os.path.join(out_dir, "document.xml"), body_xml, pretty)

        # Write metadata
        if core_xml:
            _write_xml_file(os.path.join(out_dir, "core.xml"), core_xml, pretty)
            _print_metadata_summary(core_xml)
        if app_xml:
            _write_xml_file(os.path.join(out_dir, "app.xml"), app_xml, pretty)

        # Write styles
        if styles_xml:
            _write_xml_file(os.path.join(out_dir, "styles.xml"), styles_xml, pretty)

        # Write headers
        for i, header in enumerate(headers):
            hdr_xml = _read_zip_file(zf, file_map, header)
            if hdr_xml:
                _write_xml_file(os.path.join(out_dir, f"header_{i + 1}.xml"), hdr_xml, pretty)

        # Write footers
        for i, footer in enumerate(footers):
            ftr_xml = _read_zip_file(zf, file_map, footer)
            if ftr_xml:
                _write_xml_file(os.path.join(out_dir, f"footer_{i + 1}.xml"), ftr_xml, pretty)

        # Write content types
        if content_types:
            _write_xml_file(os.path.join(out_dir, "Content_Types.xml"), content_types, pretty)

        print(f"XML output written to: {out_dir}", file=sys.stderr)
        print(f"Body: {os.path.join(out_dir, 'document.xml')}", file=sys.stderr)

        # Also print body to stdout for piping
        if pretty:
            _emit_body_pretty(body_xml)
        else:
            print(body_xml.decode("utf-8", errors="replace"))


def _emit_body_only(body_xml, pretty=False):
    """Print just the body XML to stdout."""
    if pretty:
        _emit_body_pretty(body_xml)
    else:
        sys.stdout.buffer.write(body_xml)


def _emit_body_pretty(body_xml):
    """Pretty-print body XML to stdout."""
    try:
        dom = xml.dom.minidom.parseString(body_xml)
        print(dom.toprettyxml(indent="  "))
    except Exception:
        print(body_xml.decode("utf-8", errors="replace"))


def _print_metadata_summary(core_xml):
    """Print metadata summary to stderr."""
    try:
        dom = xml.dom.minidom.parseString(core_xml)
        root = dom.documentElement
        print("\n--- Document Metadata ---", file=sys.stderr)
        for child in root.childNodes:
            if child.nodeType == child.ELEMENT_NODE:
                tag = child.localName or child.tagName
                text = (child.firstChild and child.firstChild.nodeValue) or ""
                if text.strip():
                    print(f"  {tag}: {text.strip()}", file=sys.stderr)
    except Exception:
        pass


def _read_zip_file(zf, file_map, name):
    """Read a file from the ZIP archive."""
    key = file_map.get(name) or file_map.get("/" + name)
    if key is None:
        return None
    try:
        return zf.read(key)
    except Exception:
        return None


def _find_part_by_type(content_types_xml, content_type):
    """Find part name by content type from [Content_Types].xml."""
    if content_types_xml is None:
        return None
    try:
        dom = xml.dom.minidom.parseString(content_types_xml)
        for override in dom.getElementsByTagName("Override"):
            if override.getAttribute("ContentType") == content_type:
                part = override.getAttribute("PartName")
                return part.lstrip("/")
    except Exception:
        pass
    return None


def _find_parts_by_type(content_types_xml, content_type):
    """Find all part names matching a content type."""
    parts = []
    if content_types_xml is None:
        return parts
    try:
        dom = xml.dom.minidom.parseString(content_types_xml)
        for override in dom.getElementsByTagName("Override"):
            if override.getAttribute("ContentType") == content_type:
                part = override.getAttribute("PartName")
                parts.append(part.lstrip("/"))
    except Exception:
        pass
    return parts


def _write_xml_file(path, data, pretty=False):
    """Write XML data to a file, optionally pretty-printed."""
    if pretty:
        try:
            dom = xml.dom.minidom.parseString(data)
            with open(path, 'w', encoding='utf-8') as f:
                f.write(dom.toprettyxml(indent="  "))
            return
        except Exception:
            pass
    with open(path, 'wb') as f:
        f.write(data)


def _extract_all(zf, files, output_dir):
    """Extract all XML files from the DOCX."""
    os.makedirs(output_dir, exist_ok=True)
    xml_count = 0
    for f in files:
        if f.endswith('.xml') or f.endswith('.rels'):
            data = zf.read(f)
            out_path = os.path.join(output_dir, f.replace('/', os.sep))
            os.makedirs(os.path.dirname(out_path), exist_ok=True)
            with open(out_path, 'wb') as wf:
                wf.write(data)
            xml_count += 1
    print(f"Extracted {xml_count} XML files to: {output_dir}", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description="Extract XML from DOCX files")
    parser.add_argument("input", help="Input DOCX file path")
    parser.add_argument("--output", "-o", help="Output directory for XML files")
    parser.add_argument("--all", "-a", action="store_true", help="Extract ALL XML files from DOCX")
    parser.add_argument("--body-only", "-b", action="store_true", help="Output only the document body XML to stdout")
    parser.add_argument("--pretty", "-p", action="store_true", help="Pretty-print XML output")
    args = parser.parse_args()

    extract_docx_xml(
        args.input,
        output_dir=args.output,
        extract_all=args.all,
        body_only=args.body_only,
        pretty=args.pretty,
    )


if __name__ == "__main__":
    main()
