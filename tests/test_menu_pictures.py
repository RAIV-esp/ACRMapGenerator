"""The menu's own pictures: the location's tile and each stage's art, where they are kept and cropped (#457)."""

import base64
import io
import json
import tomllib

import pytest
from PIL import Image

from acr_map_generator import install, menu_pictures
from acr_map_generator.core import stage as stage_mod
from acr_map_generator.install import menu_preview, stage_spec

STAGE = (  # a stage file that loads: each edit is checked
    'schema = "acrmg/stage"\nversion = 1\n\n[location]\nid = "x"\nname = "X"\ncountry = "ES"\n\n'
    '[stage]\nname = "T"\n\n[route]\nsurface = "GravelHard"\n\n[terrain]\nresolution = 1.0\n'
)


def _project(tmp_path, name="p"):
    project = tmp_path / name
    project.mkdir()
    f = stage_mod.location_file(project)
    f.write_text(stage_mod.location_text({"id": name, "name": "P", "country": "EE"}), encoding="utf-8")
    return project


def test_the_placement_is_held_in_its_range():
    assert menu_pictures.placement(None) == {"zoom": 1.0, "x": 0.5, "y": 0.5}
    assert menu_pictures.placement({"zoom": 20, "x": -1, "y": "a"}) == {"zoom": 8.0, "x": 0.0, "y": 0.5}
    assert menu_pictures.placement({"zoom": 0.2, "x": float("nan")})["zoom"] == 1.0


def test_the_crops_are_the_builders():
    # MenuArt.Placed on a 2400 x 1350 image, zoom 1.5 around (0.7, 0.3): the banner 1600 wide, held inside on the right
    x, y, w, h = menu_pictures.crop(2400, 1350, 1720, 448, {"zoom": 1.5, "x": 0.7, "y": 0.3})
    assert (round(x), round(w)) == (800, 1600) and round(h, 1) == round(1600 * 448 / 1720, 1) and y >= 0
    # the tile, portrait, in a landscape image: the whole height at zoom 1, centred
    x, y, w, h = menu_pictures.crop(2400, 1350, 406, 737, {})
    assert (y, h) == (0, 1350) and round(x + w / 2) == 1200


def test_a_chosen_image_is_kept_as_an_rgb_png_not_too_large(tmp_path):
    src = tmp_path / "photo.jpg"
    Image.new("RGB", (5000, 2500), (10, 120, 30)).save(src)
    dst = menu_pictures.save(tmp_path / "tile.png", src=src)
    with Image.open(dst) as im:
        assert im.format == "PNG" and im.mode == "RGB" and im.size == (3840, 1920)
    # a transparent one drawn by the app (an SVG): its transparent parts black, as the game's pictures are opaque
    buf = io.BytesIO()
    Image.new("RGBA", (40, 20), (255, 0, 0, 0)).save(buf, format="PNG")
    url = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    with Image.open(menu_pictures.save(tmp_path / "a.png", data_url=url)) as im:
        assert im.mode == "RGB" and im.getpixel((0, 0)) == (0, 0, 0)
    with pytest.raises(ValueError):
        menu_pictures.save(tmp_path / "b.png", data_url="data:image/jpeg;base64,AAAA")
    assert menu_pictures.remove(dst) and not menu_pictures.remove(dst)


def test_the_tiles_placement_is_kept_in_the_project_file(tmp_path):
    project = _project(tmp_path)
    f = stage_mod.location_file(project)
    before = f.read_text(encoding="utf-8")
    assert menu_pictures.write_tile(project, 2, 0.25, 0.5)
    loc = stage_mod.read_location(project)
    assert loc["tile_zoom"] == 2.0 and loc["tile_x"] == 0.25 and "tile_y" not in loc
    assert stage_mod.LocationInfo(**loc).tile_zoom == 2.0  # the stage files' [location] takes it
    assert menu_pictures.tile_placement(loc) == {"zoom": 2.0, "x": 0.25, "y": 0.5}
    assert menu_pictures.write_tile(project, 1, 0.5, 0.5)
    assert f.read_text(encoding="utf-8") == before  # the default: the keys go


def test_the_arts_placement_is_kept_in_the_stage_file(tmp_path, monkeypatch):
    f = tmp_path / "ss1.toml"
    f.write_text(STAGE, encoding="utf-8")
    monkeypatch.setattr(stage_mod, "stage_file_for", lambda stage_id: f)
    install.set_road_look("ss1", "Gravel", "greece")
    menu_pictures.write_art("ss1", 1.5, 0.7, 0.5)
    got = tomllib.loads(f.read_text(encoding="utf-8"))["install"]
    assert got == {"road_look": {"Gravel": "greece"}, "art": {"zoom": 1.5, "x": 0.7}}  # the road look stays
    assert stage_mod.InstallConfig.model_validate(got).art == {"zoom": 1.5, "x": 0.7}
    menu_pictures.write_art("ss1", 1, 0.5, 0.5)
    install.set_road_look("ss1", "Gravel", "auto")
    assert f.read_text(encoding="utf-8") == STAGE  # both gone: the table too


