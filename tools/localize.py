#!/usr/bin/env python3
"""Validate and package Awaria's native line-oriented locale files."""
import argparse
import codecs
import hashlib
import io
import json
from pathlib import Path
import re
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
NAMES = ("m.json", "ch.json", "g.json", *(f"{n}.json" for n in range(1, 14)))
EXACT_LINES = {
    "m.json:25": "original creator credit",
    "m.json:27": "original sound design credit",
    "m.json:29": "original composer credit",
    "m.json:31": "sentinel disabling optional translation credits",
    "m.json:32": "translator instruction read as an unused line",
    "9.json:2": "intentional, unnamed speaker label",
    "13.json:11": "intentional silent reply",
}
RUSSIAN = re.compile(r"[А-Яа-яЁё]")
NUMBER = re.compile(r"[0-9]+")
BRACKETS = re.compile(r"(?P<left>\[ +)\S(?:.*\S)?(?P<right> +\])")
SYMBOL = re.compile(r"\b(?:A|F|II|III|IV|V|Mittsies)\b")
WORD_LETTERS = r"A-Za-zÀ-ÖØ-öø-ɏ\u0300-\u036f\u0400-\u052f\u1e00-\u1eff"
MULTILINGUAL_SYMBOL = re.compile(rf"(?<![{WORD_LETTERS}])(?:A|F|II|III|IV|V|Mittsies)(?![{WORD_LETTERS}])")
SCRIPT = {
    "zh": r"[\u3400-\u9fff]", "zh-TW": r"[\u3400-\u9fff]",
    "ja": r"[\u3040-\u30ff\u3400-\u9fff]", "ko": r"[\uac00-\ud7af]",
    "th": r"[\u0e00-\u0e7f]", "uk": r"[А-Яа-яІіЇїЄєҐґ]",
    "ar": r"[\u0621-\u064a]", "fa": r"[\u0621-\u06d3]",
    "he": r"[\u05d0-\u05ea]", "hi": r"[\u0904-\u0939]",
    "bg": r"[\u0400-\u052f]", "sr": r"[\u0400-\u052f]",
    "el": r"[\u0370-\u03ff\u1f00-\u1fff]",
}
LOCALE_QUOTES = [("«", "»"), ("“", "”"), ("„", "“"), ("„", "”"), ('"', '"'), ("「", "」"), ("『", "』"), ("״", "״")]
BATCH_INSTRUCTIONS = (
    "Awaria 1.0 native text patch\n\n"
    "Back up the game's local directory. Extract the archive next to the game executable "
    "so that local/m.json is in the game folder. Restore your original local directory to revert.\n"
    "Scope: menus, chapter briefings, cutscenes, gallery. Static validation only.\n"
).encode()


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read_source(path):
    raw = path.read_bytes()
    if not raw.startswith(codecs.BOM_UTF16_LE):
        raise ValueError(f"{path.name}: expected UTF-16LE BOM")
    text = raw.decode("utf-16")
    lines = text.split("\r\n")
    terminal = lines[-1] == ""
    if terminal:
        lines.pop()
    if any("\r" in line or "\n" in line for line in lines):
        raise ValueError(f"{path.name}: non-CRLF line break")
    return raw, lines, terminal


def encode(lines, terminal):
    text = "\r\n".join(lines) + ("\r\n" if terminal else "")
    return codecs.BOM_UTF16_LE + text.encode("utf-16-le")


def layout(text):
    return text[: len(text) - len(text.lstrip(" "))], text[len(text.rstrip(" ")):]


def make_inventory(source_dir, receipt_path):
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    expected = {Path(row["path"]).name: row["sha256"] for row in receipt["files"]}
    if set(expected) != set(NAMES):
        raise ValueError("The original archive receipt must cover exactly 16 locale files.")
    files = {}
    for name in NAMES:
        raw, lines, terminal = read_source(source_dir / name)
        if sha256(raw) != expected[name] or encode(lines, terminal) != raw:
            raise ValueError(f"{name}: original hash or byte-for-byte round trip mismatch")
        rows = []
        for index, line in enumerate(lines, 1):
            key = f"{name}:{index}"
            row = {"id": key, "sourceSha256": sha256(line.encode("utf-8"))}
            if not line or key in EXACT_LINES:
                row.update(exact=line, reason=EXACT_LINES.get(key, "blank index slot"))
            else:
                brackets = BRACKETS.fullmatch(line) if name not in ("m.json", "ch.json", "g.json") else None
                row.update(spaces=list(layout(line)), numbers=NUMBER.findall(line), symbols=SYMBOL.findall(line))
                if brackets:
                    row["speakerDelimiters"] = [brackets["left"], brackets["right"]]
                if key == "m.json:22":
                    row["hintDelimiters"] = ["[", "]"]
                if name == "g.json" and index >= 15:
                    row["quotationDelimiters"] = ["«", "»"]
                if key == "ch.json:10":
                    row["exactTarget"] = "Глава 10: ???"
            rows.append(row)
        files[name] = {"sha256": expected[name], "terminalNewline": terminal, "rows": rows}
    return {
        "schemaVersion": 1,
        "game": "Awaria",
        "gameVersion": "1.0",
        "sourceLocale": "en",
        "itchUploadId": receipt["uploadId"],
        "centralDirectorySha256": receipt["centralDirectorySha256"],
        "files": files,
    }


