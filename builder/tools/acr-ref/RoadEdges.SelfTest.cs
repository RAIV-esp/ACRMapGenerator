using System.Numerics;

namespace AcrRef;

internal sealed partial class RoadEdges
{
    /// stage-selftest: a gravel road 3 m wide and 30 m long in grass, its edges 7 cm in and out every half metre, one triangle of it
    /// with all its corners on the edge, its blend cut as Cut does. Over every metre of both edges the strip is there from its inner line to its
    /// outer one, all road (U 0) on the inner and all ground on the outer; the line U starts on wanders; UV3 is the road's on the
    /// inner line and past the wheels' zone from the edge on; no area is lost or drawn twice. Null, or what is wrong.
    internal static string? SelfTest()
    {
        const float half = 150, loose = 1.5f, perCm = 0.006f;
        float[] across = [-600, -300, -half, 0, half, 300, 600];
        var road = new ProcMesh.Section(); var grass = new ProcMesh.Section();
        Vector3 At(int i, int j) => new(i * 50, across[j] + (MathF.Abs(across[j]) == half ? (i % 2 * 14 - 7) * MathF.Sign(across[j]) : 0), 0);
        void Tri(ProcMesh.Section s, Vector3 a, Vector3 b, Vector3 c)
        {
            foreach (var p in new[] { a, b, c }) { s.Idx.Add((uint)s.Pos.Count); s.Pos.Add(p); s.Nrm.Add(Vector3.UnitZ); s.Uv.Add(default); }
        }
        for (int i = 0; i < 60; i++)
            for (int j = 0; j + 1 < across.Length; j++)
            {
                var s = j is 2 or 3 ? road : grass;
                if (i == 30 && j == 3)   // a tip of the grass up to the middle of the road
                {
                    Tri(road, At(i, j), At(i + 1, j), At(i + 1, j + 1)); Tri(grass, At(i, j), At(i + 1, j + 1), At(i, j + 1));
                    continue;
                }
                Tri(s, At(i, j), At(i + 1, j), At(i + 1, j + 1)); Tri(s, At(i, j), At(i + 1, j + 1), At(i, j + 1));
            }
        static float Area(ProcMesh.Section s)
        {
            float sum = 0;
            for (int t = 0; t + 2 < s.Idx.Count; t += 3)
            {
                Vector3 a = s.Pos[(int)s.Idx[t]], b = s.Pos[(int)s.Idx[t + 1]] - a, c = s.Pos[(int)s.Idx[t + 2]] - a;
                sum += (b.X * c.Y - b.Y * c.X) / 2;
            }
            return sum;
        }
        float before = Area(road) + Area(grass);

        var e = new RoadEdges();
        var ends = Edges(road).ToHashSet();
        foreach (var (a, b) in Edges(grass)) if (ends.Contains((b, a))) e._segs.Add(new Seg { A = b, B = a, Ground = true, Style = 0, Look = 0 });
        e.Chain(); e.Index();
        var file = Path.GetTempFileName();
        Toml cfg;
        try
        {
            File.WriteAllText(file, "[textured]\nroad_edge_along_m = 3.84\nroad_uv0_along_m = 3.6\nroad_edge_wander_every_m = 2.5\nroad_edge_mask_m = 2\n");
            cfg = Toml.Load(file);
        }
        finally { File.Delete(file); }
        var band = new Band("", null, new Stones("", 0, null, "road"), -40, 130, -10, 30, 0);
        var drawn = new Dictionary<(int, int, int), Drawn>();
        foreach (var (s, ground) in new[] { (road, (int?)null), (grass, 0) }) e.CutSection(s, ground, [("", cfg, road)], [[band]], drawn, (_, _) => 0);
        if (drawn.Count != 1) return $"{drawn.Count} strips";
        var d = drawn.Values.Single();
        float after = Area(road) + Area(grass) + Area(d.S);
        if (MathF.Abs(after - before) > 1e-4f * before) return $"{before / 1e4:0.000} m2 of road and grass became {after / 1e4:0.000}";
        foreach (var p in d.S.Pos) { float off = -p.Y * perCm; d.S.Uv3.Add(new(off, -off)); }
        Place(d, band, loose);

        float first = float.MaxValue, last = float.MinValue, outer = 1, far = float.MaxValue, seam = 0;
        for (int c = 0; c < d.S.Idx.Count; c++)
        {
            int v = (int)d.S.Idx[c]; float at = d.D[c], u = d.S.Uv[v].X, off = MathF.Abs(d.S.Uv3[v].X);
            if (at == band.Lo && u != 0) return $"U {u:0.###} on the inner line";
            if (at == band.Lo) seam = MathF.Max(seam, MathF.Abs(off - MathF.Abs(d.S.Pos[v].Y) * perCm));
            if (at == 0) (first, last) = (MathF.Min(first, u), MathF.Max(last, u));
            if (at == band.Hi) outer = MathF.Min(outer, u);
            if (at >= 0) far = MathF.Min(far, off);
        }
        if (outer < Full - 1e-3f) return $"U {outer:0.###} on the outer line";
        if (last - first < 0.1f) return $"U {first:0.###} to {last:0.###} along the edge: a straight line";
        if (seam > 1e-4f || far < loose - 1e-4f) return $"UV3 {seam:0.####} off the road's on the inner line, {far:0.###} from the edge on";
        return null;
    }
}
