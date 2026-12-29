#!/usr/bin/env python3
"""Build shaped TrueType fallbacks and a logical-to-display map for Awaria."""

import argparse
from collections import defaultdict
from copy import copy
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import struct
import sys
import unicodedata

from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTCollection, TTFont
from fontTools.varLib.instancer import instantiateVariableFont
import uharfbuzz as hb
import UnityPy
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audit_fonts import ROOT, VERSION, check_pins, corpus, load_json

ASSET = "sharedassets0.assets"
DEFAULT = 880
TEMPLATE = 876
STOCK_FACES = {"Arab": 511, "Hebr": 509}
DEVANAGARI = ROOT / "tools/script_rendering/fonts/NotoSansDevanagari-Regular.ttf"
DEVANAGARI_SHA = "4e3c66638958c3e2ab5d37f47a8deb89fffeb7be9985c665a519bbc7ba762313"
LOCALES = {"ar": "Arab", "fa": "Arab", "he": "Hebr", "hi": "Deva"}
RANGES = {"Arab": (0x0600, 0x08FF), "Hebr": (0x0590, 0x05FF), "Deva": (0x0900, 0x097F)}
FILLER = 0xE200
JOINERS = {"\u200c", "\u200d"}
WITNESSES = {
    "ar": "السَّلَامُ عليكم (Awaria 12/34) ٢٠٢٦، تجربة.",
    "fa": "فارسی می‌روم (Awaria 12/34) ۲۰۲۶، آزمایش.",
    "he": "שָׁלוֹם (Awaria 12/34) מִסְפָּר.",
    "hi": "हिन्दी में शक्ति, प्रार्थना, दृष्टि और क्षितिज।",
}


def digest(data):
    return sha256(data).hexdigest()


def pointer(path_id):
    return {"m_FileID": 0, "m_PathID": path_id}


def script_for(char):
    if unicodedata.category(char)[0] not in "LM":
        return None
    return next((name for name, bounds in RANGES.items() if bounds[0] <= ord(char) <= bounds[1]), None)


def script_runs(text):
    for span in re.split(r"</?[a-zA-Z][^<>\r\n]*>|[\r\n]", text):
        start = 0
        while start < len(span):
            script = script_for(span[start])
            if script is None:
                start += 1
                continue
            end = start + 1
            while end < len(span) and (script_for(span[end]) == script or span[end] in JOINERS):
                end += 1
            yield script, span[start:end]
            start = end


def assets(path, scripts, managed):
    env = UnityPy.load(str(path), str(scripts))
    generator = TypeTreeGenerator(VERSION, "AssetStudio")
    generator.load_local_dll_folder(str(managed))
    env.typetree_generator = generator
    asset = next(file for file in env.files.values() if file.name == ASSET)
    if asset.unity_version != VERSION:
        raise ValueError("Unexpected Unity version")
    return env, asset


def stock_font_bytes(asset, path_id):
    return bytes(asset.objects[path_id].read_typetree()["m_FontData"])


def occupied_pua(font):
    return {point for table in font["cmap"].tables if table.isUnicode()
            for point in table.cmap if FILLER <= point < 0xF900}


def available_slots(asset):
    occupied = set()
    for reader in asset.objects.values():
        if reader.type.name != "Font":
            continue
        data = stock_font_bytes(asset, reader.path_id)
        if not data:
            continue
        if data.startswith(b"ttcf"):
            with TTCollection(BytesIO(data), lazy=True) as fonts:
                for font in fonts.fonts:
                    occupied.update(occupied_pua(font))
        else:
            with TTFont(BytesIO(data), lazy=True) as font:
                occupied.update(occupied_pua(font))
    with TTFont(DEVANAGARI,lazy=True) as font:
        occupied.update(occupied_pua(font))
    for path_id in range(873,881):
        fields = asset.objects[path_id].read_typetree()
        occupied.update(entry["m_Unicode"] for entry in fields["m_CharacterTable"])
    if FILLER in occupied:
        raise ValueError("The zero-advance filler conflicts with a stock font")
    return iter(code for code in range(FILLER + 1, 0xF900) if code not in occupied)


