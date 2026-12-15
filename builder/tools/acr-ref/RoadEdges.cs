using System.Numerics;
using System.Text.Json.Nodes;

namespace AcrRef;

/// fork extension, IR stages: the road's edge drawn as the game's own stages draw it, with a strip whose material wears
/// the asphalt away into gravel, instead of one triangle's material ending and the next one's beginning on a straight line.
/// The game's road meshes have a strip of 2 m between the road and the terrain (SM_MonteCarloS2SisteronTrack0001_Road_0):
/// UV0 U runs 0 (road side) to 1 (outer side), V along the road; UV1.. and the vertex colour are the road's. The
/// "SideInner" materials there (IsTrim, UseTrimMasks) read a mask by that UV0: the asphalt ends at about U 0.2 on an
/// uneven line, its dust fades out by about 0.4.
/// A road look with [textured.<style>] road_edge = "<material>" gets one: the triangles from road_edge_inset_m inside the
/// road's edge to road_edge_width_m further out are taken from their sections, cut along those two lines, and drawn in a
/// section of their own, "road:edge_<style>", with that material. Nothing is laid over the ground: the strip is the same
/// surface cut elsewhere. The inset is where the mask's asphalt ends, so the road keeps its width.
/// The edge is where a road triangle (or a painted line's) meets ground, side roads' too. It gets no strip beside the linings of
/// road_edge_not_over (a concrete ditch), where the road's look changes (RoadLooks' patches), nor beside a look without
/// road_edge. Only how it is drawn: the car drives on each triangle's own surface code. Without the key nothing changes.
internal sealed class RoadEdges
{
    /// How far (cm) from an edge a vertex's distance is looked for; further is all the same to the strip.
    const float Reach = 600;
    /// A vertex this near (cm) to a cut is on it: no slivers.
    const float Snap = 1;

    /// An edge segment from A to B, the ground beside it taking a strip or not; its place in its chain, how far along (cm).
    sealed class Seg { public Vector3 A, B; public bool Ground; public int Style = -1; public int Chain = -1, At; public float From; }

    readonly List<Seg> _segs = new();
    readonly List<List<int>> _chains = new();
    readonly Dictionary<(int, int), List<int>> _cells = new();
    readonly List<ProcMesh.Section> _ground = new();

    static string? Material(Toml cfg) => cfg["textured"].TryGetValue("road_edge", out var v) && v is string { Length: > 0 } s ? s : null;

    /// The road's edges, before the road is split by look. Null without a road_edge in any look (or for DR2 stages).
    public static RoadEdges? Find(StageBuild.Ir ir, Toml cfg, Visuals.Options opt, ProcMesh.Section road, ProcMesh.Section terrain,
                                  Dictionary<string, GroundLooks.Lining> linings)
    {
        if (!ir.FromProducer || !opt.Textured || opt.Dr2 || opt.Ground != "collision") return null;
        if (Material(cfg) is null && !cfg.Sections().Any(s => s.StartsWith("textured.") && cfg[s].ContainsKey("road_edge"))) return null;
        var not = cfg["textured"].TryGetValue("road_edge_not_over", out var n) && n is object[] names ? names.OfType<string>().ToHashSet() : [];
        var looks = linings.Values.Distinct().ToList();
        var e = new RoadEdges();
        e._ground.Add(terrain);
        e._ground.AddRange(looks.Where(l => !not.Contains(l.Name)).Select(l => l.Section));

        // the edges one road triangle has and no other, in its direction; a painted line's triangles are road
        var open = new Dictionary<(Vector3, Vector3), bool>();
        foreach (var s in looks.Where(l => l.Name == "paint").Select(l => l.Section).Prepend(road))
            foreach (var (a, b) in Edges(s)) { if (!open.Remove((b, a))) open[(a, b)] = false; }
        // the ground's triangles run the same way round, so along a shared edge the other way
        foreach (var s in e._ground)
            foreach (var (a, b) in Edges(s)) if (open.ContainsKey((b, a))) open[(b, a)] = true;
        foreach (var ((a, b), ground) in open) e._segs.Add(new Seg { A = a, B = b, Ground = ground });
        e.Chain();
        e.Index();
        return e;
    }

    static IEnumerable<(Vector3, Vector3)> Edges(ProcMesh.Section s)
    {
        for (int t = 0; t + 2 < s.Idx.Count; t += 3)
        {
            Vector3 a = s.Pos[(int)s.Idx[t]], b = s.Pos[(int)s.Idx[t + 1]], c = s.Pos[(int)s.Idx[t + 2]];
            yield return (a, b); yield return (b, c); yield return (c, a);
        }
    }

