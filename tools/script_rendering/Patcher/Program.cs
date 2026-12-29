using System.Security.Cryptography;
using Mono.Cecil;
using Mono.Cecil.Cil;
using Mono.Cecil.Rocks;

const string originalHash = "51AB30DDDA915D09717B7FE789D7E7478D2C01A3B717FC1CBEF92450F807A303";
if (args.Length != 3)
{
    Console.Error.WriteLine("Usage: Patcher <original TMP> <Awaria.ScriptLayout.dll> <output TMP>");
    return 2;
}
var bytes = File.ReadAllBytes(args[0]);
if (!Convert.ToHexString(SHA256.HashData(bytes)).Equals(originalHash, StringComparison.OrdinalIgnoreCase))
    throw new InvalidDataException("Unexpected TextMesh Pro assembly for Awaria 1.0 Windows itch.io.");

using var original = ModuleDefinition.ReadModule(new MemoryStream(bytes));
using var layout = ModuleDefinition.ReadModule(args[1]);
if (layout.Assembly.Name.Name != "Awaria.ScriptLayout" ||
    !layout.Resources.OfType<EmbeddedResource>().Any(r => r.Name == "shape-map.bin" && r.GetResourceData().Length > 10))
    throw new InvalidDataException("The Awaria layout assembly has no packed shape map.");
var text = original.GetType("TMPro.TMP_Text");
var backing = text.Fields.Single(f => f.Name == "m_TextBackingArray");
var container = text.NestedTypes.Single(t => t.Name == "TextBackingContainer");
var count = container.Methods.Single(m => m.Name == "get_Count");
var ctor = container.Methods.Single(m => m.IsConstructor && m.Parameters.Count == 1);
var populate = text.Methods.Single(m => m.Name == "PopulateTextBackingArray" &&
                                        m.Parameters.Count == 1 && m.Parameters[0].ParameterType.FullName == "System.String");
var process = text.Methods.Single(m => m.Name == "PopulateTextProcessingArray");
var adapter = layout.GetType("Awaria.ScriptLayout.LayoutAdapter");
var prepare = original.ImportReference(adapter.Methods.Single(m => m.Name == "Prepare"));
prepare.Parameters[0].ParameterType = text;
var spacing = original.ImportReference(adapter.Methods.Single(m => m.Name == "CharacterSpacing"));
var access = AddArrayAccessor(container);
var spaced = new[]
{
    AddSpacing(text,"CalculatePreferredValues",25,spacing),
    AddSpacing(original.GetType("TMPro.TextMeshPro"),"GenerateTextMesh",5,spacing),
    AddSpacing(original.GetType("TMPro.TextMeshProUGUI"),"GenerateTextMesh",5,spacing),
};

if (process.Body.HasExceptionHandlers) throw new InvalidDataException("Unexpected TMP text processing handlers.");
var body = process.Body;
body.SimplifyMacros();
body.InitLocals = true;
var il = body.GetILProcessor();
var entry = body.Instructions.First();
var oldReturn = body.Instructions.Single(i => i.OpCode == OpCodes.Ret);
var saved = new VariableDefinition(container);
var display = new VariableDefinition(original.TypeSystem.String);
body.Variables.Add(saved);
body.Variables.Add(display);

// TMP parses a temporary display string of the same length. Its original backing
// array is restored even when parsing throws, keeping the game's text logical.
var tryStart = il.Create(OpCodes.Ldarg_0);
foreach (var instruction in new[]
{
    il.Create(OpCodes.Ldarg_0),
    il.Create(OpCodes.Ldfld,backing),
    il.Create(OpCodes.Stloc,saved),
    tryStart,
    il.Create(OpCodes.Ldloca,saved),
    il.Create(OpCodes.Call,access),
    il.Create(OpCodes.Ldloca,saved),
    il.Create(OpCodes.Call,count),
    il.Create(OpCodes.Call,prepare),
    il.Create(OpCodes.Stloc,display),
    il.Create(OpCodes.Ldloc,display),
    il.Create(OpCodes.Brfalse,entry),
    il.Create(OpCodes.Ldarg_0),
    il.Create(OpCodes.Ldc_I4_1),
    il.Create(OpCodes.Newobj,ctor),
    il.Create(OpCodes.Stfld,backing),
    il.Create(OpCodes.Ldarg_0),
    il.Create(OpCodes.Ldloc,display),
    il.Create(OpCodes.Call,populate),
})
    il.InsertBefore(entry,instruction);