def shaped_clusters(font, glyph_names, script, language, word):
    buffer = hb.Buffer()
    buffer.add_codepoints([ord(char) for char in word])
    buffer.script = script
    buffer.language = language
    buffer.direction = "ltr" if script == "Deva" else "rtl"
    hb.shape(font, buffer)
    grouped = defaultdict(list)
    for info, position in zip(buffer.glyph_infos, buffer.glyph_positions, strict=True):
        if info.codepoint == 0:
            raise ValueError(f"Missing {script} glyph for U+{ord(word[info.cluster]):04X}: {word!r}")
        grouped[info.cluster].append((glyph_names[info.codepoint], position.x_advance,
                                      position.x_offset, position.y_offset))
    if not grouped or min(grouped) != 0:
        raise ValueError(f"Invalid HarfBuzz cluster sequence: {word!r}")
    return sorted(grouped.items())


def draw_cluster(face, outlines, name, glyphs):
    pen = TTGlyphPen(outlines)
    advance = 0
    for glyph, dx, x, y in glyphs:
        outlines[glyph].draw(TransformPen(pen, (1, 0, 0, 1, advance + x, y)))
        advance += dx
    result = pen.glyph()
    result.recalcBounds(face["glyf"])
    face["glyf"][name] = result
    face["hmtx"][name] = advance, getattr(result, "xMin", 0)
    return advance, result.numberOfContours != 0


def compile_face(original, script, words, slots):
    face = TTFont(BytesIO(original), recalcTimestamp=False)
    if "fvar" in face:
        face = instantiateVariableFont(face, {axis.axisTag: axis.defaultValue for axis in face["fvar"].axes})
    static = BytesIO()
    face.save(static)
    font = hb.Font(hb.Face(static.getvalue()))
    names = face.getGlyphOrder().copy()
    outlines = face.getGlyphSet()
    family = f"Awaria {script} Display"
    new_glyphs, metrics, shapes, words_out = {}, {}, {}, {}
    for word, languages in sorted(words.items()):
        expected = None
        for language in sorted(languages):
            shaped = shaped_clusters(font, names, script, language, word)
            if expected is not None and expected != shaped:
                raise ValueError(f"Same logical run requires different {script} glyphs in two locales: {word!r}")
            expected = shaped
        clusters = []
        for offset, instructions in expected:
            shape = tuple(instructions)
            if shape not in shapes:
                code = next(slots)
                name = f"awaria{code:X}"
                advance, visible = draw_cluster(face, outlines, name, shape)
                if advance < 0:
                    raise ValueError("A generated cluster has negative advance")
                new_glyphs[code] = name
                metrics[code] = advance, visible
                shapes[shape] = code
            clusters.append((offset, shapes[shape]))
        words_out[word] = clusters
    if script == "Deva":
        name = "awariaFiller"
        metrics[FILLER] = draw_cluster(face, outlines, name, ())
        new_glyphs[FILLER] = name
    face.setGlyphOrder(names + list(new_glyphs.values()))
    cmaps = [table.cmap for table in face["cmap"].tables if table.isUnicode() and table.format in (4, 12)]
    if any(new_glyphs.keys() & cmap.keys() for cmap in cmaps):
        raise ValueError(f"Generated {script} glyphs overlap the original cmap")
    for cmap in cmaps:
        cmap.update(new_glyphs)
    labels = {1: family, 2: "Regular", 3: family + " 1.0", 4: family + " Regular",
              6: family.replace(" ", "") + "-Regular", 16: family, 17: "Regular"}
    for entry in face["name"].names:
        if entry.nameID in labels:
            entry.string = labels[entry.nameID].encode(entry.getEncoding())
    output = BytesIO()
    face.save(output)
    data = output.getvalue()
    with TTFont(BytesIO(data)) as reopened:
        for code, name in new_glyphs.items():
            if (reopened.getBestCmap().get(code) != name or reopened["hmtx"][name][0] != metrics[code][0]
                    or (reopened["glyf"][name].numberOfContours != 0) != metrics[code][1]):
                raise ValueError(f"Generated font failed glyph read-back: U+{code:04X}")
        native = set(reopened.getBestCmap())
    return data, words_out, sorted(new_glyphs), native


