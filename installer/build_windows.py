#!/usr/bin/env python3
"""Build the Awaria localization installer from the canonical translation checkout."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import runpy
import shutil
import struct
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
WINDOWS = ROOT / "installer/windows"
VERSION = "1.0.1"
RENDERER_FILES = {
    "assets": "Awaria_Data/sharedassets0.assets",
    "tmp": "Awaria_Data/Managed/Unity.TextMeshPro.dll",
    "layout": "Awaria_Data/Managed/Awaria.ScriptLayout.dll",
}


def digest(data):
    return sha256(data).hexdigest()


def json_bytes(value):
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode()


def load(path):
    return json.loads(path.read_bytes())


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()


def provenance():
    if git("branch", "--show-current") != "main" or git("status", "--porcelain"):
        raise ValueError("Build the release from clean canonical main.")
    remote = git("remote", "get-url", "origin").removesuffix(".git")
    if not re.fullmatch(r"https://github\.com/Master1C8/[\w.-]+", remote):
        raise ValueError("Expected the canonical Master1C8 HTTPS remote.")
    commit = git("rev-parse", "HEAD")
    branch = git("ls-remote", "--exit-code", "origin", "refs/heads/main")
    if branch.split()[0] != commit:
        raise ValueError("Push the exact build commit to canonical main first.")
    return {
        "schemaVersion": 1, "gameSlug": "awaria", "platform": "windows",
        "version": VERSION, "repositoryUrl": remote, "sourceCommit": commit,
        "sourceTreeClean": True,
    }


def build_icon(path):
    from PIL import Image, ImageDraw

    icon = Image.new("RGBA", (64, 64), (22, 15, 30, 255))
    draw = ImageDraw.Draw(icon)
    draw.rectangle((6, 6, 57, 57), outline=(72, 250, 42, 255), width=3)
    draw.rectangle((18, 17, 45, 46), fill=(48, 34, 63, 255))
    for x, y in [(12, 25), (47, 25), (12, 35), (47, 35)]:
        draw.rectangle((x, y, x+4, y+3), fill=(150, 118, 166, 255))
    draw.polygon([(34, 13), (22, 34), (30, 34), (28, 51), (43, 27), (34, 27)],
                 fill=(72, 250, 42, 255))
    icon.save(path, sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])


def compile_launcher(stage):
    work = stage / "build"
    work.mkdir()
    for filename in ("AwariaInstaller.c", "Installer.rc", "Installer.manifest"):
        shutil.copyfile(WINDOWS / filename, work / filename)
    build_icon(work / "Awaria.ico")
    subprocess.run(["x86_64-w64-mingw32-windres", "Installer.rc", "-O", "coff", "-o", "Installer.o"],
                   cwd=work, check=True)
    binary = work / "AwariaInstaller.exe"
    subprocess.run([
        "x86_64-w64-mingw32-gcc", "-std=c11", "-municode", "-mwindows", "-O2",
        "-Wall", "-Wextra", "-Wno-unknown-pragmas", "-Wl,--no-insert-timestamp", "-s",
        "AwariaInstaller.c", "Installer.o", "-o", binary.name,
        "-lcomctl32", "-ldwmapi", "-lgdi32", "-lole32", "-lshell32", "-luuid",
    ], cwd=work, check=True)
    data = binary.read_bytes()
    pe_offset, = struct.unpack_from("<I", data, 0x3c)
    if data[:2] != b"MZ" or data[pe_offset:pe_offset+6] != b"PE\0\0\x64\x86":
        raise ValueError("The launcher is not a Windows x64 executable.")
    return data


def payload(renderer_path):
    game = load(ROOT / "source-manifest.json")
    config = load(ROOT / "translations/locales.json")
    build = load(ROOT / "installer/game-inputs.json")
    audit = load(ROOT / "review/font-audit.json")["source"]["stock"]
    renderer_review = load(ROOT / "review/all-screenshots.json")
    renderer_data = renderer_path.read_bytes()
    if digest(renderer_data) != renderer_review["rendererArchiveSha256"]:
        raise ValueError("Expected the verified 1.0 renderer archive from the screenshot delivery.")

    native = runpy.run_path(str(ROOT / "tools/localize.py"))
    package = {}
    language_files = {}
    locales = {}
    for locale in ("ru", *config):
        rows = load(ROOT / "translations" / f"{locale}.json")
        options = {} if locale == "ru" else native["locale_rules"](locale, config[locale]["chapter10"])
        files = native["validate_target"](game, rows, **options)
        if len(files) != 16:
            raise ValueError(f"Unexpected native file count for {locale}.")
        locales[locale] = {}
        language_files[f"{locale}/"] = ""
        language_files[f"{locale}/local/"] = ""
        for path, data in files.items():
            name = f"{locale}/{path}"
            package[f"languages/{name}"] = data
            language_files[name] = digest(data)
            locales[locale][Path(path).name] = digest(data)

    renderer_hashes = {}
    with ZipFile(BytesIO(renderer_data)) as renderer:
        manifest = json.loads(renderer.read("manifest.json"))
        for key, path in RENDERER_FILES.items():
            archive_path = "renderer/" + path
            data = renderer.read(archive_path)
            if digest(data) != manifest["fileSha256"][archive_path]:
                raise ValueError(f"Wrong renderer file: {path}")
            package[archive_path] = data
            renderer_hashes[key] = digest(data)
        for name in ("OFL-1.1.txt", "NOTICES.txt"):
            package[f"licenses/{name}"] = renderer.read(f"licenses/{name}")
    recognized_originals = {
        "en": {key: value["sha256"] for key, value in game["files"].items()},
        "pl": build["originalPolish"],
    }
    steam_renderer = build["steamRenderer"]
    if renderer_hashes["assets"] != steam_renderer["templateAssets"]:
        raise ValueError("Recheck the Steam sprite range against the new renderer asset.")
    spec = {
        "schemaVersion": 1, "game": "awaria", "uploadId": 12467562, "version": VERSION,
        "gameFiles": build["gameFiles"], "originals": recognized_originals,
        "stockRenderer": {"assets": audit["sharedassets0.assets"],
                          "tmp": audit["Managed/Unity.TextMeshPro.dll"]},
        "steamRenderer": steam_renderer,
        "renderer": renderer_hashes, "rendererFiles": RENDERER_FILES,
        "locales": locales, "languageFiles": language_files,
    }
    spec["revision"] = digest(json_bytes(spec))
    package["payload.json"] = json_bytes(spec)
    package["install.ps1"] = WINDOWS.joinpath("install.ps1").read_bytes()
    package["INSTALL.txt"] = ROOT.joinpath("installer/INSTALL.txt").read_bytes()
    return package


def build(output, renderer, test):
    metadata = None if test else provenance()
    output = output.resolve()
    output.mkdir(parents=True)
    files = payload(renderer)
    launcher = compile_launcher(output)
    files = {"Awaria Installer.exe": launcher, **files}
    if metadata:
        files["vnrevival-release.json"] = json_bytes(metadata)
    filename = output / f"Awaria-{VERSION}-Windows{'-test' if test else ''}.zip"
    with ZipFile(filename, "x") as archive:
        for name, data in files.items():
            item = ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            item.external_attr = 0o100644 << 16
            archive.writestr(item, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(filename) as archive:
        if archive.testzip() or archive.namelist() != list(files):
            raise ValueError("Installer archive integrity check failed.")
        if any(archive.read(name) != data for name, data in files.items()):
            raise ValueError("The installer ZIP does not restore the verified inputs.")
    size = filename.stat().st_size
    if size > 100_000_000:
        raise ValueError("Installer exceeded the 100 MB package budget.")
    print(f"{filename}: {size} bytes, SHA-256 {digest(filename.read_bytes())}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new output directory")
    parser.add_argument("--renderer", type=Path, required=True, help="verified Windows renderer archive")
    parser.add_argument("--test", action="store_true", help="build a local test ZIP without release provenance")
    args = parser.parse_args()
    build(args.output, args.renderer, args.test)