var restore = il.Create(OpCodes.Ldarg_0);
var done = il.Create(OpCodes.Ret);
oldReturn.OpCode = OpCodes.Leave;
oldReturn.Operand = done;
il.Append(restore);
il.Append(il.Create(OpCodes.Ldloc,saved));
il.Append(il.Create(OpCodes.Stfld,backing));
il.Append(il.Create(OpCodes.Endfinally));
il.Append(done);
body.ExceptionHandlers.Add(new ExceptionHandler(ExceptionHandlerType.Finally)
{
    TryStart = tryStart, TryEnd = restore, HandlerStart = restore, HandlerEnd = done,
});
body.OptimizeMacros();
using var buffer = new MemoryStream();
original.Write(buffer, new WriterParameters { DeterministicMvid = true, Timestamp = 0 });
buffer.Position = 0;
using var savedModule = ModuleDefinition.ReadModule(buffer);
var written = savedModule.GetType(text.FullName).Methods.Single(m => m.Name == process.Name);
var handler = written.Body.ExceptionHandlers.Single();
if (handler.HandlerType != ExceptionHandlerType.Finally ||
    !handler.HandlerStart.Next.Next.Operand.ToString()!.Equals(backing.FullName) ||
    written.Body.Instructions.Count(i => i.Operand is MethodReference m && m.FullName == prepare.FullName)!=1)
    throw new InvalidDataException("The TMP layout hook or backing restoration did not round-trip.");
foreach (var method in spaced)
{
    var readBack = savedModule.GetType(method.DeclaringType.FullName).Methods.Single(m => m.Name == method.Name);
    if (readBack.Body.Instructions.Count(i => i.Operand is MethodReference m && m.FullName == spacing.FullName)!=1)
        throw new InvalidDataException($"The TMP spacing hook did not round-trip: {method.FullName}");
}
using var file = new FileStream(args[2],FileMode.CreateNew);
buffer.Position = 0;
buffer.CopyTo(file);
Console.WriteLine("Verified the Awaria TMP text and three spacing hooks after writing.");
return 0;

static MethodDefinition AddArrayAccessor(TypeDefinition container)
{
    var raw = container.Fields.Single(f => f.Name == "m_Array" && f.FieldType.FullName == "System.UInt32[]");
    var method = new MethodDefinition("GetAwariaBuffer",MethodAttributes.Public | MethodAttributes.HideBySig,raw.FieldType);
    container.Methods.Add(method);
    var il = method.Body.GetILProcessor();
    il.Append(il.Create(OpCodes.Ldarg_0));
    il.Append(il.Create(OpCodes.Ldfld,raw));
    il.Append(il.Create(OpCodes.Ret));
    return method;
}

static MethodDefinition AddSpacing(TypeDefinition type, string name, int index, MethodReference hook)
{
    var method = type.Methods.Single(m => m.Name == name);
    var anchor = method.Body.Instructions.Single(i => i.OpCode == OpCodes.Ldfld &&
        i.Operand is FieldReference f && f.FullName == "System.Single TMPro.TMP_Text::m_characterSpacing");
    var variable = method.Body.Variables[index];
if (variable.VariableType.FullName != "System.Int32")
        throw new InvalidDataException($"Unexpected TMP codepoint local: {method.FullName}");
    var il = method.Body.GetILProcessor();
    method.Body.SimplifyMacros();
    var load = il.Create(OpCodes.Ldloc,variable);
    il.InsertAfter(anchor,load);
    il.InsertAfter(load,il.Create(OpCodes.Call,hook));
    method.Body.OptimizeMacros();
    return method;
}