def tmp_hash(name):
    value = 0
    for char in name:
        value = ((33 * value) ^ ord(char)) & 0xFFFFFFFF
    return struct.unpack("<i",struct.pack("<I",value))[0]


def clone_font(asset, data):
    tmp = asset.objects[TEMPLATE].read_typetree()
    ids = {"font": tmp["m_SourceFontFile"]["m_PathID"], "atlas": tmp["m_AtlasTextures"][0]["m_PathID"],
           "material": tmp["material"]["m_PathID"], "tmp": TEMPLATE}
    new_ids = dict(zip(ids,range(max(asset.objects)+1,max(asset.objects)+1+len(ids)),strict=True))
    trees = {kind: asset.objects[index].read_typetree() for kind,index in ids.items()}
    with TTFont(BytesIO(data)) as face:
        family = face["name"].getBestFamilyName()
        hhea, os2 = face["hhea"], face["OS/2"]
        units = face["head"].unitsPerEm
        face_info = tmp["m_FaceInfo"]
        scale = face_info["m_PointSize"] / units
        face_info.update(m_FamilyName=family, m_StyleName="Regular", m_UnitsPerEM=units,
                         m_AscentLine=hhea.ascent*scale, m_DescentLine=hhea.descent*scale,
                         m_LineHeight=(hhea.ascent-hhea.descent+hhea.lineGap)*scale,
                         m_UnderlineOffset=face["post"].underlinePosition*scale,
                         m_UnderlineThickness=face["post"].underlineThickness*scale,
                         m_TabWidth=face["hmtx"][face.getBestCmap()[32]][0]*scale)
        if hasattr(os2, "sCapHeight"):
            face_info["m_CapLine"] = os2.sCapHeight*scale
        if hasattr(os2, "sxHeight"):
            face_info["m_MeanLine"] = os2.sxHeight*scale
    trees["font"].update(m_Name=family, m_FontData=list(data), m_FontNames=[family])
    trees["atlas"]["m_Name"] = family + " Atlas"
    material = trees["material"]
    name = family + " SDF"
    material["m_Name"] = name + " Atlas Material"
    main_texture = next(value for key,value in material["m_SavedProperties"]["m_TexEnvs"] if key == "_MainTex")
    main_texture["m_Texture"] = pointer(new_ids["atlas"])
    tmp.update(m_Name=name, m_SourceFontFile=pointer(new_ids["font"]), m_SourceFontFileGUID="",
               material=pointer(new_ids["material"]), m_AtlasTextures=[pointer(new_ids["atlas"])],
               hashCode=tmp_hash(name), materialHashCode=tmp_hash(material["m_Name"]),
               m_CharacterTable=[], m_GlyphTable=[], m_FallbackFontAssetTable=[])
    tmp["m_CreationSettings"]["sourceFontFileGUID"] = ""
    for values in tmp["m_FontFeatureTable"].values():
        values.clear()
    trees["tmp"] = tmp
    for kind,index in ids.items():
        clone = copy(asset.objects[index])
        clone.path_id = new_ids[kind]
        clone.save_typetree(trees[kind])
        asset.objects[new_ids[kind]] = clone
    return new_ids


