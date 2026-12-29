using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;

namespace Awaria.ScriptLayout;

internal sealed class ShapeMap
{
    internal const char Filler = '\uE200';
    private readonly Dictionary<string, (int Offset, char Glyph)[]> runs;
    private readonly HashSet<uint> glyphs = new() { Filler };

    internal ShapeMap(Stream stream)
    {
        using var reader = new BinaryReader(stream);
        if (reader.ReadUInt32() != 0x31535741 || reader.ReadUInt16() != Filler)
            throw new InvalidDataException("Unexpected Awaria shape map signature.");
        int count = reader.ReadInt32();
        if (count < 1 || count > 100000) throw new InvalidDataException("Invalid shape map size.");
        runs = new(count, StringComparer.Ordinal);
        for (int i = 0; i < count; i++)
        {
            int length = reader.ReadUInt16();
            int clusters = reader.ReadUInt16();
            var word = new char[length];
            for (int j = 0; j < length; j++) word[j] = (char)reader.ReadUInt16();
            var mapping = new (int Offset, char Glyph)[clusters];
            int previous = -1;
            for (int j = 0; j < clusters; j++)
            {
                int offset = reader.ReadUInt16();
                char glyph = (char)reader.ReadUInt16();
                if (offset <= previous || offset >= length || glyph <= Filler || glyph >= '\uF900')
                    throw new InvalidDataException("Invalid Awaria cluster in shape map.");
                mapping[j] = (offset, glyph);
                previous = offset;
                glyphs.Add(glyph);
            }
            if (clusters == 0 || mapping[0].Offset != 0)
                throw new InvalidDataException("AWARIA cluster does not start at its logical word boundary.");
            runs.Add(new string(word), mapping);
        }
        if (stream.Position != stream.Length) throw new InvalidDataException("Unexpected Awaria shape map tail.");
    }

    internal bool IsDisplayGlyph(uint glyph) => glyphs.Contains(glyph);

    internal static int Script(char ch)
    {
        if (ch < '\u0590' || ch > '\u097F') return 0;
        switch (char.GetUnicodeCategory(ch))
        {
            case UnicodeCategory.UppercaseLetter:
            case UnicodeCategory.LowercaseLetter:
            case UnicodeCategory.TitlecaseLetter:
            case UnicodeCategory.ModifierLetter:
            case UnicodeCategory.OtherLetter:
            case UnicodeCategory.NonSpacingMark:
            case UnicodeCategory.SpacingCombiningMark:
            case UnicodeCategory.EnclosingMark:
                if (ch <= '\u05FF') return 1;
                if (ch <= '\u08FF') return 2;
                return 3;
            default:
                return 0;
        }
    }

    internal static bool IsRtl(char ch) => ch >= '\u0590' && ch <= '\u08FF' && Script(ch) != 0;

    internal static int TagEnd(char[] text, int start, bool richText)
    {
        if (!richText || text[start] != '<' || start + 1 >= text.Length) return start;
        char next = text[start + 1];
        if (next != '/' && next != '#' && !char.IsLetter(next)) return start;
        for (int i = start + 1; i < text.Length && text[i] != '<' && text[i] != '\n'; i++)
            if (text[i] == '>') return i + 1;
        return start;
    }

    internal int Substitute(char[] logical, char[] display, bool richText)
    {
        int unknown = 0;
        for (int start = 0; start < logical.Length;)
        {
            int tag = TagEnd(logical, start, richText);
            if (tag != start) { start = tag; continue; }
            int script = Script(logical[start]);
            if (script == 0) { start++; continue; }
            int end = start + 1;
            while (end < logical.Length &&
                   (Script(logical[end]) == script || logical[end] == '\u200C' || logical[end] == '\u200D'))
                end++;
            if (runs.TryGetValue(new string(logical, start, end - start), out var clusters))
            {
                for (int i = start; i < end; i++) display[i] = Filler;
                foreach (var cluster in clusters) display[start + cluster.Offset] = cluster.Glyph;
            }
            else unknown++;
            start = end;
        }
        return unknown;
    }
}