def validate_target(inventory, target, *, alphabet=RUSSIAN, chapter_10=None,
                    quotation_pairs=None, quoted_period=True, symbol_pattern=SYMBOL,
                    extra_symbols=None):
    files = inventory["files"]
    if list(files) != list(NAMES) or list(target) != list(NAMES):
        raise ValueError("Expected the 16 native locale files in inventory order.")
    output = {}
    for name, spec in files.items():
        lines = target[name]
        if not isinstance(lines, list) or len(lines) != len(spec["rows"]):
            raise ValueError(f"{name}: incorrect line count")
        for line, row in zip(lines, spec["rows"]):
            key = row["id"]
            if not isinstance(line, str) or any(ord(ch) < 32 or ch in "\u2028\u2029\ufeff" for ch in line):
                raise ValueError(f"{key}: non-text, control character or embedded newline")
            if "exact" in row:
                if line != row["exact"]:
                    raise ValueError(f"{key}: protected line changed ({row['reason']})")
                continue
            if not alphabet.search(line) or list(layout(line)) != row["spaces"]:
                raise ValueError(f"{key}: target script or original boundary spaces missing")
            if "exactTarget" in row:
                if line != (chapter_10 or row["exactTarget"]):
                    raise ValueError(f"{key}: intentional title placeholder changed")
            else:
                symbols = symbol_pattern.findall(line)
                extra = (extra_symbols or {}).get(key)
                if NUMBER.findall(line) != row["numbers"] or (
                    symbols != row["symbols"] and (not extra or symbols != row["symbols"] + extra)
                ):
                    raise ValueError(f"{key}: a protected number, Roman numeral, sector letter or credit changed")
            if "speakerDelimiters" in row:
                brackets = BRACKETS.fullmatch(line)
                if not brackets or [brackets["left"], brackets["right"]] != row["speakerDelimiters"]:
                    raise ValueError(f"{key}: speaker delimiters changed")
            for field in ("hintDelimiters", "quotationDelimiters"):
                if field in row:
                    is_quote = field == "quotationDelimiters"
                    pairs = quotation_pairs if is_quote and quotation_pairs else [row[field]]
                    boundary = line.removesuffix(".") if is_quote and quoted_period else line
                    if not any(boundary.startswith(left) and boundary.endswith(right) for left, right in pairs):
                        raise ValueError(f"{key}: {field} changed")
        output[f"local/{name}"] = encode(lines, spec["terminalNewline"])
    return output


def archive_bytes(output, instructions, instructions_name="Установка.txt"):
    stream = io.BytesIO()
    with ZipFile(stream, "w", ZIP_DEFLATED, compresslevel=9) as zf:
        for path, data in {**output, instructions_name: instructions}.items():
            member = ZipInfo(path)
            member.create_system = 3
            member.compress_type = ZIP_DEFLATED
            member.external_attr = 0o100644 << 16
            zf.writestr(member, data, compresslevel=9)
    return stream.getvalue()


def locale_rules(locale, chapter_10):
    # In the approved Italian success banner, A is a preposition.
    extra_symbols = {"m.json:18": ["A"]} if locale == "it" else {}
    return dict(alphabet=re.compile(SCRIPT.get(locale, r"[A-Za-zÀ-ž]")),
                chapter_10=chapter_10, quotation_pairs=LOCALE_QUOTES, quoted_period=locale in ("ru", "uk"),
                symbol_pattern=MULTILINGUAL_SYMBOL, extra_symbols=extra_symbols)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    inventory = sub.add_parser("inventory")
    inventory.add_argument("source_dir", type=Path)
    inventory.add_argument("receipt", type=Path)
    check = sub.add_parser("check")
    check.add_argument("--original", type=Path)
    check.add_argument("--receipt", type=Path)
    check.add_argument("--locale", default="ru")
    build = sub.add_parser("package")
    build.add_argument("output", type=Path)
    build.add_argument("--locale", default="ru")
    args = parser.parse_args()
    manifest_path = ROOT / "source-manifest.json"
    if args.action == "inventory":
        source = make_inventory(args.source_dir, args.receipt)
        sys.stdout.buffer.write((json.dumps(source, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        return
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if args.action == "check" and (args.original or args.receipt):
        if not args.original or not args.receipt:
            parser.error("--original and --receipt must be supplied together")
        if make_inventory(args.original, args.receipt) != manifest:
            raise ValueError("Original inventory drift")
    locale = args.locale
    rules = {}
    instructions_name = "Установка.txt"
    if locale != "ru":
        locales_path = ROOT / "translations/locales.json"
        locales = json.loads(locales_path.read_text(encoding="utf-8")) if locales_path.exists() else {}
        if locale not in locales:
            parser.error(f"No delivered locale configuration for {locale!r}")
        rules = locale_rules(locale, locales[locale]["chapter10"])
        instructions_name = "Install.txt"
    manual = json.loads((ROOT / "translations" / f"{locale}.json").read_text(encoding="utf-8"))
    output = validate_target(manifest, manual, **rules)
    if args.action == "package":
        instructions = (ROOT / "Установка.txt").read_bytes() if locale == "ru" else BATCH_INSTRUCTIONS
        data = archive_bytes(output, instructions, instructions_name)
        expected = {**output, instructions_name: instructions}
        with ZipFile(io.BytesIO(data)) as zf:
            if zf.testzip() or zf.namelist() != list(expected):
                raise ValueError("Invalid archive or member list")
            if any(zf.read(path) != content for path, content in expected.items()):
                raise ValueError("Packaged bytes differ from validated files")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes(data)
        print(f"{args.output}  SHA-256 {sha256(data)}")
    rows = sum(len(lines) for lines in manual.values())
    unchanged = sum("exact" in row for spec in manifest["files"].values() for row in spec["rows"])
    print(f"{len(output)} files, {rows} source slots, {rows - unchanged} translated, {unchanged} preserved exactly.")


if __name__ == "__main__":
    main()
