# Menu images

The images a stage shows in the game's menus. The format follows what the acr-extrastages fork will read from a
Stage IR (`menu/logo.png`, `menu/tile.png`, `menu/art.png`). Status: **planned.** The builder implements them after the
first in-game test of the IR mode. Until then it uses a generated logo plate and the template location's pictures.

## What belongs to what

ACR groups stages under a **location** (e.g. "Wales", "Alsace"). A location has a logo and a tile; each stage has its
own artwork. Route map, track map and height profile are always drawn by the builder from the centreline, so they need
no files.

| Image | Belongs to | Menu use | Target size | Notes |
|---|---|---|---|---|
| **logo** | location | logo plate (main menu, track select) | 485 × 218, PNG with transparency | text and emblem only, readable small |
| **tile** | location | portrait card on the main menu | 406 × 737, PNG | key art for the area |
| **art** | stage | stage backdrop 1325 × 922, variant banner 1720 × 448, lobby thumbnail 170 × 100, all cropped from one image | at least 1920 × 1080, landscape PNG | keep the subject centred; no text or logos near the edges |

Any size is accepted. The builder cover-crops each image (centred, aspect kept) to its targets, so leave margins.
Use 8-bit RGB or RGBA PNG, under 1 MB each.

## Where the files live

```
<location>/<location>.acrmg            [location]: id, name (menu text), country (ISO 3166 alpha-2)
<location>/logo.png
<location>/tile.png
<location>/<stage>/<stage>.toml         a stage
<location>/<stage>/<stage>.art.png      its art
```

They sit in the stage's project ([projects.md](projects.md)); a shared project in `examples/<location>/` has the
same layout.

The Stage IR export copies them into `menu/` in each IR folder (implemented). The builder reads `menu/logo.png`
today; tile and art come later. stage.json `menu` records each file's origin. Stages that share a location ship the same logo and
tile. When a file is missing:
- **art**: ACR Map Generator renders one from the stage's terrain (a lit 3D view of the road, later with aerial
  imagery), so every stage has artwork.
- **logo / tile**: the builder's defaults (generated "RALLY <location>" plate, the template location's tile).

## The generated logo's style

Without a `logo.png`, the builder draws the location's logo: a rally plate with "RALLY" and the location's name.
6 · Menu shows it in each of its eleven styles, drawn with the location's name as the builder will (it needs PowerShell
7, as Install does), and keeps the one picked in the project file:

```toml
[location]
logo_style = "petrol-white"  # charcoal-gold (the default), green-gold, navy-white, petrol-white, burgundy-gold, maroon-white,
                             # charcoal-orange, purple-gold, brown-gold, slate-white, orange-white
```

Install passes it to the builder (`gen-ir-spec.ps1 -LogoStyle`); installed stages are out of date until installed
again. A long name is made narrower to fit, never smaller; one squeezed below 80% of its width gets a warning in the
install's log.

## Your own logo

6 · Menu's last tile, the dashed plate **+ Your own image…**, takes an image of your own: PNG, JPG, SVG, BMP, GIF or
TIFF, any size. The app keeps it as the project's `logo.png` (written as PNG; an SVG is drawn 2400 px on its longer
side) and shows it as the builder will draw it:

- **Put it in the plate** (on by default): the image covers the inside of the rally plate, centred, the rest cut off,
  under the frame picked in **Frame** below the preview, one swatch per style (`scripts/location-logo-frame.ps1`). **With the ACRMG band** (on by default)
  keeps the band at the bottom of the plate. In the large preview, drag the image to move it, zoom it with the
  wheel or the slider (from a tenth to 8 times covering the plate) and turn it with the second slider (it stops at 0°;
  the box beside it takes an exact angle). A larger image
  always covers the plate and a smaller one stays inside it. **Background** is the colour around a smaller image and
  behind transparent parts (**Plate colour**: the style's). **Reset** puts the image back, centred, covering the
  plate, unturned. **Write RALLY and the name** puts the generated logo's text over it, in white (with its shadow) or
  black; **Text up / down** moves it.
- Off: the image is fitted into the menu's 485 × 218 logo as it is (`scripts/location-logo-png.ps1`: a white
  background touching the border is cleared, the rest cropped to what is drawn and scaled to fit), for an image that
  is a logo already. The styles are not used.

They are kept in the project file, written only when not the default:

```toml
[location]
logo_frame = false  # an own logo.png fitted as it is, not put in the plate
logo_tag = false    # an own logo.png put in the plate without its ACRMG band
logo_zoom = 1.5     # the image's size, 1 covering the plate (0.1 to 8)
logo_x = -0.25      # its centre moved right, by a share of the plate's inside width (left when negative)
logo_y = 0.1        # its centre moved down, by a share of the inside's height
logo_rotate = -12.0 # turned clockwise, in degrees (anticlockwise when negative)
logo_background = "#ffffff"  # behind it (default: the style's plate colour)
logo_text = true    # "RALLY" and the location's name over it
logo_text_colour = "black"  # white (the default) or black
logo_text_y = -20.0 # the text moved down, pixels of the 800 x 352 plate (up when negative)
```

