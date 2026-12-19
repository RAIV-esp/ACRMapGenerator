"""The style of a location's generated menu logo (logo_style.py), kept in the project file's [location]."""

import shutil
from pathlib import Path

import pytest

from acr_map_generator import logo_style
from acr_map_generator.core import stage as stage_mod
from acr_map_generator.install import stage_spec

ASSETS = Path(__file__).resolve().parents[1] / "builder" / "assets" / "rally-plate"


def test_every_style_has_its_background_in_the_builder():
    assert {p.name for p in ASSETS.glob("banner-round-*.png")} == {f"banner-round-{s}.png" for s in logo_style.STYLES}
    assert logo_style.DEFAULT in logo_style.STYLES


def test_the_style_of_a_location():
    assert logo_style.style({}) == logo_style.DEFAULT
    assert logo_style.style({"logo_style": "petrol-white"}) == "petrol-white"
    with pytest.raises(ValueError, match="mars"):
        logo_style.style({"logo_style": "mars"})


def test_the_choice_is_kept_in_the_project_file(tmp_path):
    project = tmp_path / "vissi"
    project.mkdir()
    f = stage_mod.location_file(project)
    f.write_text(stage_mod.location_text({"id": "vissi", "name": "Vissi", "country": "EE"}), encoding="utf-8")
    before = f.read_text(encoding="utf-8")
    assert logo_style.read(project) == logo_style.DEFAULT
    assert logo_style.write(project, "navy-white")
    assert logo_style.read(project) == "navy-white"
    assert logo_style.write(project, "green-gold")
    assert f.read_text(encoding="utf-8").count("logo_style = ") == 1
    assert not logo_style.write(project, "green-gold")  # no change
    loc = stage_mod.read_location(project)
    assert stage_mod.LocationInfo(**loc).logo_style == "green-gold"  # the stage files' [location] takes it
    assert logo_style.write(project, logo_style.DEFAULT)
    assert f.read_text(encoding="utf-8") == before  # the default: the key goes
    with pytest.raises(ValueError):
        logo_style.write(project, "mars")


def test_info_shows_an_unknown_choice_as_the_default(tmp_path):
    project = tmp_path / "p"
    project.mkdir()
    stage_mod.location_file(project).write_text(
        '[location]\nid = "p"\nname = "P"\nlogo_style = "mars"\n', encoding="utf-8"
    )
    i = logo_style.info(project)
    assert i["choice"] == logo_style.DEFAULT and "mars" in i["error"] and i["own"] is None
    (project / "logo.png").write_bytes(b"png")
    i = logo_style.info(project)
    assert i["own"].endswith("logo.png") and i["own_where"] == "project" and i["own_key"]
    assert i["frame"] and i["tag"]
    assert logo_style.remove_own(project) and logo_style.info(project)["own"] is None
    assert not logo_style.remove_own(project)


@pytest.mark.skipif(shutil.which("pwsh") is None, reason="needs PowerShell 7, as Install does")
def test_an_own_image_is_kept_as_the_projects_logo_png(tmp_path):
    from PIL import Image

    src = tmp_path / "mine.jpg"
    Image.new("RGB", (300, 120), (200, 30, 30)).save(src)
    project = tmp_path / "p"
    project.mkdir()
    dst = logo_style.save_own(project, src)
    assert dst == project / "logo.png" and not (project / "logo.png.part").exists()
    with Image.open(dst) as im:
        assert im.format == "PNG" and im.size == (300, 120)
    builder = Path(__file__).parents[1] / "builder"
    for opts in ({}, {"frame": False}, {"style": "navy-white", "tag": False}):
        assert logo_style.own_preview(builder, dst, **opts).startswith("data:image/png;base64,")


def test_how_an_own_logo_is_shown_is_kept_in_the_project_file(tmp_path):
    project = tmp_path / "p"
    project.mkdir()
    f = stage_mod.location_file(project)
    f.write_text('[location]\nid = "p"\nname = "P"\ncountry = "EE"\n\n[install]\nedge_posts = true\n', encoding="utf-8")
    before = f.read_text(encoding="utf-8")
    assert logo_style.read_frame(project) == {"frame": True, "tag": True}
    assert logo_style.write_frame(project, True, False)
    assert logo_style.read_frame(project) == {"frame": True, "tag": False}
    assert logo_style.write(project, "navy-white") and logo_style.write_frame(project, False, False)
    assert logo_style.read_frame(project) == {"frame": False, "tag": False} and logo_style.read(project) == "navy-white"
    assert "[install]\nedge_posts = true" in f.read_text(encoding="utf-8")
    assert logo_style.write_frame(project, True, True) and logo_style.write(project, logo_style.DEFAULT)
    assert f.read_text(encoding="utf-8") == before


def test_install_sees_an_own_logo_put_in_or_taken_away(tmp_path):
    from acr_map_generator.install.status import logo_changed

    own = tmp_path / "logo.png"
    own.write_bytes(b"one")
    copy = tmp_path / "ir-logo.png"
    copy.write_bytes(b"one")
    assert not logo_changed({"GenLogo": True}, None)
    assert logo_changed({"GenLogo": True}, own)  # put in
    assert logo_changed({"LogoPng": str(copy)}, None)  # taken away
    assert not logo_changed({"LogoPng": str(copy)}, own)
    own.write_bytes(b"two")
    assert logo_changed({"LogoPng": str(copy)}, own)  # another image
    assert not logo_changed({"Logo": "Sweden"}, own)  # a vanilla row given by hand
    copy.write_bytes(b"two")
    framed = {"LogoPng": str(copy), "LogoFrame": True, "LogoTag": True, "LogoStyle": "navy-white"}
    opts = {"logo_frame": True, "logo_tag": True, "logo_style": "navy-white"}
    assert not logo_changed(framed, own, opts)
    assert logo_changed(framed, own, {**opts, "logo_tag": False})
    assert logo_changed(framed, own, {**opts, "logo_style": "slate-white"})
    assert logo_changed(framed, own, {**opts, "logo_frame": False})
    assert not logo_changed({"LogoPng": str(copy)}, own, {**opts, "logo_frame": False, "logo_style": "slate-white"})


def test_install_passes_how_an_own_logo_is_shown():
    loc = {"id": "vissi", "name": "Vissi", "country": "EE"}
    o = stage_spec.spec_options(loc)
    assert o["logo_frame"] and o["logo_tag"]
    o = stage_spec.spec_options({**loc, "logo_tag": False})
    assert not o["logo_tag"]
    assert not stage_spec.spec_options({**loc, "logo_frame": False})["logo_frame"]


def test_install_passes_the_style_to_the_builder():
    options = stage_spec.spec_options({"id": "vissi", "name": "Vissi", "country": "EE", "logo_style": "slate-white"})
    assert options["logo_style"] == "slate-white"
