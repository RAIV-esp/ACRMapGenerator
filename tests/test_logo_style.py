"""The style of a location's generated menu logo (logo_style.py), kept in the project file's [location]."""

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
    assert logo_style.info(project)["own"].endswith("logo.png")


def test_install_passes_the_style_to_the_builder():
    options = stage_spec.spec_options({"id": "vissi", "name": "Vissi", "country": "EE", "logo_style": "slate-white"})
    assert options["logo_style"] == "slate-white"
