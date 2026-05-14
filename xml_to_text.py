"""
Extract plain text from XML files.

Usage:
    python xml_to_text.py <input.xml> [--json]
"""

import argparse
import json
import os
import sys
import xml.etree.ElementTree as ET


def extract_text_from_xml(xml_path):
    if not os.path.exists(xml_path):
        raise FileNotFoundError(f"File not found: {xml_path}")

    with open(xml_path, "rb") as f:
        data = f.read()

    return _xml_to_text(data), {}


def _xml_to_text(xml_data):
    result = []
    try:
        root = ET.fromstring(xml_data)
    except ET.ParseError:
        # Try as text
        return xml_data.decode("utf-8", errors="replace")

    def traverse(elem, depth=0):
        if elem.text and elem.text.strip():
            result.append(elem.text.strip())
        for child in elem:
            traverse(child, depth + 1)
        if elem.tail and elem.tail.strip():
            result.append(elem.tail.strip())

    traverse(root)
    return "\n".join(result)


def main():
    parser = argparse.ArgumentParser(description="Extract plain text from XML")
    parser.add_argument("input", help="Input XML file path")
    parser.add_argument("--json", "-j", action="store_true", help="Output as JSON")
    args = parser.parse_args()

    try:
        text, meta = extract_text_from_xml(args.input)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    if args.json:
        print(json.dumps({"body": text, "meta": meta}, ensure_ascii=False, indent=2))
    else:
        print(text)


if __name__ == "__main__":
    main()