    /// The segments joined end to end into lines, so "along" runs on from one to the next.
    void Chain()
    {
        var from = new Dictionary<Vector3, List<int>>();
        var into = new HashSet<Vector3>();
        for (int i = 0; i < _segs.Count; i++)
        {
            (from.TryGetValue(_segs[i].A, out var l) ? l : from[_segs[i].A] = new()).Add(i);
            into.Add(_segs[i].B);
        }
        foreach (int first in Enumerable.Range(0, _segs.Count).OrderBy(i => into.Contains(_segs[i].A)))   // open ends first, then rings
        {
            if (_segs[first].Chain >= 0) continue;
            var chain = new List<int>(); float at = 0;
            for (int i = first; i >= 0;)
            {
                var s = _segs[i];
                (s.Chain, s.At, s.From) = (_chains.Count, chain.Count, at);
                chain.Add(i); at += Vector2.Distance(XY(s.A), XY(s.B));
                i = from.TryGetValue(s.B, out var next) ? next.Where(k => _segs[k].Chain < 0).DefaultIfEmpty(-1).First() : -1;
            }
            _chains.Add(chain);
        }
    }

    static Vector2 XY(Vector3 v) => new(v.X, v.Y);
    static int Cell(float x) => (int)MathF.Floor(x / Reach);

    void Index()
    {
        for (int i = 0; i < _segs.Count; i++)
        {
            var (a, b) = (XY(_segs[i].A), XY(_segs[i].B));
            var (mn, mx) = (Vector2.Min(a, b), Vector2.Max(a, b));
            for (int x = Cell(mn.X); x <= Cell(mx.X); x++)
                for (int y = Cell(mn.Y); y <= Cell(mx.Y); y++)
                    (_cells.TryGetValue((x, y), out var l) ? l : _cells[(x, y)] = new()).Add(i);
        }
    }

    (float dist, float along) To(int seg, Vector2 p)
    {
        var s = _segs[seg]; var a = XY(s.A); var d = XY(s.B) - a; float len2 = d.LengthSquared();
        float f = len2 > 0 ? Math.Clamp(Vector2.Dot(p - a, d) / len2, 0, 1) : 0;
        return (Vector2.Distance(p, a + d * f), s.From + f * MathF.Sqrt(len2));
    }

    /// The nearest edge within Reach: its distance in plan (cm) and segment, else (Reach, -1).
    (float dist, int seg) Nearest(Vector3 p)
    {
        var q = XY(p); var best = (Reach, -1);
        for (int x = Cell(p.X) - 1; x <= Cell(p.X) + 1; x++)
            for (int y = Cell(p.Y) - 1; y <= Cell(p.Y) + 1; y++)
                if (_cells.TryGetValue((x, y), out var l))
                    foreach (int i in l) if (To(i, q).dist is var d && d < best.Item1) best = (d, i);
        return best;
    }

    /// How far along its edge (cm) a point is: the foot near segment `seg`, along the same line.
    float Along(Vector3 p, int seg)
    {
        var chain = _chains[_segs[seg].Chain]; int at = _segs[seg].At; var best = (dist: float.MaxValue, along: 0f);
        for (int k = Math.Max(0, at - 8); k <= Math.Min(chain.Count - 1, at + 8); k++)
            if (To(chain[k], XY(p)) is var t && t.dist < best.dist) best = t;
        return best.along;
    }

    internal sealed record Strip(string Style, Toml Cfg, string Material, ProcMesh.Section Section);

    /// A corner of a cut triangle: its place between the triangle's vertices I and J, its signed distance from the edge
    /// (cm, the road's side below 0).
    readonly record struct Corner(int I, int J, float S, Vector3 P, Vector3 N, float D);

