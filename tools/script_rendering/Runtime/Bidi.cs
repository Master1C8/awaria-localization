using System;
using System.Runtime.InteropServices;

namespace Awaria.ScriptLayout;

// ICU retains the source pointer until the bidi object is closed.
internal static unsafe class Bidi
{
#if OFFLINE_ICU
    private const string Library = "/opt/homebrew/opt/icu4c@79/lib/libicuuc.dylib";
    private const string Suffix = "_79";
#else
    private const string Library = "icu.dll";
    private const string Suffix = "";
#endif

    internal static void Mirror(char[] text, Action<int, char> mirror)
    {
        Paragraphs(text, (start, end, paragraph) =>
        {
            for (int i = start; i < end; i++)
            {
                int mirrored = CharMirror(text[i]);
                if (mirrored != text[i] && (LevelAt(paragraph, i - start) & 1) != 0)
                    mirror(i, (char)mirrored);
            }
        });
    }

    internal static void Paragraphs(char[] text, Action<int, int, IntPtr> visit)
    {
        var handle = Allocate();
        fixed (char* chars = text)
        {
            try
            {
                for (int start = 0; start < text.Length;)
                {
                    int end = start;
                    bool rtl = false;
                    while (end < text.Length && text[end] != '\n' && text[end] != '\r' &&
                           text[end] != '\u2028' && text[end] != '\u2029')
                        rtl |= ShapeMap.IsRtl(text[end++]);
                    if (rtl)
                    {
                        int error = 0;
                        SetPara(handle, chars + start, end - start, 1, IntPtr.Zero, ref error);
                        Check(error);
                        visit(start, end, handle);
                    }
                    start = end + 1;
                }
            }
            finally { Close(handle); }
        }
    }

    internal static int[] VisualLine(IntPtr paragraph, int first, int limit)
    {
        var line = Allocate();
        try
        {
            int error = 0;
            SetLine(paragraph, first, limit, line, ref error);
            Check(error);
            var visual = new int[limit - first];
            VisualMap(line, visual, ref error);
            Check(error);
            return visual;
        }
        finally { Close(line); }
    }

    private static IntPtr Allocate()
    {
        var handle = Open();
        if (handle == IntPtr.Zero) throw new InvalidOperationException("Could not allocate ICU bidi state.");
        return handle;
    }

    private static void Check(int error)
    {
        if (error > 0) throw new InvalidOperationException($"ICU bidi error {error}.");
    }

    [DllImport(Library, EntryPoint = "ubidi_open" + Suffix, CallingConvention = CallingConvention.Cdecl)]
    private static extern IntPtr Open();
    [DllImport(Library, EntryPoint = "ubidi_close" + Suffix, CallingConvention = CallingConvention.Cdecl)]
    private static extern void Close(IntPtr bidi);
    [DllImport(Library, EntryPoint = "ubidi_setPara" + Suffix, CallingConvention = CallingConvention.Cdecl)]
    private static extern void SetPara(IntPtr bidi, char* text, int length, byte level, IntPtr levels, ref int error);
    [DllImport(Library, EntryPoint = "ubidi_getLevelAt" + Suffix, CallingConvention = CallingConvention.Cdecl)]
    private static extern byte LevelAt(IntPtr bidi, int offset);
    [DllImport(Library, EntryPoint = "ubidi_setLine" + Suffix, CallingConvention = CallingConvention.Cdecl)]
    private static extern void SetLine(IntPtr paragraph, int start, int limit, IntPtr line, ref int error);
    [DllImport(Library, EntryPoint = "ubidi_getVisualMap" + Suffix, CallingConvention = CallingConvention.Cdecl)]
    private static extern void VisualMap(IntPtr bidi, [Out] int[] visual, ref int error);
    [DllImport(Library, EntryPoint = "u_charMirror" + Suffix, CallingConvention = CallingConvention.Cdecl)]
    private static extern int CharMirror(int codepoint);
}
