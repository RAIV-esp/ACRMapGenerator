using System.Text.Json.Nodes;
using CUE4Parse.FileProvider;

namespace AcrRef;

internal static partial class Visuals
{
    /// fork extension (RoadEdges): the material of a ground texture worn into the stage's grass: the native ground's default
    /// class, its first texture. Null without the native ground, or where either texture lacks the game's _L and _N maps.
    static Func<string, string, string?> EdgeMics(Options opt, Dr2Materials? dr2, Func<DefaultFileProvider>? openGame) => (name, ground) =>
    {
        if (opt.NativeGround is null || dr2 is null || openGame is null) return null;
        var ng = NativeGround.Load(opt.NativeGround);
        var c = ng.Classes[ng.Default];
        if (c.Material is not null) return null;
        string grass = c.Look(0);
        var why = new JsonObject();
        using var game = openGame();
        var maps = NativeGround.FindReliefMaps([ground, grass], game, why);
        if (maps[ground] is { } g && maps[grass] is { } t) return dr2.EdgeMic(name, (ground, g), (grass, t));
        Console.WriteLine($"visuals: road edges: {name} without its grass: {string.Join("; ", why.Select(x => $"{x.Key}: {x.Value}"))}");
        return null;
    };
}