def build(stock, scenes, archive_path, output):
    pins = load_json(ROOT / "review/font-audit.json")["source"]
    check_pins(stock,pins["stock"])
    check_pins(scenes,{"globalgamemanagers.assets":pins["scenes"]["globalgamemanagers.assets"]})
    reviewed = load_json(ROOT / "review/independent.json")
    texts = corpus(archive_path, reviewed)
    env, asset = assets(stock / ASSET, scenes / "globalgamemanagers.assets", stock / "Managed")
    sources = {script:stock_font_bytes(asset,index) for script,index in STOCK_FACES.items()}
    sources["Deva"] = DEVANAGARI.read_bytes()
    if digest(sources["Deva"]) != DEVANAGARI_SHA:
        raise ValueError("Unexpected Noto Sans Devanagari input")
    words = defaultdict(lambda:defaultdict(set))
    rows = {}
    for locale,script in LOCALES.items():
        rows[locale] = sum(bool(row) for row in texts[locale].values())
        for row in [*texts[locale].values(),WITNESSES[locale]]:
            for run_script, word in script_runs(row):
                if run_script != script:
                    raise ValueError(f"Unexpected script run in {locale}: {word!r}")
                words[script][word].add(locale)

    slots = available_slots(asset)
    before = {index:digest(reader.get_raw_data()) for index,reader in asset.objects.items()}
    map_out, report = {}, {}
    new_fallbacks = []
    output.mkdir()
    for script,source in sources.items():
        data, mapping, glyphs, nominal = compile_face(source,script,words[script],slots)
        if script == "Deva":
            missing = set(range(0x0900,0x0980)) - nominal
            required = {ord(char) for row in texts["hi"].values() for char in row}
            if required & missing:
                raise ValueError(f"Hindi nominal character coverage missing: {sorted(required & missing)}")
        map_out.update(mapping)
        ids = clone_font(asset,data)
        new_fallbacks.append(pointer(ids["tmp"]))
        report[script] = {"sourceSha256":digest(source),"generatedFontSha256":digest(data),
                          "objectIds":ids,"glyphs":glyphs,"runs":len(mapping)}
    default = asset.objects[DEFAULT].read_typetree()
    default["m_FallbackFontAssetTable"].extend(new_fallbacks)
    asset.objects[DEFAULT].save_typetree(default)
    target = output / ASSET
    target.write_bytes(asset.save())
    _, reloaded = assets(target,scenes/"globalgamemanagers.assets",stock/"Managed")
    for index,old in before.items():
        if index!=DEFAULT and digest(reloaded.objects[index].get_raw_data())!=old:
            raise ValueError(f"Font patch altered original Unity object {index}")
    if reloaded.objects[DEFAULT].read_typetree()!=default:
        raise ValueError("Rebuilt default fallback chain differs")
    header = reloaded.objects[TEMPLATE].parse_monobehaviour_head().m_Script
    for script,entry in report.items():
        ids=entry["objectIds"]
        reader=reloaded.objects[ids["tmp"]]
        saved=reader.read_typetree()
        script_ref=reader.parse_monobehaviour_head().m_Script
        material=reloaded.objects[ids["material"]].read_typetree()
        texture=next(value for key,value in material["m_SavedProperties"]["m_TexEnvs"] if key=="_MainTex")
        if (digest(stock_font_bytes(reloaded,ids["font"]))!=entry["generatedFontSha256"]
                or saved["m_SourceFontFile"]!=pointer(ids["font"])
                or saved["m_AtlasTextures"]!=[pointer(ids["atlas"])]
                or saved["material"]!=pointer(ids["material"])
                or texture["m_Texture"]!=pointer(ids["atlas"])
                or (script_ref.m_FileID,script_ref.m_PathID)!=(header.m_FileID,header.m_PathID)
                or saved["m_AtlasPopulationMode"]!=1
                or not saved["m_IsMultiAtlasTexturesEnabled"]):
            raise ValueError(f"Rebuilt {script} font object differs")
    with (output/"shape-map.bin").open("xb") as stream:
        stream.write(struct.pack("<4sHI",b"AWS1",FILLER,len(map_out)))
        for word,clusters in sorted(map_out.items()):
            stream.write(struct.pack("<HH",len(word),len(clusters)))
            stream.write(word.encode("utf-16-le"))
            for offset,code in clusters:
                stream.write(struct.pack("<HH",offset,code))
    result={"languages":rows,"fonts":report,"preservedUnityObjects":len(before)-1,
            "stockAssetSha256":pins["stock"][ASSET],"assetSha256":digest(target.read_bytes()),
            "shapeMapSha256":digest((output/"shape-map.bin").read_bytes()),
            "localeArchiveSha256":reviewed["groupArchiveSha256"]}
    (output/"font-build.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("stock","scenes","archive","output"):
        parser.add_argument(argument,type=Path)
    args=parser.parse_args()
    build(args.stock,args.scenes,args.archive,args.output)