def test_install_passes_the_pictures_or_none(tmp_path):
    assert menu_pictures.args("tile", None, {}) == ["-TilePng", "none"]  # not the Stage IR's old copy
    own = tmp_path / "art.png"
    assert menu_pictures.args("art", own, {"zoom": 2, "x": 0.5, "y": 0.25}) == [
        "-ArtPng",
        str(own),
        "-ArtZoom:2.0",
        "-ArtY:0.25",
    ]
    options = {"tile_png": str(tmp_path / "tile.png"), "tile": {"zoom": 1, "x": 0.4, "y": 0.5}}
    args = stage_spec.spec_args(tmp_path, "AcrMgP_SS1", options, out_dir=tmp_path, art=(None, {}))
    assert args[args.index("-TilePng") + 1] == str(tmp_path / "tile.png") and "-TileX:0.4" in args
    assert args[args.index("-ArtPng") + 1] == "none"
    assert "-TilePng" not in stage_spec.spec_args(
        tmp_path, "AcrMgP_SS1", {}, out_dir=tmp_path
    )  # not known: gen-ir-spec's default


def test_the_spec_shows_another_picture(tmp_path):
    own = tmp_path / "art.png"
    own.write_bytes(b"one")
    copy = tmp_path / "copy.png"
    copy.write_bytes(b"one")
    menu = {"ArtPng": str(copy), "ArtZoom": 1.5}
    assert not menu_pictures.spec_changed(menu, "art", own, {"zoom": 1.5})
    assert menu_pictures.spec_changed(menu, "art", own, {"zoom": 2})  # cropped another way
    assert menu_pictures.spec_changed(menu, "art", None, {})  # taken away
    assert menu_pictures.spec_changed({}, "art", own, {})  # put in
    assert not menu_pictures.spec_changed({}, "art", None, {})  # an older spec without: the template's, as now
    own.write_bytes(b"two")
    assert menu_pictures.spec_changed(menu, "art", own, {"zoom": 1.5})  # another image


def test_the_project_and_local_pictures_are_found(tmp_path, monkeypatch):
    from acr_map_generator.export import menu_images

    project = _project(tmp_path, "vissi")
    stage_file = project / "ss1" / "ss1.toml"
    stage_file.parent.mkdir()
    monkeypatch.setattr(menu_images, "LOCAL", tmp_path / "local")
    assert menu_pictures.found("tile", project) is None
    (project / "tile.png").write_bytes(b"x")
    assert menu_pictures.found("tile", project) == (project / "tile.png", "project")
    local = tmp_path / "local" / "locations" / "vissi"
    local.mkdir(parents=True)
    (local / "tile.png").write_bytes(b"x")
    assert menu_pictures.found("tile", project) == (local / "tile.png", "local")  # local/ wins
    assert menu_pictures.art_file(stage_file) == project / "ss1" / "ss1.art.png"
    (project / "ss1" / "ss1.art.png").write_bytes(b"x")
    assert menu_pictures.found("art", project, stage_file)[1] == "project"


def test_the_menu_shows_which_pictures_are_still_the_templates(tmp_path):
    own = {"own": True, "origin": "project", "placement": dict(menu_pictures.DEFAULT)}
    none = {"own": False, "origin": None, "placement": dict(menu_pictures.DEFAULT)}
    p = menu_preview.pictures([{"art": own}, {"art": none}], {"tile_png": None})
    assert p["template"] == ["backdrop", "banner", "lobby", "tile"] and not p["tile"]["own"]
    p = menu_preview.pictures([{"art": own}], {"tile_png": str(tmp_path / "tile.png"), "tile": {"zoom": 2}})
    assert p["template"] == [] and p["tile"]["own"] and p["tile"]["placement"] == {"zoom": 2}
    assert json.dumps(p["slots"])  # sent to the app as they are


def test_spec_options_give_the_projects_tile(tmp_path, monkeypatch):
    project = _project(tmp_path, "vissi")
    monkeypatch.setattr(stage_mod, "project_dir", lambda lid: project)
    loc = {"id": "vissi", "name": "Vissi", "country": "EE", "tile_zoom": 1.5}
    out = stage_spec.spec_options(loc)
    assert out["tile_png"] is None and out["tile"]["zoom"] == 1.5
    (project / "tile.png").write_bytes(b"x")
    assert stage_spec.spec_options(loc)["tile_png"] == str(project / "tile.png")
