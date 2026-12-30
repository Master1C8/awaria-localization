using System;
using System.Collections.Generic;
using System.IO;
using System.Runtime.CompilerServices;
using TMPro;
using UnityEngine;

namespace Awaria.ScriptLayout;

public static class LayoutAdapter
{
    private static readonly Lazy<ShapeMap> Map = new(() => new ShapeMap(
        typeof(LayoutAdapter).Assembly.GetManifestResourceStream("shape-map.bin")
        ?? throw new InvalidDataException("Missing Awaria shape map.")));
    private static readonly ConditionalWeakTable<TMP_Text, RtlMesh> Meshes = new();
    private static bool bidiUnavailable;

    public static float CharacterSpacing(float spacing, int glyph) =>
        spacing != 0 && glyph >= ShapeMap.Filler && glyph < 0xF900 && Map.Value.IsDisplayGlyph((uint)glyph) ? 0 : spacing;

    // Called on the unparsed TMP buffer. The replacement has the same UTF-16 length.
    public static string? Prepare(TMP_Text owner, uint[] source, int count)
    {
        bool complex = false;
        for (int i = 0; i < count; i++)
        {
            uint ch = source[i];
            if (ch <= 0xFFFF && ShapeMap.Script((char)ch) != 0) { complex = true; break; }
        }
        if (!complex || owner.isRightToLeftText || owner.GetComponentInParent<TMP_InputField>()?.textComponent == owner)
        {
            if (Meshes.TryGetValue(owner, out var existing)) existing.Logical = null;
            return null;
        }

        var logical = new char[count];
        for (int i = 0; i < count; i++) logical[i] = (char)source[i];
        var display = (char[])logical.Clone();
        if (!bidiUnavailable && Array.Exists(logical, ShapeMap.IsRtl))
        {
            try
            {
                Mirror(logical, display, owner.richText);
            }
            catch (DllNotFoundException error) { DisableBidi(error); }
            catch (EntryPointNotFoundException error) { DisableBidi(error); }
        }
        else if (Meshes.TryGetValue(owner, out var existing)) existing.Logical = null;
        Map.Value.Substitute(logical, display, owner.richText);
        if (!bidiUnavailable && Array.Exists(logical, ShapeMap.IsRtl))
        {
            var mesh = Meshes.GetValue(owner, text => new RtlMesh(text));
            mesh.Logical = logical;
            mesh.Display = display;
        }
        return new string(display);
    }

    private static void Mirror(char[] logical, char[] display, bool richText)
    {
        var positions = new List<int>(logical.Length);
        var visible = new List<char>(logical.Length);
        for (int i = 0; i < logical.Length;)
        {
            int tagEnd = ShapeMap.TagEnd(logical, i, richText);
            if (tagEnd != i) { i = tagEnd; continue; }
            positions.Add(i);
            visible.Add(logical[i++]);
        }
        Bidi.Mirror(visible.ToArray(), (index, glyph) => display[positions[index]] = glyph);
    }

    private static void DisableBidi(Exception error)
    {
        bidiUnavailable = true;
        Debug.LogError("Awaria RTL requires the Windows ICU library: " + error.Message);
    }

    private sealed class RtlMesh
    {
        private readonly TMP_Text owner;
        internal char[]? Logical { get; set; }
        internal char[]? Display { get; set; }

        internal RtlMesh(TMP_Text owner)
        {
            this.owner = owner;
            owner.OnPreRenderText += Arrange;
        }

        private void Arrange(TMP_TextInfo info)
        {
            var source = Logical;
            var prepared = Display;
            if (source == null || prepared == null || bidiUnavailable ||
                owner.isRightToLeftText || info.characterCount == 0) return;
            var logical = new char[info.characterCount];
            for (int i = 0; i < logical.Length; i++)
            {
                var element = info.characterInfo[i];
                logical[i] = (uint)element.index < (uint)source.Length &&
                             prepared[element.index] == element.character
                    ? source[element.index] : element.character;
            }
            Bidi.Paragraphs(logical, (start, end, paragraph) =>
            {
                for (int i = 0; i < info.lineCount; i++)
                {
                    var line = info.lineInfo[i];
                    int first = Math.Max(start, line.firstCharacterIndex);
                    int last = Math.Min(end, line.lastCharacterIndex + 1);
                    while (last > first && char.IsWhiteSpace(logical[last - 1])) last--;
                    if (last > first)
                        Position(info, first, last, Bidi.VisualLine(paragraph, first - start, last - start));
                }
            });
        }

        private void Position(TMP_TextInfo info, int first, int last, int[] order)
        {
            var chars = info.characterInfo;
            var advances = new float[last - first];
            float width = 0;
            for (int i = first; i < last; i++)
            {
                float edge = i + 1 < last ? chars[i + 1].origin : chars[i].xAdvance;
                float advance = edge - chars[i].origin;
                advances[i - first] = advance;
                width += advance;
            }
            float cursor = chars[first].origin;
            bool dropdownCaption = owner.GetComponentInParent<TMP_Dropdown>()?.captionText == owner;
            if (owner.horizontalAlignment == HorizontalAlignmentOptions.Left && !dropdownCaption)
                // Some native menu fields extend beyond their rectangles. Preserve their
                // original left edge if right-aligning would move text off that edge.
                cursor = Mathf.Max(cursor, owner.rectTransform.rect.xMax - owner.margin.z - width);
            foreach (int index in order)
            {
                ref var ch = ref chars[first + index];
                float dx = cursor - ch.origin;
                cursor += advances[index];
                ch.origin += dx;
                ch.xAdvance += dx;
                if (!ch.isVisible || dx == 0) continue;
                var delta = new Vector3(dx, 0, 0);
                var vertices = info.meshInfo[ch.materialReferenceIndex].vertices;
                for (int corner = 0; corner < 4; corner++) vertices[ch.vertexIndex + corner] += delta;
                ch.bottomLeft += delta;
                ch.topLeft += delta;
                ch.topRight += delta;
                ch.bottomRight += delta;
                ch.vertex_BL.position += delta;
                ch.vertex_TL.position += delta;
                ch.vertex_TR.position += delta;
                ch.vertex_BR.position += delta;
            }
        }
    }
}
