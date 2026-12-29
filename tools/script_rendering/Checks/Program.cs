using Awaria.ScriptLayout;
using System.Security.Cryptography;
using System.Text.Json;

static void Check(bool condition, string description)
{
    if (!condition) throw new InvalidDataException(description);
}

if (args.Length != 2) throw new ArgumentException("Expected the shape map and translations directory.");
byte[] mapBytes = File.ReadAllBytes(args[0]);
var map = new ShapeMap(new MemoryStream(mapBytes));
var statistics = new Dictionary<string, object>();
foreach (string locale in new[] { "ar", "fa", "he", "hi" })
{
    byte[] source = File.ReadAllBytes(Path.Combine(args[1], locale + ".json"));
    using var pack = JsonDocument.Parse(source);
    int checkedRows = 0, shapedRows = 0, bidiRows = 0, mixedDirections = 0, wrappedLines = 0;
    foreach (var file in pack.RootElement.EnumerateObject())
    foreach (var row in file.Value.EnumerateArray())
    {
        checkedRows++;
        var logical = row.GetString()!.ToCharArray();
        var prepared = (char[])logical.Clone();
        Check(map.Substitute(logical, prepared, true) == 0, $"{locale}/{file.Name} row {checkedRows}: unmapped script");
        if (!logical.SequenceEqual(prepared)) shapedRows++;
        Check(logical.Select((ch, i) => (ch, i)).All(pair =>
            ShapeMap.Script(pair.ch) != 0 || pair.ch is '\u200c' or '\u200d' || pair.ch == prepared[pair.i]),
            "Display shaping modified a neutral, Latin, numeric or structural character.");
        bool sawRtl = false;
        Bidi.Paragraphs(logical, (start, end, paragraph) =>
        {
            sawRtl = true;
            AssertMap(Bidi.VisualLine(paragraph, 0, end - start), end - start);
            // Exercise ICU's line projection on real text at space boundaries.
            for (int first = start; first < end;)
            {
                int next = Math.Min(first + 34, end);
                while (next < end && logical[next - 1] != ' ') next++;
                AssertMap(Bidi.VisualLine(paragraph, first - start, next - start), next - first);
                wrappedLines++;
                first = next;
            }
        });
        if (sawRtl) bidiRows++;
        if (sawRtl && logical.Any(ch => ch <= 0x7f && char.IsLetterOrDigit(ch))) mixedDirections++;
    }
    Check(checkedRows == 201 && shapedRows >= 180, $"Unexpected {locale} package coverage.");
    Check(locale == "hi" ? bidiRows == 0 : bidiRows >= 180, $"Wrong direction for {locale}.");
    statistics[locale] = new { checkedRows, shapedRows, bidiRows, mixedDirections, wrappedLines,
        translationSha256 = Fingerprint(source) };
}

var witness = "א (Awaria 12/34) ב".ToCharArray();
var mirrored = (char[])witness.Clone();
Bidi.Mirror(witness, (index, glyph) => mirrored[index] = glyph);
Bidi.Paragraphs(witness, (first, end, paragraph) =>
{
    Check(first == 0 && end == witness.Length, "Mixed-direction paragraph boundary changed.");
    var order = Bidi.VisualLine(paragraph, 0, witness.Length);
    Check(new string(order.Select(i => mirrored[i]).ToArray()) == "ב (Awaria 12/34) א",
        "Latin name, slash, number or matched brackets were corrupted.");
});
var wrap = "א Awaria 12 ב NEXT 34 ג".ToCharArray();
Bidi.Paragraphs(wrap, (first, end, paragraph) =>
{
    int split = new string(wrap).IndexOf("NEXT", StringComparison.Ordinal);
    var leftLine = Bidi.VisualLine(paragraph, 0, split - 1);
    var rightLine = Bidi.VisualLine(paragraph, split, end);
    Check(new string(leftLine.Select(i => wrap[i]).ToArray()) == "ב Awaria 12 א", "First visual line differs.");
    Check(new string(rightLine.Select(i => wrap[split + i]).ToArray()) == "ג NEXT 34", "Second visual line differs.");
});
var tagged = "<color=#ffffff>שָׁלוֹם</color>".ToCharArray();
var after = (char[])tagged.Clone();
Check(map.Substitute(tagged, after, true) == 0, "Tagged Hebrew run did not use the font map.");
Check(new string(tagged, 0, 15) == new string(after, 0, 15) &&
      new string(after).EndsWith("</color>", StringComparison.Ordinal), "Formatting tag was modified.");
var control = "ГЛАВА 10: ??? Awaria F 25".ToCharArray();
var controlResult = (char[])control.Clone();
Check(map.Substitute(control,controlResult,true) == 0 && control.SequenceEqual(controlResult),
    "A Russian or Latin control changed.");
Bidi.Paragraphs(control, (_,_,_) => throw new InvalidDataException("An LTR control entered the RTL path."));
Check(map.IsDisplayGlyph(ShapeMap.Filler), "Missing index-preserving filler.");
Console.WriteLine(JsonSerializer.Serialize(new { shapeMapSha256 = Fingerprint(mapBytes), locales = statistics },
    new JsonSerializerOptions { WriteIndented = true }));

static string Fingerprint(byte[] data) => Convert.ToHexString(SHA256.HashData(data)).ToLowerInvariant();

static void AssertMap(int[] order, int length)
{
    Check(order.Length == length && order.OrderBy(i => i).SequenceEqual(Enumerable.Range(0, length)),
        "ICU visual line is not a complete permutation.");
}
