namespace AcrRef;

/// fork extension (IR stages): the material the native ground's classes are mixed in (NativeGround.Blend.cs), and the road
/// edge's materials (EdgeMic, EdgeRoadMic) in the same colours.
internal sealed partial class Dr2Materials
{
    /// A texture of the mixed ground: with its maps (null: flat), its repeat and how the game draws it.
    internal sealed record GroundLayer(string Colour, NativeGround.ReliefMaps? Maps, double TileM, NativeGround.Look Look);

    /// The vertex values between which a layer goes from nothing to all of it (ground_mic_mix).
    public (float from, float to) GroundMix => _cfg.Arr("dr2_textures", "ground_mic_mix") is [var a, var b] ? (Convert.ToSingle(a), Convert.ToSingle(b)) : throw new InvalidDataException("[dr2_textures] ground_mic_mix: two numbers");

    /// A copy of the game's service park ground (ground_mic_template) with four other textures, by the vertex colour's R, G, B
    /// and A over each other; null: that layer keeps the template's, for sections that do not use it. It lays them from
    /// straight above by the world's metres, whatever the UVs.
    public string GroundMic(string name, IReadOnlyList<GroundLayer?> layers)
    {
        if (_mics.TryGetValue(name, out var known)) return known;
        const string sec = "dr2_textures";
        var tpl = _cfg.Str(sec, "ground_mic_template");
        var pkg = new LegacyPackage(LegacyFile(tpl));
        var path = $"{_root}/Mat/MI_{Clean(name)}";
        static string Obj(string p) => p[(p.LastIndexOf('/') + 1)..];
        int Find(string n) => pkg.FindName(n) is var i and >= 0 ? i : throw new InvalidDataException($"{tpl}: name {n} not found");
        void Put(int i, string to)   // two names change places rather than one being there twice
        {
            int j = pkg.FindName(to); string from = pkg.Names[i];
            if (i == j) return;
            pkg.RenameName(i, to);
            if (j >= 0) pkg.RenameName(j, from);
        }
        string[] Names(string key) => _cfg.Arr(sec, key).Cast<string>().ToArray();
        var (colours, normals, packed) = (Names("ground_mic_textures"), Names("ground_mic_normals"), Names("ground_mic_packed"));
        // a texture's package and object name by where the template has them, looked up before any is changed
        var places = new List<(int at, string to)>();
        for (int i = 0; i < layers.Count; i++)
        {
            if (layers[i] is not { } l) continue;
            var dir = colours[i][..(colours[i].LastIndexOf('/') + 1)];
            foreach (var (from, to) in new[] { (colours[i], l.Colour), (dir + normals[i], l.Maps?.Normal ?? Normal()), (dir + packed[i], l.Maps?.Orm ?? Orm()) })
                places.AddRange([(Find(from), to), (Find(Obj(from)), Obj(to))]);
        }
        // a flat map several layers share can be there only once: the others keep the template's
        var given = new HashSet<string>();
        foreach (var (at, to) in places) if (given.Add(to)) Put(at, to);
        foreach (var (from, to) in Names("ground_mic_spare").Zip(Names("ground_mic_spare_to"))) Put(Find(from), to);
        foreach (var (p, v) in Names("ground_mic_set").Zip(_cfg.Arr(sec, "ground_mic_set_values"))) SetParameter(pkg, tpl, p, Convert.ToSingle(v));
        var gain = _cfg.Arr(sec, "ground_mic_gain").Select(Convert.ToSingle).ToArray(); var shine = _cfg.Arr(sec, "ground_mic_specular").Select(Convert.ToSingle).ToArray();
        for (int i = 0; i < layers.Count; i++)
        {
            if (layers[i] is not { Look: var look } l) continue;
            string m = $"Material{i + 1}";
            SetParameter(pkg, tpl, m + "AlbedoControls", 1 / gain[i], look.Saturation, 1, 0);
            SetParameter(pkg, tpl, m + "Tint", [.. look.Tint, 1]);
            SetParameter(pkg, tpl, m + "Size", (float)l.TileM);
            SetParameter(pkg, tpl, m + "NormalIntensity", look.Normal);
            SetParameter(pkg, tpl, m + "Specular", look.Specular * shine[i]);
        }
        Put(Find(pkg.ExportName(0)), Obj(path));
        Put(Find(pkg.PackageName), path);
        pkg.SetPackageName(path);
        pkg.SaveTo(PackageFile(path));
        Log.Add($"{path}: {string.Join(", ", layers.Select((l, i) => $"{"RGBA"[i]} {l?.Colour ?? "-"}"))}");
        return _mics[name] = path;
    }

    readonly HashSet<string> _graded = new();

    /// The ground in a road edge's material (EdgeMic's or EdgeRoadMic's, as written) as the mixed ground beside it draws the same
    /// texture. plain: the gain that material was given for M_Simple's plain texture x 1.5.
    public void GradeEdge(string path, bool road, double plain, NativeGround.Look look)
    {
        if (!_graded.Add(path)) return;
        var pkg = new LegacyPackage(PackageFile(path)); float gain = (float)(plain / 1.5);
        if (road)   // EdgeRoadMic: a terrain layer of its own
        {
            int spare = pkg.FindName(_cfg.Str("dr2_textures", "ground_mic_edge_spare"));
            if (spare < 0) throw new InvalidDataException($"{path}: no ground_mic_edge_spare");
            pkg.RenameName(spare, "Material1Tint");
            SetParameter(pkg, path, "Material1AlbedoControls", gain, look.Saturation, 1, 0);
            SetParameter(pkg, path, "Material1Tint", [.. look.Tint, 1]);
            SetParameter(pkg, path, "Material1Specular", look.Specular);
            SetParameter(pkg, path, "Material1NormalIntensity", look.Normal);
        }
        else   // EdgeMic: its trim has a tint only, so the saturation as it changes the texture's mean colour
        {
            var mean = look.Mean ?? [1, 1, 1]; float grey = 0.2126f * mean[0] + 0.7152f * mean[1] + 0.0722f * mean[2];
            float Tint(int c) => gain * look.Tint[c] * (grey + (mean[c] - grey) * look.Saturation) / mean[c];
            SetParameter(pkg, path, "Base_Tint_Exterior", Tint(0), Tint(1), Tint(2));
            SetParameter(pkg, path, "Trim_SpecularExteriorNear", look.Specular);
            SetParameter(pkg, path, "TrimExtNormalStrength", look.Normal);
        }
        pkg.SaveTo(PackageFile(path));
    }

    string PackageFile(string path) => Path.Combine(_outRoot, "acr", "Content", path["/Game/".Length..].Replace('/', Path.DirectorySeparatorChar) + ".uasset");
}
