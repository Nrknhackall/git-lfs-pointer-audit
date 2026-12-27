"""Validate the textual structure of a Git LFS pointer without fetching its object."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

VERSION = "https://git-lfs.github.com/spec/v1"
KEY = re.compile(r"^[a-z0-9.-]+$")
OID = re.compile(r"^sha256:[0-9a-f]{64}$")
SIZE = re.compile(r"^(?:0|[1-9][0-9]*)$")


def audit(raw: bytes) -> tuple[dict[str, str], list[str]]:
    errors: list[str] = []
    fields: dict[str, str] = {}
    if not raw:
        return fields, errors
    if len(raw) >= 1024:
        errors.append("pointer must be smaller than 1024 bytes")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return fields, errors + ["pointer must contain only UTF-8 text"]
    if not text.endswith("\n"):
        errors.append("pointer must end with a newline")
    if "\r" in text:
        errors.append("pointer lines must use LF newlines")
    # The pointer format uses LF bytes as its only line separator. str.splitlines()
    # also treats Unicode separators such as U+2028 as newlines and can accept
    # malformed pointers that use them in place of LF.
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    keys: list[str] = []
    for line_no, line in enumerate(lines, 1):
        if line.count(" ") != 1:
            errors.append(f"line {line_no}: expected exactly one space between key and value")
            continue
        key, value = line.split(" ", 1)
        if not KEY.fullmatch(key):
            errors.append(f"line {line_no}: invalid pointer key: {key}")
            continue
        if not value:
            errors.append(f"line {line_no}: value for '{key}' must not be empty")
            continue
        if key in fields:
            errors.append(f"line {line_no}: duplicate pointer key: {key}")
            continue
        fields[key] = value
        keys.append(key)
    if keys and keys[0] != "version":
        errors.append("version must be the first pointer key")
    if len(keys) > 2 and keys[1:] != sorted(keys[1:]):
        errors.append("pointer keys after version must be sorted alphabetically")
    if fields.get("version") != VERSION:
        errors.append("version must equal https://git-lfs.github.com/spec/v1")
    if not OID.fullmatch(fields.get("oid", "")):
        errors.append("oid must use sha256 followed by 64 lowercase hexadecimal characters")
    if not SIZE.fullmatch(fields.get("size", "")):
        errors.append("size must be a non-negative decimal byte count")
    return fields, errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate a Git LFS pointer file locally; never downloads the referenced object.")
    parser.add_argument("file", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        raw = args.file.read_bytes()
    except OSError as exc:
        print(f"ERROR: cannot read pointer: {exc}", file=sys.stderr)
        return 2
    fields, errors = audit(raw)
    report = {"version": fields.get("version"), "oid": fields.get("oid"), "size": fields.get("size"), "extraKeys": sorted(set(fields) - {"version", "oid", "size"})}
    if args.json:
        print(json.dumps({"pointer": report, "errors": errors, "valid": not errors}, ensure_ascii=False, indent=2))
    elif not raw:
        print("OK: empty file (valid Git LFS empty object)")
    elif errors:
        for error in errors:
            print(f"ERROR: {error}")
    else:
        print(f"OK: Git LFS pointer for {report['size']} bytes ({report['oid']})")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
