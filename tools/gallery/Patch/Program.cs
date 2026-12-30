using Mono.Cecil;
using Mono.Cecil.Cil;
using Mono.Cecil.Rocks;
using System.Security.Cryptography;

byte[] stock = File.ReadAllBytes(args[0]);
if (Convert.ToHexString(SHA256.HashData(stock)).ToLowerInvariant() !=
    "cf345197144f7acd40a5bf94fc0e21d806ac47d2ebe81cfb22c2f4b8522895bc")
    throw new InvalidDataException("Unexpected Awaria capture build");
using var player = ModuleDefinition.ReadModule(new MemoryStream(stock));
using var shim = ModuleDefinition.ReadModule(args[1]);
var attach = player.ImportReference(shim.GetType("Awaria.QA.NativeCapture").Methods.Single(method => method.Name=="Attach"));
var awake = player.GetType("ManagerScript").Methods.Single(method => method.Name=="Awake");
awake.Body.SimplifyMacros();
var il = awake.Body.GetILProcessor();
il.InsertBefore(awake.Body.Instructions[0],il.Create(OpCodes.Call,attach));
awake.Body.OptimizeMacros();
using var output = new FileStream(args[2],FileMode.CreateNew);
player.Write(output);
