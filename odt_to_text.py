"""
Extract plain text from ODT files.

Usage:
    python odt_to_text.py <input.odt> [--json]
"""

import argparse
import json
import os
import sys
import xml.etree.ElementTree as ET
import zipfile


NS_OFFICE = "urn:oasis:names:tc:opendocument:xmlns:office:1.0"
NS_TEXT = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"
NS_META = "urn:oasis:names:tc:opendocument:xmlns:meta:1.0"


def extract_text_from_odt(odt_path):
    if not os.path.exists(odt_path):
        raise FileNotFoundError(f"File not found: {odt_path}")
    if not zipfile.is_zipfile(odt_path):
        raise ValueError(f"Not a valid ODT file: {odt_path}")

    with zipfile.ZipFile(odt_path, 'r') as zf:
        meta = {}
        text = ""

        files = zf.namelist()
        for fname in files:
            basename = os.path.basename(fname)
            if basename == "meta.xml":
                try:
                    data = zf.read(fname)
                    meta = _parse_odt_meta(data)
                except Exception:
                    pass
            elif basename == "content.xml":
                try:
                    data = zf.read(fname)
                    text = _odt_content_to_text(data)
                except Exception:
                    pass

        return text, meta


def _parse_odt_meta(xml_data):
    meta = {}
    try:
        root = ET.fromstring(xml_data)
        ns = "{urn:oasis:names:tc:opendocument:xmlns:meta:1.0}"
        tag_map = {
            f"{ns}creator": "Author",
            f"{ns}creation-date": "CreatedDate",
            f"{ns}date": "ModifiedDate",
            f"{ns}title": "Title",
            f"{ns}description": "Description",
        }
        for elem in root.iter():
            if elem.tag in tag_map and elem.text:
                meta[tag_map[elem.tag]] = elem.text.strip()
    except Exception:
        pass
    return meta


def _odt_content_to_text(xml_data):
    result = []

    try:
        root = ET.fromstring(xml_data)
    except ET.ParseError:
        return ""

    ns_text = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
    ns_tab = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"

    for elem in root.iter():
        tag = elem.tag
        if tag == f"{ns_text}p":
            # Paragraph: recurse to collect text, then add newline
            text_content = "".join(
                child.text or "" for child in elem.iter()
                if child.tag == f"{ns_text}span" or child.tag.endswith("}span")
            )
            # Fallback: just get all text
            if not text_content.strip():
                text_content = "".join(
                    ch for ch in elem.itertext()
                )
            if text_content.strip():
                result.append(text_content.strip() + "\n")
        elif tag in (f"{ns_text}h",):
            # Headings
            text_content = "".join(ch for ch in elem.itertext())
            if text_content.strip():
                result.append(text_content.strip() + "\n")

    return "".join(result)


def main():
    parser = argparse.ArgumentParser(description="Extract plain text from ODT")
    parser.add_argument("input", help="Input ODT file path")
    parser.add_argument("--json", "-j", action="store_true", help="Output as JSON")
    args = parser.parse_args()

    try:
        text, meta = extract_text_from_odt(args.input)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    if args.json:
        print(json.dumps({"body": text, "meta": meta}, ensure_ascii=False, indent=2))
    else:
        print(text)


if __name__ == "__main__":
    main()
