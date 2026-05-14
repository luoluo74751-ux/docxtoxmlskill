"""
General document-to-text converter.

Supports: DOCX, PPTX, ODT, PDF, DOC, RTF, HTML, XML, TXT, images (OCR).

Tries in order:
1. Go docconv binary (if installed)
2. Pure Python fallback implementations
3. External tools (pandoc, pdftotext, etc.)

Usage:
    python convert.py <input_file> [--format <mime|ext>] [--json] [--meta-only]
"""

import argparse
import json
import os
import subprocess
import sys


def convert_file(filepath, output_json=False, meta_only=False, format_hint=None):
    """Convert a file to text. Returns (body_text, meta_dict)."""
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"File not found: {filepath}")

    ext = os.path.splitext(filepath)[1].lower()

    # Try Go docconv binary first
    try:
        return _convert_via_docconv(filepath)
    except Exception:
        pass

    # Python fallback based on extension
    if ext == ".docx":
        from docx_to_text import extract_text_from_docx
        return extract_text_from_docx(filepath)

    elif ext == ".pptx":
        from pptx_to_text import extract_text_from_pptx
        return extract_text_from_pptx(filepath)

    elif ext == ".odt":
        from odt_to_text import extract_text_from_odt
        return extract_text_from_odt(filepath)

    elif ext == ".xml":
        from xml_to_text import extract_text_from_xml
        return extract_text_from_xml(filepath)

    elif ext in (".txt", ".md", ".csv"):
        with open(filepath, "r", encoding="utf-8", errors="replace") as f:
            return f.read(), {}

    elif ext == ".pdf":
        return _convert_via_pdftotext(filepath)

    elif ext == ".html" or ext == ".htm":
        return _convert_html(filepath)

    elif ext == ".rtf":
        return _convert_via_unrtf(filepath)

    elif ext == ".doc":
        return _convert_via_wvtext(filepath)

    else:
        # Unknown format: try reading as raw text
        try:
            with open(filepath, "r", encoding="utf-8", errors="replace") as f:
                return f.read(), {}
        except Exception:
            raise ValueError(f"Unsupported file format: {ext}")


def _convert_via_docconv(filepath):
    """Use the Go docconv HTTP server or CLI to convert."""
    # Try docd CLI first
    try:
        result = subprocess.run(
            ["docd", "-input", filepath],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode == 0:
            return result.stdout, {}
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass

    # Try docconv-client with local server
    try:
        result = subprocess.run(
            ["docconv-client", "-path", filepath],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode == 0:
            data = json.loads(result.stdout)
            return data.get("body", ""), data.get("meta", {})
    except (FileNotFoundError, subprocess.TimeoutExpired, json.JSONDecodeError):
        pass

    raise RuntimeError("docconv not available")


def _convert_via_pdftotext(filepath):
    """Convert PDF using pdftotext and pdfinfo."""
    try:
        text_result = subprocess.run(
            ["pdftotext", "-layout", filepath, "-"],
            capture_output=True, text=True, timeout=60,
        )
        info_result = subprocess.run(
            ["pdfinfo", filepath],
            capture_output=True, text=True, timeout=30,
        )
        meta = {}
        if info_result.returncode == 0:
            for line in info_result.stdout.strip().split("\n"):
                if ":" in line:
                    k, v = line.split(":", 1)
                    meta[k.strip()] = v.strip()
        return text_result.stdout, meta
    except FileNotFoundError:
        raise RuntimeError("pdftotext not installed. Install poppler-utils.")


def _convert_html(filepath):
    """Convert HTML to text."""
    try:
        from html.parser import HTMLParser

        class TextExtractor(HTMLParser):
            def __init__(self):
                super().__init__()
                self.text = []
            def handle_data(self, data):
                self.text.append(data)

        with open(filepath, "r", encoding="utf-8", errors="replace") as f:
            html = f.read()
        parser = TextExtractor()
        parser.feed(html)
        return "\n".join(parser.text), {}
    except Exception as e:
        raise RuntimeError(f"HTML conversion failed: {e}")


def _convert_via_unrtf(filepath):
    """Convert RTF using unrtf."""
    try:
        result = subprocess.run(
            ["unrtf", "--text", filepath],
            capture_output=True, text=True, timeout=30,
        )
        return result.stdout, {}
    except FileNotFoundError:
        raise RuntimeError("unrtf not installed")


def _convert_via_wvtext(filepath):
    """Convert .doc using wvText."""
    try:
        result = subprocess.run(
            ["wvText", filepath, "-"],
            capture_output=True, text=True, timeout=30,
        )
        return result.stdout, {}
    except FileNotFoundError:
        raise RuntimeError("wvText not installed")


def main():
    parser = argparse.ArgumentParser(
        description="Convert documents to plain text (docconv wrapper)"
    )
    parser.add_argument("input", help="Input file path")
    parser.add_argument("--format", "-f", help="MIME type or extension hint")
    parser.add_argument("--json", "-j", action="store_true", help="Output as JSON")
    parser.add_argument("--meta-only", "-m", action="store_true", help="Only show metadata")
    args = parser.parse_args()

    try:
        text, meta = convert_file(args.input, args.json, args.meta_only, args.format)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    if args.meta_only:
        for k, v in sorted(meta.items()):
            print(f"{k}: {v}")
    elif args.json:
        print(json.dumps({"body": text, "meta": meta}, ensure_ascii=False, indent=2))
    else:
        print(text)


if __name__ == "__main__":
    main()
