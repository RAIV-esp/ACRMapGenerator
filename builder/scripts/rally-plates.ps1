<#
.SYNOPSIS
  Draws the car's rally plate banners of every new location whose spec has Location.Plates, in the location's
  Location.LogoStyle (default charcoal-gold), "RALLY" and the location name in white Barlow Bold
  (scripts/rally-plate-text.ps1):
    <Out>/<Row>.round.png  800x352, transparent outside the plate: the round banner (assets/rally-plate/banner-round-<style>.png),
                           the car's round sticker; the generated menu logo at full size
    <Out>/<Row>.wide.png   800x240, opaque: the wide banner (assets/rally-plate/banner-wide-<style>.png) beside the race
                           number on the door's plate, with a border in the style's rim colour (8 px) unless
                           Location.PlateBorder is false
  An own logo does not change them (they are the style's). Read by `acr-additive menu-locations --logo-dir`
  (docs/menu-images.md), which writes them over vanilla Greece's textures into a DT_StickersTrackLogos row.
#>
param(
    [Parameter(Mandatory)][string[]]$Specs,     # stage spec files or directories (also one ';'-separated string, for pwsh -File)
    [Parameter(Mandatory)][string]$Out
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
. (Join-Path $PSScriptRoot 'rally-plate-text.ps1')
New-Item -ItemType Directory -Force $Out | Out-Null
$assets = Join-Path $PSScriptRoot '..\assets\rally-plate'
$styles = Get-Content (Join-Path $assets 'styles.json') -Raw | ConvertFrom-Json
$DefaultStyle = 'charcoal-gold'; $Border = 8; $WarnScale = 0.8

$files = @($Specs | % { $_ -split ';' } | ? { $_ } | % { if (Test-Path $_ -PathType Container) { Get-ChildItem $_ -Filter *.json | % FullName } else { $_ } })
$done = @{}
foreach ($f in $files) {
    $loc = (Get-Content $f -Raw | ConvertFrom-Json).Location
    if (-not $loc.Plates -or $done[$loc.Row]) { continue }
    $done[$loc.Row] = $true
    $name = $loc.Name.ToUpperInvariant()
    $style = if ($loc.LogoStyle) { [string]$loc.LogoStyle } else { $DefaultStyle }
    if (-not $styles.$style) {
        Write-Warning "$($loc.Row): no logo style '$style' (assets/rally-plate/styles.json); using $DefaultStyle"
        $style = $DefaultStyle
    }
    # the round sticker: the round banner and its text, at full size
    $round = New-Object System.Drawing.Bitmap (Join-Path $assets "banner-round-$style.png")
    $g = [System.Drawing.Graphics]::FromImage($round)
    PlateText $g $round.Width $round.Height $name 'white' | Out-Null
    $g.Dispose()
    $png = Join-Path $Out "$($loc.Row).round.png"
    $round.Save($png, [System.Drawing.Imaging.ImageFormat]::Png); $round.Dispose()
    Write-Host "plate $($loc.Row) round -> $png"
    # the door's wide banner: drawn on a 32-bit copy (the background is RGB), the border under the tab's top edge
    $bg = New-Object System.Drawing.Bitmap (Join-Path $assets "banner-wide-$style.png")
    $wide = New-Object System.Drawing.Bitmap 800, 240, ([System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g = [System.Drawing.Graphics]::FromImage($wide)
    $g.DrawImage($bg, 0, 0, 800, 240); $bg.Dispose()
    if ($loc.PlateBorder -ne $false) {
        $pen = New-Object System.Drawing.Pen ([System.Drawing.ColorTranslator]::FromHtml($styles.$style.rim)), $Border
        $pen.Alignment = 'Inset'
        $g.DrawRectangle($pen, 0, 0, 800, 240); $pen.Dispose()
    }
    $scale = WideText $g 800 240 $name
    $g.Dispose()
    $png = Join-Path $Out "$($loc.Row).wide.png"
    $wide.Save($png, [System.Drawing.Imaging.ImageFormat]::Png); $wide.Dispose()
    Write-Host "plate $($loc.Row) wide -> $png"
    if ($scale -lt $WarnScale) {
        Write-Warning ("$($loc.Row): the location name is squeezed to {0:P0} of its width on the door's plate; a shorter name reads better" -f $scale)
    }
}
