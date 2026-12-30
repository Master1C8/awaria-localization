#!/usr/bin/env python3
"""Package the checked Awaria renderer and four compatible locale ZIPs."""

import argparse
import io
import json
from pathlib import Path
import runpy
from zipfile import ZipFile

from build_fonts import ASSET, LOCALES, ROOT, corpus, digest, load_json


def pack(stage, languages, destination):
    review = load_json(ROOT / "review/independent.json")
    pins = load_json(ROOT / "review/font-audit.json")["source"]
    fonts = load_json(stage / "fonts/font-build.json")
    layout = load_json(stage / "layout-checks.json")
    coverage = load_json(stage / "patched-coverage.json")
    if (digest(languages.read_bytes()) != review["groupArchiveSha256"]
            or fonts["localeArchiveSha256"] != review["groupArchiveSha256"]
            or coverage["reviewedArchiveSha256"] != review["groupArchiveSha256"]
            or layout["shapeMapSha256"] != fonts["shapeMapSha256"]
            or set(layout["locales"]) != set(LOCALES)):
        raise ValueError("Font, layout, and localization evidence must refer to the same reviewed corpus.")
    if len(coverage["locales"]) != len(review["locales"]) or any(
        role["missing"] for locale in coverage["locales"].values() for role in locale["roles"].values()
    ):
        raise ValueError("Candidate does not cover every visible character in the reviewed packs.")
    payload = {
        f"renderer/Awaria_Data/{ASSET}": (stage / f"fonts/{ASSET}").read_bytes(),
        "renderer/Awaria_Data/Managed/Unity.TextMeshPro.dll": (stage / "managed/Unity.TextMeshPro.dll").read_bytes(),
        "renderer/Awaria_Data/Managed/Awaria.ScriptLayout.dll": (stage / "managed/Awaria.ScriptLayout.dll").read_bytes(),
    }
    if (digest(payload[f"renderer/Awaria_Data/{ASSET}"]) != fonts["assetSha256"]
            or digest(payload["renderer/Awaria_Data/Managed/Unity.TextMeshPro.dll"]) == pins["stock"]["Managed/Unity.TextMeshPro.dll"]):
        raise ValueError("Renderer binaries do not match the verified font and TMP patch.")
    native = runpy.run_path(str(ROOT / "tools/localize.py"))
    inventory = load_json(ROOT / "source-manifest.json")
    locale_config = load_json(ROOT / "translations/locales.json")
    reviewed_text = corpus(languages, review)
    with ZipFile(languages) as reviewed:
        for locale in LOCALES:
            record = review["locales"][locale]
            source = layout["locales"][locale]
            translation = (ROOT / "translations" / f"{locale}.json").read_bytes()
            translation_digest = digest(translation)
            if (source["translationSha256"] != translation_digest
                    or source["checkedRows"] != 201 or source["shapedRows"] != 190):
                raise ValueError(f"Incomplete layout checks for {locale}")
            zip_bytes = reviewed.read(record["package"])
            if digest(zip_bytes) != record["packageSha256"]:
                raise ValueError(f"Reviewed ZIP mismatch: {locale}")
            if translation_digest != record["translationSha256"]:
                rows = json.loads(translation)
                rules = native["locale_rules"](locale, locale_config[locale]["chapter10"])
                files = native["validate_target"](inventory, rows, **rules)
                known = set("".join(reviewed_text[locale].values()))
                for name, lines in rows.items():
                    for index, text in enumerate(lines, 1):
                        key = f"{name}:{index}"
                        if key in reviewed_text[locale] and not set(text) <= known:
                            raise ValueError(f"Refresh the font audit for new characters in {locale}/{key}")
                zip_bytes = native["archive_bytes"](files, native["BATCH_INSTRUCTIONS"], "Install.txt")
            payload[f"languages/{record['package']}"] = zip_bytes
    documents = ROOT / "tools/script_rendering"
    payload["licenses/OFL-1.1.txt"] = (documents / "fonts/NotoSansDevanagari-OFL.txt").read_bytes()
    payload["licenses/NOTICES.txt"] = (documents / "fonts/NOTICES.txt").read_bytes()
    manifest = {
        "uploadId": pins["uploadId"],
        "platform": "Windows itch.io",
        "unityVersion": coverage["unityVersion"],
        "originalFiles": {
            "Awaria_Data/sharedassets0.assets": pins["stock"][ASSET],
            "Awaria_Data/Managed/Unity.TextMeshPro.dll": pins["stock"]["Managed/Unity.TextMeshPro.dll"],
        },
        "fileSha256": {name: digest(data) for name, data in payload.items()},
        "shapingTests": layout["locales"],
        "missingVisibleGlyphs": {locale: 0 for locale in coverage["locales"]},
        "runtime": "not-run",
        "visual": "not-run",
    }
    payload["manifest.json"] = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode()
    instructions = (documents / "INSTALL.ru.txt").read_bytes()
    data = native["archive_bytes"](payload, instructions, "INSTALL.ru.txt")
    with ZipFile(io.BytesIO(data)) as package:
        expected = {**payload, "INSTALL.ru.txt": instructions}
        if package.testzip() or package.namelist() != list(expected) or any(
            package.read(name) != value for name, value in expected.items()
        ):
            raise ValueError("Generated ZIP does not restore the verified payload.")
    with destination.open("xb") as handle:
        handle.write(data)
    manifest["archiveSha256"] = digest(data)
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for item in ("stage", "reviewed_archive", "output"):
        parser.add_argument(item, type=Path)
    args = parser.parse_args()
    pack(args.stage, args.reviewed_archive, args.output)
