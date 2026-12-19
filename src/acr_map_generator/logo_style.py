"""The style of a location's generated logo in the game's menu: the builder's rally plate (scripts/menu-location-logos.ps1)
drawn on one of its backgrounds, builder/assets/rally-plate/banner-round-<style>.png, with "RALLY" and the location's
name. A location with a logo.png of its own (export.menu_images) shows that instead, whatever the style.

The choice is the project's, saved as [location] logo_style in its file; without one, DEFAULT. Install passes it to the
builder (gen-ir-spec.ps1 -LogoStyle).
"""

from __future__ import annotations

import base64
import json
import re
import subprocess
import tempfile
import tomllib
from pathlib import Path

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

DEFAULT = "charcoal-gold"
# style -> its name in English (the app's locales name them too: menu.logo.style.<style>); the order the app shows
STYLES: dict[str, str] = {
    "charcoal-gold": "Charcoal and gold",
    "green-gold": "Green and gold",
    "navy-white": "Navy and white",
    "petrol-white": "Petrol and white",
    "burgundy-gold": "Burgundy and gold",
    "maroon-white": "Maroon and white",
    "charcoal-orange": "Charcoal and orange",
    "purple-gold": "Purple and gold",
    "brown-gold": "Brown and gold",
    "slate-white": "Slate and white",
    "orange-white": "Orange and white",
}


def check(choice: str) -> str:
    """A choice as kept: one of STYLES; ValueError otherwise."""
    if choice in STYLES:
        return choice
    raise ValueError(f"logo style {choice!r}: one of {', '.join(STYLES)}")


def style(location: dict) -> str:
    """The style a location's logo gets: its [location] logo_style, or DEFAULT."""
    return check(location.get("logo_style") or DEFAULT)


def read(project: Path) -> str:
    """The project file's [location] logo_style (DEFAULT without one)."""
    from .core.stage import location_file

    path = location_file(project)
    if not path.is_file():
        return DEFAULT
    loc = tomllib.loads(path.read_text(encoding="utf-8")).get("location") or {}
    return str(loc.get("logo_style") or DEFAULT)


def write(project: Path, choice: str) -> bool:
    """Keep the choice in the project file's [location] (DEFAULT: the key goes); True when the file changed."""
    from .core.stage import location_file

    choice = check(choice)
    path = location_file(project)
    if not path.is_file():
        raise FileNotFoundError(f"{path}: no project file: save the project first")
    text = path.read_text(encoding="utf-8")
    head, sep, rest = text.partition("[location]\n")
    if not sep:
        raise ValueError(f"{path}: no [location] table")
    end = re.search(r"(?m)^\[", rest)  # the next table
    body, tail = (rest[: end.start()], rest[end.start() :]) if end else (rest, "")
    body = re.sub(r"(?m)^logo_style = .*\n", "", body)
    if choice != DEFAULT:
        line = f'logo_style = "{choice}"  # the generated menu logo\'s style (default: {DEFAULT})\n'
        body = re.sub(r"(?m)^(country = .*\n)", lambda m: m.group(1) + line, body, count=1)
        if line not in body:
            body = body.rstrip("\n") + "\n" + line + ("\n" if tail else "")
    new = head + sep + body + tail
    if new == text:
        return False
    path.write_text(new, encoding="utf-8", newline="\n")
    return True


def own_logo(project: Path) -> Path | None:
    """The location's own logo.png, as the Stage IR export takes it (export.menu_images): local/ first, then the
    project folder. With one, the style is not used."""
    from .export.menu_images import LOCAL

    for p in (LOCAL / "locations" / project.name / "logo.png", project / "logo.png"):
        if p.is_file():
            return p
    return None


def info(project: Path | None) -> dict:
    """For the app: the choice (a choice the app does not know, the project file edited by hand, is shown as DEFAULT
    with the error; Install refuses it), every style and whether the location has a logo of its own."""
    choice = read(project) if project is not None else DEFAULT
    try:
        check(choice)
        error = None
    except ValueError as e:
        choice, error = DEFAULT, str(e)
    own = own_logo(project) if project is not None else None
    return {"choice": choice, "default": DEFAULT, "error": error, "styles": STYLES, "own": str(own) if own else None}


def previews(builder: Path, name: str) -> dict[str, str]:
    """Each style's logo with this location name, as the builder draws it (scripts/menu-location-logos.ps1, run once
    for all of them): style -> PNG data URL. Needs PowerShell 7 (pwsh), as Install does."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        specs = tmp_dir / "specs"
        specs.mkdir()
        for s in STYLES:
            spec = {"Location": {"Row": s, "Name": name, "GenLogo": True, "LogoStyle": s}}
            (specs / f"{s}.json").write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        out = tmp_dir / "out"
        run = subprocess.run(
            ["pwsh", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File",
             str(builder / "scripts" / "menu-location-logos.ps1"), "-Specs", str(specs), "-Out", str(out)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW,
        )  # fmt: skip
        if run.returncode != 0:
            raise RuntimeError(f"menu-location-logos.ps1 failed: {(run.stderr or run.stdout).strip()[-400:]}")
        return {
            s: "data:image/png;base64," + base64.b64encode((out / f"{s}.png").read_bytes()).decode("ascii")
            for s in STYLES
            if (out / f"{s}.png").is_file()
        }
