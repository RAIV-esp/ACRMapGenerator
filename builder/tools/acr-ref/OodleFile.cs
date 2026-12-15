using System.Security.Cryptography;

namespace AcrRef;

/// The Oodle library beside a tool, checked before it is loaded (fork extension, #292). CUE4Parse only looks whether the
/// file is there, and writes a download straight into it: one cut short, or damaged since, was loaded at every run after.
///
/// A file that is not the one CUE4Parse downloads may be damaged or the user's own (docs/troubleshooting.md, offline),
/// and nothing in it tells which. So it is never deleted: a download that is right takes its place and it stays as
/// `.other`; without one (offline, blocked) it is used as it is, with a warning.
internal static class OodleFile
{
    /// What the CUE4Parse of CueVersion downloads: both change with the PackageReference (tests/test_builder_constants.py).
    public const string CueVersion = "1.2.2.202610";
    public const string Sha256 = "cba19529d0a3b5ec9c630e95652af01e123ae29a34a8a5f7507f5bcf23d9e82b";

    static readonly TimeSpan AskAgain = TimeSpan.FromDays(1);

    /// Makes sure `path` is there to load. `download` writes the library to the path given, true when it did.
    public static void Ready(string path, Func<string, bool> download, Action<string> say, string expected = Sha256)
    {
        var have = Hash(path);
        if (have == expected) return;
        // kept for want of a better one: said at each run, a new download tried once a day (a build runs the tool often)
        var kept = path + ".kept";
        if (have is not null && File.Exists(kept) && File.ReadAllText(kept) == have
            && DateTime.UtcNow - File.GetLastWriteTimeUtc(kept) < AskAgain)
        {
            say(KeptNote(path));
            return;
        }
        if (have is not null) say($"{path} is not the Oodle library expected here (damaged, or another version): downloading it");

        var part = $"{path}.{Environment.ProcessId}.part";
        try
        {
            var got = Fetch(part, download, expected);
            if (got == expected || (got is not null && have is null))
            {
                if (got != expected) say($"the Oodle library downloaded is not the one expected (SHA-256 {got}): using it");
                if (have is not null) File.Move(path, path + ".other", overwrite: true);
                File.Move(part, path, overwrite: true);
                File.Delete(kept);
                if (have is not null) say($"replaced; the file that was there is now {path}.other");
                return;
            }
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException)
        {
            if (!File.Exists(path)) throw; // nothing to go on with
            say($"could not replace {path}: {e.Message}");
        }
        finally
        {
            TryDelete(part);
        }
        if (have is null) throw new InvalidOperationException("could not download the Oodle runtime");
        try { File.WriteAllText(kept, have); }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException) { } // asked again at the next run
        say(KeptNote(path));
    }

    /// Downloads to `part`, a second time when it is not what is expected. Its hash: the expected one, or another that
    /// came twice the same (so not damaged on the way: the release changed); null without either.
    static string? Fetch(string part, Func<string, bool> download, string expected)
    {
        string? first = null;
        for (int i = 0; i < 2; i++)
        {
            TryDelete(part);
            if (!download(part) || Hash(part) is not { } got) return null;
            if (got == expected || got == first) return got;
            first = got;
        }
        return null;
    }

    static string KeptNote(string path) =>
        $"WARNING: {path} is not the Oodle library expected here, and no other could be downloaded: using it. "
        + "If a tool crashes, delete this file and try again with internet on.";

    static string? Hash(string path)
    {
        if (!File.Exists(path)) return null;
        using var f = File.OpenRead(path);
        return Convert.ToHexStringLower(SHA256.HashData(f));
    }

    static void TryDelete(string path)
    {
        try { File.Delete(path); }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException) { }
    }
}
