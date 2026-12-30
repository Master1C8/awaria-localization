#!/usr/bin/env python3
"""Check the shipped TMP atlases against the reviewed Awaria 1.0 Windows ZIPs."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from io import BytesIO
import json
from math import isfinite
from pathlib import Path
import runpy
import unicodedata
from zipfile import ZipFile

from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTCollection, TTFont
from PIL import Image
import UnityPy
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator


ROOT = Path(__file__).resolve().parents[1]
VERSION = "2020.3.48f1"
CONTROL_ROWS = {"m.json:31", "m.json:32"}
STOCK_UPLOAD = 12467562


def load_json(path):
    return json.loads(path.read_bytes())


def codepoint(character):
    return f"U+{ord(character):04X}"


def check_pins(directory, pins):
    for name, expected in pins.items():
        if sha256((directory / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Stock input mismatch: {name}")


def reference(owner, pointer):
    file_id, path_id = pointer["m_FileID"], pointer["m_PathID"]
    if not path_id:
        return None
    asset = Path(owner.externals[file_id - 1].path).name if file_id else owner.name
    return asset, path_id


def atlas_image(texture, stock):
    if int(texture.m_TextureFormat) != 1:
        raise ValueError(f"Unexpected format for {texture.m_Name}. Expected Alpha8.")
    stream = texture.m_StreamData
    data = bytes(texture.image_data)
    if stream.size:
        with (stock / Path(stream.path).name).open("rb") as handle:
            handle.seek(stream.offset)
            data = handle.read(stream.size)
    if len(data) != texture.m_Width * texture.m_Height:
        raise ValueError(f"Atlas length mismatch: {texture.m_Name}")
    # Serialized rows and TMP's rectangles both start at the lower edge.
    return Image.frombytes("L", (texture.m_Width, texture.m_Height), data)


def static_glyphs(asset, objects, stock):
    owner, fields = asset
    glyphs = {entry["m_Index"]:entry for entry in fields["m_GlyphTable"]}
    characters = fields["m_CharacterTable"]
    if len(glyphs) != len(fields["m_GlyphTable"]) or len({c["m_Unicode"] for c in characters}) != len(characters):
        raise ValueError(f"Duplicate character or glyph in {fields['m_Name']}")
    if not characters:
        return set(), {}
    atlases = [atlas_image(objects[reference(owner, pointer)].read(), stock)
               for pointer in fields["m_AtlasTextures"]]
    usable, defects = set(), {}
    for entry in characters:
        char = chr(entry["m_Unicode"])
        if unicodedata.category(char) in ("Cc", "Cf"):
            continue
        glyph = glyphs[entry["m_GlyphIndex"]]
        metrics = glyph["m_Metrics"]
        rect = glyph["m_GlyphRect"]
        x, y, w, h = (rect[f"m_{key}"] for key in ("X","Y","Width","Height"))
        atlas = atlases[glyph["m_AtlasIndex"]]
        if char.isspace():
            valid = isfinite(metrics["m_HorizontalAdvance"]) and metrics["m_HorizontalAdvance"] > 0
        else:
            valid = (w > 0 and h > 0 and 0 <= x < x+w <= atlas.width and 0 <= y < y+h <= atlas.height
                     and all(isfinite(value) for value in metrics.values())
                     and atlas.crop((x,y,x+w,y+h)).getextrema()[1] >= 128)
        if valid:
            usable.add(char)
        else:
            defects[codepoint(char)] = "invalid-space-advance-or-empty-glyph-atlas-region"
    return usable, defects


def dynamic_glyphs(asset, objects, required):
    owner, fields = asset
    pointer = reference(owner, fields["m_SourceFontFile"])
    if fields["m_AtlasPopulationMode"] != 1 or pointer is None:
        raise ValueError(f"Unexpected dynamic source: {fields['m_Name']}")
    original = objects[pointer].read_typetree()
    data = bytes(original["m_FontData"])
    selected = None
    if data.startswith(b"ttcf"):
        with TTCollection(BytesIO(data),lazy=True) as collection:
            indices = [index for index,face in enumerate(collection.fonts)
                       if face["name"].getBestFamilyName() in original["m_FontNames"]]
            if len(indices) != 1:
                raise ValueError(f"Ambiguous face in {fields['m_Name']}: {original['m_FontNames']}")
            selected = indices[0]
    with TTFont(BytesIO(data),fontNumber=selected if selected is not None else -1) as font:
        cmap = font.getBestCmap()
        outlines = font.getGlyphSet()
        usable = set()
        for char in required:
            name = cmap.get(ord(char))
            if not name or name == ".notdef":
                continue
            if char.isspace():
                valid = outlines[name].width > 0
            else:
                pen = BoundsPen(outlines)
                outlines[name].draw(pen)
                valid = pen.bounds is not None
            if valid:
                usable.add(char)
        return usable, {"family":font["name"].getBestFamilyName(), "face":font["name"].getDebugName(6), "faceIndex":selected,
                        "cmapEntries":len(cmap), "sourceSha256":sha256(data).hexdigest()}


def corpus(archive_path, review):
    if sha256(archive_path.read_bytes()).hexdigest() != review["groupArchiveSha256"]:
        raise ValueError("Expected the reviewed archive.")
    native = runpy.run_path(str(ROOT / "tools/localize.py"))
    inventory = load_json(ROOT / "source-manifest.json")
    locales = load_json(ROOT / "translations/locales.json")
    output = {}
    with ZipFile(archive_path) as outer:
        for locale, receipt in review["locales"].items():
            data = outer.read(receipt["package"])
            if sha256(data).hexdigest() != receipt["packageSha256"]:
                raise ValueError(f"Reviewed package hash mismatch: {locale}")
            rules = {} if locale == "ru" else native["locale_rules"](locale,locales[locale]["chapter10"])
            with ZipFile(BytesIO(data)) as inner:
                # A reviewed archive must remain reproducible after editable translations change.
                rows = {}
                for name, spec in inventory["files"].items():
                    text = inner.read(f"local/{name}").decode("utf-16")
                    if spec["terminalNewline"]:
                        text = text.removesuffix("\r\n")
                    rows[name] = text.split("\r\n")
                source_bytes = (json.dumps(rows, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
                if sha256(source_bytes).hexdigest() != receipt["translationSha256"]:
                    raise ValueError(f"Reviewed locale hash mismatch: {locale}")
                expected = native["validate_target"](inventory,rows,**rules)
                if any(inner.read(path) != contents for path,contents in expected.items()):
                    raise ValueError(f"Packaged text differs from the reviewed target: {locale}")
            output[locale] = {f"{name}:{i}":row for name, lines in rows.items()
                              for i,row in enumerate(lines,1) if f"{name}:{i}" not in CONTROL_ROWS}
    return output


def inspect_assets(scene_dir, stock):
    levels = [scene_dir / f"level{index}" for index in range(14)]
    env = UnityPy.load(*(str(path) for path in (
        scene_dir / "globalgamemanagers.assets", stock / "resources.assets", stock / "sharedassets0.assets", *levels
    )))
    generator = TypeTreeGenerator(VERSION, "AssetStudio")
    generator.load_local_dll_folder(str(stock / "Managed"))
    env.typetree_generator = generator
    objects = {(obj.assets_file.name,obj.path_id):obj for obj in env.objects}
    scripts = {obj.path_id:str(obj.read().m_ClassName) for obj in env.objects if obj.type.name == "MonoScript"}
    fonts, settings, bindings = {}, [], Counter()
    for key, obj in objects.items():
        if obj.type.name != "MonoBehaviour":
            continue
        header = obj.parse_monobehaviour_head()
        script = header.m_Script
        if not script or not script.m_FileID:
            continue
        owner = obj.assets_file
        dependency = Path(owner.externals[script.m_FileID-1].path).name
        if dependency != "globalgamemanagers.assets":
            continue
        kind = scripts.get(script.m_PathID)
        if kind not in ("TMP_FontAsset", "TMP_Settings", "TextMeshProUGUI", "TextMeshPro"):
            continue
        if owner.unity_version != VERSION:
            raise ValueError(f"Wrong Unity build for {owner.name}")
        fields = obj.read_typetree()
        if kind == "TMP_FontAsset":
            fonts[key] = owner, fields
        elif kind == "TMP_Settings":
            settings.append((owner, fields))
        else:
            font_key = reference(owner, fields["m_fontAsset"])
            if font_key is None:
                raise ValueError(f"Unexpected null font binding: {key}")
            bindings[(font_key, fields["m_isRightToLeft"])] += 1
    (owner, fields), = settings
    default = reference(owner, fields["m_defaultFontAsset"])
    global_fallback = [reference(owner, ptr) for ptr in fields["m_fallbackFontAssets"] if ptr["m_PathID"]]
    return objects, fonts, (default, global_fallback), bindings


def chain(root, fonts, visited):
    if root in visited:
        return
    visited.add(root)
    yield root
    owner, fields = fonts[root]
    for ptr in fields["m_FallbackFontAssetTable"]:
        if ptr["m_PathID"]:
            yield from chain(reference(owner, ptr), fonts, visited)


def analyze(scene_dir, stock, archive_path, pins_path):
    pins = load_json(pins_path)
    pins = pins.get("source", pins)
    if pins["uploadId"] != STOCK_UPLOAD:
        raise ValueError("Wrong itch.io upload for Awaria 1.0")
    check_pins(scene_dir, pins["scenes"])
    check_pins(stock, pins["stock"])
    review = load_json(ROOT / "review/independent.json")
    text = corpus(archive_path, review)
    all_chars = set().union(*(set("".join(rows.values())) for rows in text.values()))
    printable = {char for char in all_chars if unicodedata.category(char) not in ("Cc","Cf")}
    objects, fonts, (default, global_fallback), bindings = inspect_assets(scene_dir, stock)
    coverage, descriptions = {}, {}
    starting_fonts = sorted({key for key,_ in bindings})
    reachable = set()
    for root in [default,*global_fallback,*starting_fonts]:
        reachable.update(chain(root,fonts,reachable.copy()))
    for font in sorted(reachable):
        owner, fields = fonts[font]
        static, defects = static_glyphs(fonts[font], objects, stock)
        dynamic, source = (dynamic_glyphs(fonts[font],objects,printable)
                           if fields["m_AtlasPopulationMode"] else (set(),None))
        coverage[font] = static,dynamic
        descriptions[fields["m_Name"]] = {
            "file":owner.name,"pathId":font[1],"usableAtlasGlyphs":len(static),"atlasDefects":defects,
            "atlasSize":[fields["m_AtlasWidth"],fields["m_AtlasHeight"]],"sourceFace":source,
            "usableDynamicGlyphsInCorpus":len(dynamic),"multiAtlas":bool(fields["m_IsMultiAtlasTexturesEnabled"]),
            "fallbacks":[fonts[key][1]["m_Name"] for key in list(chain(font,fonts,set()))[1:]],
        }
    locale_results = {}
    for locale,rows in text.items():
        occurrences = defaultdict(list)
        for row_id,row in rows.items():
            for char in set(row):
                occurrences[char].append(row_id)
        controls = {codepoint(char):occurrences[char] for char in sorted(occurrences.keys() - printable)}
        roles = {}
        required = occurrences.keys() & printable
        for start in starting_fonts:
            visited = set()
            steps = [key for root in (start,*global_fallback,default) for key in chain(root,fonts,visited)]
            providers = {}
            counts = Counter()
            for key in steps:
                for kind, available in zip(("atlas","dynamic"),coverage[key]):
                    for char in (required & available) - providers.keys():
                        providers[char] = key
                        counts[(fonts[key][1]["m_Name"],kind)] += 1
            roles[fonts[start][1]["m_Name"]] = {
                "missing":{codepoint(ch):{"character":ch,"rows":occurrences[ch]} for ch in sorted(required - providers.keys())},
                "providers":[{"font":name,"kind":kind,"characters":count} for (name,kind),count in sorted(counts.items())],
            }
        locale_results[locale] = {"characters":len(required),"roles":roles,"formatControls":controls}
    return {"uploadId":STOCK_UPLOAD,"unityVersion":VERSION,"reviewedArchiveSha256":review["groupArchiveSha256"],
            "defaultFont":fonts[default][1]["m_Name"],"globalFallbacks":[fonts[key][1]["m_Name"] for key in global_fallback],
            "bindings":[{"font":fonts[key][1]["m_Name"],"rtl":rtl,"components":count}
                        for (key,rtl),count in sorted(bindings.items())],
            "fonts":descriptions,"locales":locale_results,"runtime":"not-run"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene_dir", type=Path)
    parser.add_argument("stock", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("pins", type=Path)
    args = parser.parse_args()
    print(json.dumps(analyze(args.scene_dir,args.stock,args.archive,args.pins),ensure_ascii=False,indent=2))


if __name__ == "__main__":
    main()
