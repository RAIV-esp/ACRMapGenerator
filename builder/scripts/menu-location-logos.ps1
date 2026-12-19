<#
.SYNOPSIS
  Draws the rally-plate logo (485x218 PNG, transparent) of every new location whose spec has Location.GenLogo:
  the round banner (assets/rally-plate/banner-round.png, 800x352) with "RALLY" over the location name in Barlow
  (SIL OFL 1.1, assets/rally-plate/OFL.txt), scaled into the logo. A name wider than the banner's slot is squeezed
  horizontally, never made smaller; below 80% a warning suggests an own logo. No third-party marks.
  Read by `acr-additive menu-locations --logo-dir` (docs/menu-images.md). The launcher does the same in tools/launcher/Logos.cs.
#>
param(
    [Parameter(Mandatory)][string[]]$Specs,     # stage spec files or directories (also one ';'-separated string, for pwsh -File)
    [Parameter(Mandatory)][string]$Out
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
New-Item -ItemType Directory -Force $Out | Out-Null
$assets = Join-Path $PSScriptRoot '..\assets\rally-plate'

# the round banner's text, in its own pixels
$RallyPx = 56; $RallyBaseline = 120; $NamePx = 120; $NameBaseline = 251.5; $NameMaxWidth = 667; $CentreX = 400; $WarnScale = 0.8

$fonts = New-Object System.Drawing.Text.PrivateFontCollection
$fonts.AddFontFile((Join-Path $assets 'Barlow-Bold.ttf'))
$fonts.AddFontFile((Join-Path $assets 'Barlow-SemiBold.ttf'))
function Family([string]$name, [System.Drawing.FontStyle]$style) {
    # Barlow-Bold.ttf loads as "Barlow" Bold, Barlow-SemiBold.ttf as "Barlow SemiBold"
    $f = $fonts.Families | ? { $_.Name -eq $name -and $_.IsStyleAvailable($style) } | Select-Object -First 1
    if (-not $f) { throw "font $name ($style) not found in $assets" }
    $f
}
$rallyFont = Family 'Barlow' ([System.Drawing.FontStyle]::Bold)
$nameFont = Family 'Barlow SemiBold' ([System.Drawing.FontStyle]::Regular)

# fills $text centred on $x with its baseline at $baseline; wider than $maxWidth it is squeezed horizontally. Returns the scale.
function Text($g, [string]$text, $fam, [System.Drawing.FontStyle]$style, [float]$px, [float]$x, [float]$baseline, [float]$maxWidth) {
    $path = New-Object System.Drawing.Drawing2D.GraphicsPath
    $ascent = $px * $fam.GetCellAscent($style) / $fam.GetEmHeight($style)
    $path.AddString($text, $fam, [int]$style, $px, (New-Object System.Drawing.PointF 0, ($baseline - $ascent)), [System.Drawing.StringFormat]::GenericTypographic)
    $b = $path.GetBounds()
    $scale = if ($b.Width -gt $maxWidth) { $maxWidth / $b.Width } else { 1.0 }
    $path.Transform((New-Object System.Drawing.Drawing2D.Matrix $scale, 0, 0, 1, ($x - $scale * ($b.X + $b.Width / 2)), 0))
    $g.FillPath([System.Drawing.Brushes]::Black, $path)
    $path.Dispose()
    $scale
}

$files = @($Specs | % { $_ -split ';' } | ? { $_ } | % { if (Test-Path $_ -PathType Container) { Get-ChildItem $_ -Filter *.json | % FullName } else { $_ } })
$done = @{}
foreach ($f in $files) {
    $loc = (Get-Content $f -Raw | ConvertFrom-Json).Location
    if (-not $loc.GenLogo -or $done[$loc.Row]) { continue }
    $done[$loc.Row] = $true
    $name = $loc.Name.ToUpperInvariant()
    $banner = New-Object System.Drawing.Bitmap (Join-Path $assets 'banner-round.png')
    $g = [System.Drawing.Graphics]::FromImage($banner)
    $g.SmoothingMode = 'AntiAlias'
    Text $g 'RALLY' $rallyFont Bold $RallyPx $CentreX $RallyBaseline ([float]::MaxValue) | Out-Null
    $scale = Text $g $name $nameFont Regular $NamePx $CentreX $NameBaseline $NameMaxWidth
    $g.Dispose()
    # the 800x352 banner scaled to the logo's width (485x213), centred in its height
    $bmp = New-Object System.Drawing.Bitmap 485, 218, ([System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.Clear([System.Drawing.Color]::Transparent)
    $g.InterpolationMode = 'HighQualityBicubic'; $g.PixelOffsetMode = 'HighQuality'; $g.CompositingQuality = 'HighQuality'
    $h = 352 * 485 / 800
    $wrap = New-Object System.Drawing.Imaging.ImageAttributes
    $wrap.SetWrapMode([System.Drawing.Drawing2D.WrapMode]::TileFlipXY)   # no dark fringe at the edges
    $g.DrawImage($banner, (New-Object System.Drawing.Rectangle 0, ([math]::Round((218 - $h) / 2)), 485, ([math]::Round($h))),
        0, 0, $banner.Width, $banner.Height, [System.Drawing.GraphicsUnit]::Pixel, $wrap)
    $png = Join-Path $Out "$($loc.Row).png"
    $bmp.Save($png, [System.Drawing.Imaging.ImageFormat]::Png)
    $g.Dispose(); $bmp.Dispose(); $banner.Dispose()
    Write-Host "logo $($loc.Row) -> $png"
    if ($scale -lt $WarnScale) {
        Write-Warning ("$($loc.Row): the location name is squeezed to {0:P0} of its width to fit the logo; a shorter name or an own logo.png reads better" -f $scale)
    }
}
