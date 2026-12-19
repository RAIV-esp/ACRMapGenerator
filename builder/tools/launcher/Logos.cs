using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Drawing.Text;
using System.Runtime.InteropServices;
using System.Text.Json.Nodes;

namespace AcrExtraStages;

/// scripts/menu-location-logos.ps1: the rally-plate logo (485x218 PNG) of every new location with Location.GenLogo,
/// read by `acr-additive menu-locations --logo-dir`. The round banner (assets/rally-plate/banner-round.png, 800x352) with
/// "RALLY" and the location name in Barlow (SIL OFL 1.1, assets/rally-plate/OFL.txt), scaled into the logo.
/// The assets are embedded in the exe (AcrExtraStages.csproj).
internal static class Logos
{
    // the round banner's text, in its own pixels (docs/menu-images.md)
    const float RallyPx = 56, RallyBaseline = 120, NamePx = 120, NameBaseline = 251.5f, NameMaxWidth = 667, CentreX = 400;
    const float WarnScale = 0.8f;

    public static void Write(IEnumerable<string> specFiles, string outDir, TextWriter log)
    {
        Directory.CreateDirectory(outDir);
        var done = new HashSet<string>();
        foreach (var f in specFiles)
        {
            var loc = JsonNode.Parse(File.ReadAllText(f))?["Location"];
            if (loc?["GenLogo"]?.GetValue<bool>() != true) continue;
            var row = loc["Row"]!.ToString();
            if (!done.Add(row)) continue;
            var png = Path.Combine(outDir, row + ".png");
            var scale = Draw(loc["Name"]!.ToString().ToUpperInvariant(), png);
            log.WriteLine($"logo {row} -> {png}");
            if (scale < WarnScale)
                log.WriteLine($"WARN {row}: the location name is squeezed to {scale:P0} of its width to fit the logo; " +
                              "a shorter name or an own logo.png reads better");
        }
    }

    static Stream Asset(string name) =>
        typeof(Logos).Assembly.GetManifestResourceStream("rally-plate/" + name)
        ?? throw new FileNotFoundException("embedded asset missing: rally-plate/" + name);

    static PrivateFontCollection? _fonts;

    /// The Barlow family with the given style: Barlow-Bold.ttf loads as "Barlow" Bold, Barlow-SemiBold.ttf as "Barlow SemiBold".
    static (FontFamily, FontStyle) Family(string name, FontStyle style)
    {
        if (_fonts is null)
        {
            _fonts = new PrivateFontCollection();
            foreach (var file in new[] { "Barlow-Bold.ttf", "Barlow-SemiBold.ttf" })
            {
                using var s = Asset(file);
                using var ms = new MemoryStream();
                s.CopyTo(ms);
                var bytes = ms.ToArray();
                // GDI+ reads the font from this memory for as long as the collection lives: never freed
                var p = Marshal.AllocCoTaskMem(bytes.Length);
                Marshal.Copy(bytes, 0, p, bytes.Length);
                _fonts.AddMemoryFont(p, bytes.Length);
            }
        }
        var fam = _fonts.Families.FirstOrDefault(x => x.Name == name && x.IsStyleAvailable(style))
            ?? throw new InvalidOperationException($"font {name} ({style}) not found in the embedded Barlow files");
        return (fam, style);
    }

    /// Fills `text` centred on x with its baseline at `baseline`; wider than maxWidth, it is squeezed horizontally (the size
    /// stays). Returns the horizontal scale.
    static float Text(Graphics g, string text, (FontFamily fam, FontStyle style) font, float px, float x, float baseline, float maxWidth)
    {
        using var path = new GraphicsPath();
        var ascent = px * font.fam.GetCellAscent(font.style) / font.fam.GetEmHeight(font.style);
        path.AddString(text, font.fam, (int)font.style, px, new PointF(0, baseline - ascent), StringFormat.GenericTypographic);
        var b = path.GetBounds();
        var scale = b.Width > maxWidth ? maxWidth / b.Width : 1f;
        using var m = new Matrix(scale, 0, 0, 1, x - scale * (b.X + b.Width / 2), 0);
        path.Transform(m);
        g.FillPath(Brushes.Black, path);
        return scale;
    }

    static float Draw(string name, string png)
    {
        float scale;
        using var banner = new Bitmap(Asset("banner-round.png"));
        using (var g = Graphics.FromImage(banner))
        {
            g.SmoothingMode = SmoothingMode.AntiAlias;
            Text(g, "RALLY", Family("Barlow", FontStyle.Bold), RallyPx, CentreX, RallyBaseline, float.MaxValue);
            scale = Text(g, name, Family("Barlow SemiBold", FontStyle.Regular), NamePx, CentreX, NameBaseline, NameMaxWidth);
        }
        // the 800x352 banner scaled to the logo's width (485x213), centred in its height
        using var bmp = new Bitmap(485, 218, PixelFormat.Format32bppArgb);
        using (var g = Graphics.FromImage(bmp))
        {
            g.Clear(Color.Transparent);
            g.InterpolationMode = InterpolationMode.HighQualityBicubic;
            g.PixelOffsetMode = PixelOffsetMode.HighQuality;
            g.CompositingQuality = CompositingQuality.HighQuality;
            var h = 352f * 485 / 800;
            using var wrap = new ImageAttributes();
            wrap.SetWrapMode(WrapMode.TileFlipXY); // no dark fringe at the edges
            g.DrawImage(banner, new Rectangle(0, (int)MathF.Round((218 - h) / 2), 485, (int)MathF.Round(h)),
                0, 0, banner.Width, banner.Height, GraphicsUnit.Pixel, wrap);
        }
        bmp.Save(png, ImageFormat.Png);
        return scale;
    }
}
