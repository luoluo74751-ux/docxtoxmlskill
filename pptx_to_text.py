"""
Extract plain text from PPTX files.

Pure Python implementation. Reads PPTX as ZIP, parses Content_Types.xml,
extracts text from slide XML parts.

Usage:
    python pptx_to_text.py <input.pptx> [--json]
"""

import argparse
import json
import os
import sys
import xml.etree.ElementTree as ET
import zipfile


NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_CT = "http://schemas.openxmlformats.org/package/2006/content-types"


def extract_text_from_pptx(pptx_path):
    if not os.path.exists(pptx_path):
        raise FileNotFoundError(f"File not found: {pptx_path}")
    if not zipfile.is_zipfile(pptx_path):
        raise ValueError(f"Not a valid PPTX file: {pptx_path}")

    with zipfile.ZipFile(pptx_path, 'r') as zf:
        files = {f: f for f in zf.namelist()}
        files.update({"/" + f: f for f in files})

        content_types = _read_file(zf, files, "[Content_Types].xml")
        part_types = _parse_content_types(content_types)

        texts = []
        for part_name, ct in part_types.items():
            if ct in (
                "application/vnd.openxmlformats-officedocument.presentationml.slide+xml",
                "application/vnd.openxmlformats-officedocument.drawingml.diagramData+xml",
            ):
                fname = files.get(part_name) or files.get("/" + part_name)
                if fname is None:
                    continue
                try:
                    data = zf.read(fname)
                    text = _slide_xml_to_text(data)
                    if text.strip():
                        texts.append(text.strip())
                except Exception:
                    pass

        return "\n\n".join(texts), {}


def _read_file(zf, files, name):
    key = files.get(name) or files.get("/" + name)
    if key is None:
        return None
    try:
        return zf.read(key)
    except Exception:
        return None


def _parse_content_types(xml_data):
    parts = {}
    if xml_data is None:
        return parts
    try:
        root = ET.fromstring(xml_data)
        ns = "{http://schemas.openxmlformats.org/package/2006/content-types}"
        for override in root.findall(f"{ns}Override"):
            ct = override.get("ContentType", "")
            part = override.get("PartName", "")
            if ct and part:
                parts[part] = ct
    except Exception:
        pass
    return parts


def _slide_xml_to_text(xml_data):
    result = []

    try:
        root = ET.fromstring(xml_data)
    except ET.ParseError:
        return ""

    for elem in root.iter():
        if elem.text and elem.text.strip():
            tag = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag
            if tag == "t":  # <a:t> text runs
                result.append(elem.text)
            elif tag == "p":  # paragraph marker
                if result and not result[-1].endswith("\n"):
                    result.append("\n")

    text = "".join(result)
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Extract plain text from PPTX")
    parser.add_argument("input", help="Input PPTX file path")
    parser.add_argument("--json", "-j", action="store_true", help="Output as JSON")
    args = parser.parse_args()

    try:
        text, meta = extract_text_from_pptx(args.input)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    if args.json:
        print(json.dumps({"body": text, "meta": meta}, ensure_ascii=False, indent=2))
    else:
        print(text)


if __name__ == "__main__":
    main()