    /// The strips cut out of the roads (every look's section with its config) and the ground, in place.
    public List<Strip> Cut(StageBuild.Ir ir, StageBuild.Placement pl, IReadOnlyList<(string style, Toml cfg, ProcMesh.Section s)> roads, JsonObject report)
    {
        // an edge's look is that of the road triangle on it: none where the looks are mixed (its triangle was cut up)
        var styleAt = new Dictionary<(Vector3, Vector3), int>();
        for (int i = 0; i < roads.Count; i++)
            if (Material(roads[i].cfg) is not null)
                foreach (var edge in Edges(roads[i].s)) styleAt[edge] = i;
        foreach (var s in _segs) s.Style = s.Ground && styleAt.TryGetValue((s.A, s.B), out int i) ? i : -1;

        var strips = new Dictionary<int, (ProcMesh.Section s, List<Vector2> uv, Dictionary<(Vector3, Vector2), uint> map, List<bool> rim)>();
        var rep = new JsonArray();
        foreach (var r in roads) CutSection(r.s, true, roads, strips);
        foreach (var g in _ground) CutSection(g, false, roads, strips);

        var result = new List<Strip>();
        foreach (var (i, (s, corner, _, rim)) in strips.OrderBy(x => x.Key))
        {
            var (style, cfg, _) = roads[i];
            Normals(s, rim);
            RoadUv.Apply(ir, pl, cfg, s);   // UV1..UV3 and the colour as the road's; it may copy vertices, never triangles
            for (int c = 0; c < s.Idx.Count; c++) s.Uv[(int)s.Idx[c]] = corner[c];
            Compact(s);
            result.Add(new Strip(style, cfg, Material(cfg)!, s));
            rep.Add(new JsonObject { ["style"] = style, ["material"] = Material(cfg), ["triangles"] = s.Idx.Count / 3, ["vertices"] = s.Pos.Count,
                                     ["edge_m"] = Math.Round(_segs.Where(x => x.Style == i).Sum(x => Vector2.Distance(XY(x.A), XY(x.B))) / 100.0) });
        }
        double none = _segs.Where(x => x.Style < 0).Sum(x => Vector2.Distance(XY(x.A), XY(x.B))) / 100.0;
        report["road_edges"] = new JsonObject { ["strips"] = rep, ["edge_without_strip_m"] = Math.Round(none) };
        Console.WriteLine($"visuals: road edges: {string.Join("; ", rep.Select(x => $"{x!["style"]} {x["edge_m"]} m of edge, {x["triangles"]} triangles"))}; {none:0} m without a strip");
        return result;
    }

    void CutSection(ProcMesh.Section s, bool road, IReadOnlyList<(string style, Toml cfg, ProcMesh.Section s)> roads,
                    Dictionary<int, (ProcMesh.Section s, List<Vector2> uv, Dictionary<(Vector3, Vector2), uint> map, List<bool> rim)> strips)
    {
        int nv = s.Pos.Count;
        var near = new (float dist, int seg)[nv];
        for (int i = 0; i < nv; i++) near[i] = Nearest(s.Pos[i]);
        var keep = new List<uint>(s.Idx.Count);
        var added = new Dictionary<(int, int, float), uint>();
        for (int t = 0; t + 2 < s.Idx.Count; t += 3)
        {
            int[] v = [(int)s.Idx[t], (int)s.Idx[t + 1], (int)s.Idx[t + 2]];
            void KeepAll() { foreach (int i in v) keep.Add((uint)i); }
            var (dist, seg) = Nearest((s.Pos[v[0]] + s.Pos[v[1]] + s.Pos[v[2]]) / 3);
            int style = seg < 0 ? -1 : _segs[seg].Style;
            if (style < 0) { KeepAll(); continue; }
            var cfg = roads[style].cfg;
            float inset = (float)cfg.Num("textured", "road_edge_inset_m") * 100, width = (float)cfg.Num("textured", "road_edge_width_m") * 100;
            float along = (float)cfg.Num("textured", "road_edge_along_m") * 100;
            float cut = road ? -inset : width - inset;
            // a corner whose own edge takes no strip (or another look's): this triangle is left whole
            if (v.Any(i => near[i].dist < width && near[i].seg >= 0 && _segs[near[i].seg].Style != style)) { KeepAll(); continue; }
            var tri = v.Select(i => new Corner(i, i, 0, s.Pos[i], Unit(s.Nrm[i]), Signed(near[i].dist))).ToArray();
            float Signed(float d) { d = road ? -d : d; return MathF.Abs(d - cut) < Snap ? cut : d; }
            bool In(float d) => road ? d > cut : d < cut;     // in the strip
            bool Out(float d) => road ? d < cut : d > cut;
            if (!tri.Any(c => In(c.D))) { KeepAll(); continue; }
            // every corner on the edge, its middle not: a triangle across the road, not beside its edge
            if (road && tri.All(c => In(c.D)) && dist > inset) { KeepAll(); continue; }
            var (inside, outside) = (new List<Corner>(4), new List<Corner>(4));
            for (int k = 0; k < 3; k++)
            {
                Corner p = tri[k], q = tri[(k + 1) % 3];
                if (!Out(p.D)) inside.Add(p);
                if (!In(p.D)) outside.Add(p);
                if (In(p.D) && Out(q.D) || Out(p.D) && In(q.D))
                {
                    // from the same end whichever triangle asks, so both get the same point
                    var (a, b) = p.I < q.I ? (p, q) : (q, p);
                    float f = (cut - a.D) / (b.D - a.D);
                    var m = new Corner(a.I, b.I, f, Vector3.Lerp(a.P, b.P, f), Unit(Vector3.Lerp(a.N, b.N, f)), cut);
                    inside.Add(m); outside.Add(m);
                }
            }
            if (outside.Count >= 3 && tri.Any(c => Out(c.D)))
                for (int k = 1; k + 1 < outside.Count; k++)
                    foreach (var c in new[] { outside[0], outside[k], outside[k + 1] }) keep.Add(Vertex(s, c, added));
            if (!strips.TryGetValue(style, out var to)) strips[style] = to = (new ProcMesh.Section(), new(), new(), new());
            var ring = inside.Select(c => (c, uv: new Vector2(Math.Clamp((c.D + inset) / width, 0, 1), Along(c.P, seg) / along))).ToList();
            for (int k = 1; k + 1 < ring.Count; k++)
                foreach (var (c, uv) in new[] { ring[0], ring[k], ring[k + 1] })
                {
                    if (!to.map.TryGetValue((c.P, uv), out uint i))
                    {
                        to.map[(c.P, uv)] = i = (uint)to.s.Pos.Count;
                        to.s.Pos.Add(c.P); to.s.Nrm.Add(c.N); to.s.Uv.Add(uv); to.rim.Add(c.D == cut);
                    }
                    to.s.Idx.Add(i); to.uv.Add(uv);
                }
        }
        s.Idx.Clear(); s.Idx.AddRange(keep);
        Compact(s);
    }

