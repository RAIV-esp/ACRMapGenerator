using System.Numerics;

namespace AcrRef;

internal sealed partial class RoadEdges
{
    /// stage-selftest: a gravel road `width` cm wide and 30 m long between dead straight edges in grass of two textures, one triangle of
    /// it with all its corners on the edge, its strip cut as Cut does. Whatever the strip's material draws, neither of its
    /// borders may be a straight line: every 3 m of them are at least 8 cm deep across the line fitted to them, and cross it twice. It is all
    /// road (U 0) on the inner border and all ground on the outer one, no area is lost or drawn twice, and no side is left open
    /// or meets a vertex in its middle. Null, or what is wrong.
    internal static string? SelfTest(float width, float ragged = 30)
    {
        if (Straight([1, 1, 1, 1], ragged) is { } bad && ragged > 0) return bad;
        if (Straight([1, 1, 2, 3], 30) is null) return "the mix of the game's roadsides, which covers the inner line with grass, is not refused";
        float half = width / 2;
        float[] across = [-600, -half - 150, -half, 0, half, half + 150, 600];
        var road = new ProcMesh.Section(); ProcMesh.Section[] grass = [new(), new()];
        Vector3 At(int i, int j) => new(i * 50, across[j], 0);
        void Tri(ProcMesh.Section s, Vector3 a, Vector3 b, Vector3 c)
        {
            foreach (var p in new[] { a, b, c }) { s.Idx.Add((uint)s.Pos.Count); s.Pos.Add(p); s.Nrm.Add(Vector3.UnitZ); s.Uv.Add(default); }
        }
        for (int i = 0; i < 60; i++)
            for (int j = 0; j + 1 < across.Length; j++)
            {
                var s = j is 2 or 3 ? road : grass[i / 10 % 2];
                if (i == 30 && j == 3)   // a tip of the grass up to the middle of the road
                {
                    Tri(road, At(i, j), At(i + 1, j), At(i + 1, j + 1)); Tri(grass[0], At(i, j), At(i + 1, j + 1), At(i, j + 1));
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
                float one = (b.X * c.Y - b.Y * c.X) / 2;
                if (one < 0) return float.NaN;   // turned over
                sum += one;
            }
            return sum;
        }
        float before = Area(road) + grass.Sum(Area);

        var e = Between([road], grass, []);
        foreach (var s in e._segs) (s.Style, s.Look) = (s.Ground ? 0 : -1, 0);   // the strip's two ends: no grass there
        var file = Path.GetTempFileName();
        Toml cfg;
        try
        {
            File.WriteAllText(file, "[textured]\nroad_edge_along_m = 3.84\nroad_edge_wander_every_m = 2.5\nroad_edge_mask_m = 2\n");
            cfg = Toml.Load(file);
        }
        finally { File.Delete(file); }
        var band = new Band("", null, new Stones("", 0, null, "road"), -45, 85, 0, 0, ragged, 25);
        var drawn = new Dictionary<(int, int, int), Drawn>();
        e.CutAll([("", cfg, road)], [(grass[0], 0), (grass[1], 1)], [[band]], drawn, (_, look) => look);
        if (drawn.Count != 2) return $"{drawn.Count} strips";
        ProcMesh.Section[] all = [road, .. grass, .. drawn.Values.Select(d => d.S)];
        float after = all.Sum(Area);
        if (!(MathF.Abs(after - before) < 1e-4f * before)) return $"{before / 1e4:0.000} m2 of road and grass became {after / 1e4:0.000}";

        static bool Outline(Vector3 p) => p.X is < 0.01f or > 2999.99f || MathF.Abs(p.Y) > 599.99f;

        // the strip's borders: U on them, and how straight they are away from the tip
        var lines = new Dictionary<(bool outer, bool left, int part), List<Vector2>>();
        var sides = new Dictionary<(Vector3, Vector3), (float, float)>();
        foreach (var d in drawn.Values)
            for (int t = 0; t < d.S.Idx.Count; t++)
            {
                int u = (int)d.S.Idx[t], v = (int)d.S.Idx[t % 3 == 2 ? t - 2 : t + 1]; Vector3 a = d.S.Pos[u], b = d.S.Pos[v];
                if (!sides.Remove((b, a))) sides[(a, b)] = (d.S.Uv[u].X, d.S.Uv[v].X);
            }
        foreach (var ((a, b), (u, v)) in sides)
        {
            if (a.X is < 300 or >= 2700 or >= 1450 and <= 1600) continue;   // the strip's ends (no grass there), the tip
            bool outer = u + v > Full;
            if (MathF.Abs(u - (outer ? Full : 0)) > 1e-3f || MathF.Abs(v - (outer ? Full : 0)) > 1e-3f) return $"U {u:0.###} and {v:0.###} on the strip's border at {a}";
            var key = (outer, a.Y < 0, (int)(a.X / 300));
            if (key.Item3 != 5) (lines.TryGetValue(key, out var l) ? l : lines[key] = new()).Add(XY(a));
        }
        if (lines.Count != 28) return $"a border in {lines.Count} of 28 places";
        foreach (var (key, l) in lines)
        {
            l.Sort((a, b) => a.X.CompareTo(b.X));
            float mx = l.Average(p => p.X), my = l.Average(p => p.Y), slope = l.Sum(p => (p.X - mx) * (p.Y - my)) / l.Sum(p => (p.X - mx) * (p.X - mx));
            var off = l.Select(p => p.Y - my - slope * (p.X - mx)).ToList();
            float deep = off.Max() - off.Min(); int turns = Enumerable.Range(1, off.Count - 1).Count(i => off[i] > 0 != off[i - 1] > 0);
            if (deep < 8 || turns < 2) return $"a straight {(key.outer ? "outer" : "inner")} line at {key.part * 3} m: {deep:0.0} cm deep, crossing the line fitted to it {turns} times in 3 m";
        }

        // every side once each way round, but for the outline
        var open = new HashSet<(Vector3, Vector3)>();
        foreach (var s in all) foreach (var (a, b) in Edges(s)) if (!open.Remove((b, a)) && !open.Add((a, b))) return $"a side drawn twice at {a}";
        if (open.Any(x => !Outline(x.Item1) || !Outline(x.Item2))) return $"{open.Count(x => !Outline(x.Item1) || !Outline(x.Item2))} open sides: {string.Join(", ", open.Where(x => !Outline(x.Item1) || !Outline(x.Item2)).Take(4))}";
        return null;
    }
}