Clicking a style's tile uses that style's generated plate instead; the image stays in the project, with its frame and
options, and clicking its tile uses it again (`logo_own = false` while a style is used over it; the frame is
`logo_frame_style`). **Remove** takes the image away and the generated plate is used again. Any change marks installed stages out of date
until installed again.

A `logo.png` in `local/` (below) wins over the project's: 6 · Menu says so, and it is taken away by hand.

### My templates

**Save as my template…** over the large preview keeps the image, its frame and how it is shown (every option
above) under a name, to use again for other locations. Templates are the app's, not a project's: they are kept in
`logo-templates/<name>/` in the app data folder (`logo.png`, `template.json` and `preview.png`, the menu's logo as it
was saved) and listed after the styles in every project. Clicking one copies its image into the project as
`logo.png` and writes its style and options into the project file, in place of an own image already there; it can be
moved and changed from there as any own image. The **×** on a template's tile deletes it; projects that used it keep
their `logo.png`.

## Rally plates on the cars

The game puts each location's banners on the cars: a wide banner beside the race number on the door's plate
(800 × 240) and a round sticker (800 × 352). Install draws them for your location in the logo's style, with RALLY and
the location's name (the builder's `scripts/rally-plates.ps1`): the round one is the generated logo at full size, and
the wide one has the style's map, an ACRMG tab at the top left and the text on the left. An own logo does not change
them, but each can have an image of its own, chosen apart from the logo (below).

6 · Menu shows the door plate under the logo. **Border in the style's rim colour** (on by default) frames the wide
banner; off, the map runs to its edges. It is kept in the project file only when off:

```toml
[location]
plate_border = false  # the door's rally plate banner without its border
```

### Your own images on the plates

Under the door plate and the round sticker, **+ Your own image…** puts an image of your own (PNG, JPG, SVG, BMP, GIF
or TIFF) on the **door banner** or on the **round sticker**, each apart from the logo and from the other. It is kept
in the project's folder, as `plate.png` or `sticker.png`, and copied into the Stage IR's `menu/` folder on export.

Both are moved and zoomed on the picture above, as the logo is: drag the image, the wheel or the slider zooms it,
Turn rotates it, and the options are the logo's: **With the ACRMG band** (on the door banner, the ACRMG tab at the top
left), **Write RALLY and the name** in white or black text, **Text up / down**, **Background** behind the image's
transparent parts and **Frame**, the style whose plate and rim colours it is drawn in (by default the logo's).

- The **door banner**'s image covers the banner (800 × 240), with the border in the frame's rim colour when
  **Border in the style's rim colour** is on.
- The **round sticker**'s image is put in the plate, as an own logo is; with **Put it in the plate** off it is fitted
  as it is (800 × 352), without band or text.

They are kept in the project file's `[location]`, `sticker_*` and `plate_*` keys beside the logo's `logo_*` ones (only
those that differ from the defaults):

```toml
[location]
plate_style = "navy-white"  # the frame of the door's wide banner
plate_text = true
plate_y = 0.0555
sticker_frame = false
```

Remove takes the image away: the style's banner is drawn again.

Stages installed before the plates, or with another border, style or image, show as out of date until installed again.

## Local-only images

Images you may use privately but not publish, such as an event's real rally plate with its organiser and
federation marks, go in `local/` in the app data folder, outside every project:

```
local/locations/<location>/logo.png
local/locations/<location>/tile.png
local/locations/<location>/<stage>.art.png
```

`local/` wins over the project's files. The IR marks such images with `"origin": "local"`, so a public release
bundle leaves them out. Never put them in `examples/`; the content guard only accepts images that can be shared under
CC BY-SA.

## Locations and events

A location can be a region ("Corsica") or an event-style grouping ("Japan 2026"). Name it after **places and years
only**. Event names and logos such as "Rally Japan", "Tour de Corse" or "WRC" are trademarks. Don't use their names as
location names, and never their official logos or artwork. A generated plate or your own design in the event's spirit
is fine.

## Rights

Images in a location's folder are stage data, licensed **CC BY-SA 4.0** like the stage files when shared. Only submit images
you may license that way:
- your own drawings, renders and photos;
- renders made with this tool from open data (credit the data: IGN, OSM; see [licensing.md](licensing.md));
- openly licensed images that allow CC BY-SA reuse, with their credit in the location/stage file.

Not allowed: game art or screenshots of game assets, official event or manufacturer logos, photos from the web without
a compatible licence.