    static Vector3 Unit(Vector3 n) => n.LengthSquared() > 0 ? Vector3.Normalize(n) : Vector3.UnitZ;

    /// A corner as a vertex of the section it was cut from: its own, or one between two of them.
    static uint Vertex(ProcMesh.Section s, Corner c, Dictionary<(int, int, float), uint> added)
    {
        if (c.I == c.J) return (uint)c.I;
        if (added.TryGetValue((c.I, c.J, c.S), out uint known)) return known;
        int n = s.Pos.Count;
        void Mix(List<Vector2> l) { if (l.Count == n) l.Add(Vector2.Lerp(l[c.I], l[c.J], c.S)); }
        Mix(s.Uv); Mix(s.Uv1); Mix(s.Uv2); Mix(s.Uv3);
        if (s.Tan.Count == n) s.Tan.Add(Vector3.Lerp(s.Tan[c.I], s.Tan[c.J], c.S));
        s.Nrm.Add(c.N); s.Pos.Add(c.P);
        return added[(c.I, c.J, c.S)] = (uint)n;
    }

    /// Drops the vertices no triangle has any more.
    static void Compact(ProcMesh.Section s)
    {
        int n = s.Pos.Count; var to = new int[n]; Array.Fill(to, -1); var order = new List<int>();
        for (int c = 0; c < s.Idx.Count; c++)
        {
            int v = (int)s.Idx[c];
            if (to[v] < 0) { to[v] = order.Count; order.Add(v); }
            s.Idx[c] = (uint)to[v];
        }
        void Pick<T>(List<T> l) { if (l.Count != n) return; var k = order.Select(i => l[i]).ToList(); l.Clear(); l.AddRange(k); }
        Pick(s.Nrm); Pick(s.Uv); Pick(s.Uv1); Pick(s.Uv2); Pick(s.Uv3); Pick(s.Tan); Pick(s.Pos);
    }

    /// The strip's normals smoothed across the road's edge (each side's were its own section's); on its two rims as the
    /// road's and the ground's, so the light does not change there.
    static void Normals(ProcMesh.Section s, List<bool> rim)
    {
        var sum = new Dictionary<Vector3, Vector3>();
        for (int t = 0; t + 2 < s.Idx.Count; t += 3)
        {
            Vector3 a = s.Pos[(int)s.Idx[t]], b = s.Pos[(int)s.Idx[t + 1]], c = s.Pos[(int)s.Idx[t + 2]];
            var n = Vector3.Cross(b - a, c - a); if (n.Z < 0) n = -n;
            foreach (var p in new[] { a, b, c }) sum[p] = sum.GetValueOrDefault(p) + n;
        }
        for (int i = 0; i < s.Pos.Count; i++) if (!rim[i]) s.Nrm[i] = Unit(sum[s.Pos[i]]);
    }
}
