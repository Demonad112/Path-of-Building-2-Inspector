#!/usr/bin/env python3
"""Path of Building 2 (PoB2) build code decoder (self-contained skill launcher).

Decodes base64url + zlib PoB2 share codes into character stats, damage, defences,
skills/gem links and items using only the values cached inside the PoB2 XML. Truncated
codes are recovered section by section (zlib.decompressobj + tolerant XML parsing).
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pob2_workbench.codec import decode_pob_code  # noqa: E402
from pob2_workbench.render_decode import render_decode_markdown  # noqa: E402
from pob2_workbench.xmlparse import extract_xml_data  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Decode a Path of Building 2 (PoB2) build code.")
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--file", help="Path to a text file containing the PoB2 build code (or '-' for stdin).")
    src.add_argument("--code", help="Raw PoB2 build code string.")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown", help="Output format.")
    parser.add_argument("--raw-xml", help="Optional path to save the raw decompressed XML.")
    args = parser.parse_args()

    try:
        if args.file == "-":
            raw_code = sys.stdin.read()
        elif args.file:
            with open(args.file, "r", encoding="utf-8") as fh:
                raw_code = fh.read()
        else:
            raw_code = args.code

        xml_text, warn = decode_pob_code(raw_code)
        if args.raw_xml:
            with open(args.raw_xml, "w", encoding="utf-8") as out_fh:
                out_fh.write(xml_text)

        data = extract_xml_data(xml_text)
        if warn:
            data["warnings"].insert(0, warn)

        if args.format == "json":
            print(json.dumps(data, indent=2))
        else:
            print(render_decode_markdown(data))
        return 0
    except Exception as exc:  # noqa: BLE001 - report any decode problem to the agent
        print(f"Error decoding PoB2 code: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
