"""The style of a location's generated logo in the game's menu: the builder's rally plate (scripts/menu-location-logos.ps1)
drawn on one of its backgrounds, builder/assets/rally-plate/banner-round-<style>.png, with "RALLY" and the location's
name. A location with a logo.png of its own (export.menu_images) shows that instead: put in the plate of the style
(scripts/location-logo-frame.ps1, with or without the ACRMG band), or fitted as it is (scripts/location-logo-png.ps1).

The choices are the project's, saved in its file's [location]: logo_style (without one, DEFAULT), logo_frame and
logo_tag (written only when false; both on by default). Install passes them to the builder (gen-ir-spec.ps1
-LogoStyle, -LogoFrame, -LogoNoTag).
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


def frame_options(location: dict) -> dict:
    """How an own logo is shown: frame (put in the plate) and tag (with its ACRMG band), from [location] logo_frame
    and logo_tag; both on without them."""
    return {"frame": location.get("logo_frame", True) is not False, "tag": location.get("logo_tag", True) is not False}


def _location(project: Path) -> dict:
    from .core.stage import location_file

    path = location_file(project)
    if not path.is_file():
        return {}
    return tomllib.loads(path.read_text(encoding="utf-8")).get("location") or {}


def read_frame(project: Path) -> dict:
    """The project file's frame_options."""
    return frame_options(_location(project))


def read(project: Path) -> str:
    """The project file's [location] logo_style (DEFAULT without one)."""
    return str(_location(project).get("logo_style") or DEFAULT)


def write(project: Path, choice: str) -> bool:
    """Keep the choice in the project file's [location] (DEFAULT: the key goes); True when the file changed."""
    choice = check(choice)
    line = f'logo_style = "{choice}"  # the generated menu logo\'s style (default: {DEFAULT})\n'
    return _set(project, {"logo_style": None if choice == DEFAULT else line})


def write_frame(project: Path, frame: bool, tag: bool) -> bool:
    """Keep frame_options in the project file's [location] (on: the key goes); True when the file changed."""
    return _set(
        project,
        {
            "logo_frame": None
            if frame
            else "logo_frame = false  # an own logo.png fitted as it is, not put in the plate\n",
            "logo_tag": None
            if tag
            else "logo_tag = false  # an own logo.png put in the plate without its ACRMG band\n",
        },
    )


def _set(project: Path, lines: dict[str, str | None]) -> bool:
    """Each key's line in the project file's [location], after its country (None: the key goes); True when the file
    changed."""
    from .core.stage import location_file

    path = location_file(project)
    if not path.is_file():
        raise FileNotFoundError(f"{path}: no project file: save the project first")
    text = path.read_text(encoding="utf-8")
    head, sep, rest = text.partition("[location]\n")
    if not sep:
        raise ValueError(f"{path}: no [location] table")
    end = re.search(r"(?m)^\[", rest)  # the next table
    body, tail = (rest[: end.start()], rest[end.start() :]) if end else (rest, "")
    for key, line in lines.items():
        body = re.sub(rf"(?m)^{key} = .*\n", "", body)
        if line is not None:
            body = re.sub(r"(?m)^(country = .*\n)", lambda m, line=line: m.group(1) + line, body, count=1)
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
    with the error; Install refuses it), every style and the location's own logo if it has one: its file and where it
    is ("project": the app put it there and can take it away; "local": put there by hand, private)."""
    choice = read(project) if project is not None else DEFAULT
    try:
        check(choice)
        error = None
    except ValueError as e:
        choice, error = DEFAULT, str(e)
    own = own_logo(project) if project is not None else None
    opts = read_frame(project) if project is not None else frame_options({})
    where = None if own is None else ("project" if own.parent == project else "local")
    return {
        "choice": choice,
        "default": DEFAULT,
        "error": error,
        "styles": STYLES,
        "own": str(own) if own else None,
        "own_where": where,
        "own_key": own_key(own, choice, opts) if own else None,
        **opts,
    }


def own_key(own: Path, choice: str, opts: dict) -> str:
    """What the own logo's preview is drawn from: the image's time, the style and the frame options."""
    return f"{own.stat().st_mtime}|{choice}|{opts['frame']}|{opts['tag']}"


def _pwsh(args: list[str], what: str) -> None:
    run = subprocess.run(
        ["pwsh", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW,
    )  # fmt: skip
    if run.returncode != 0:
        raise RuntimeError(f"{what} failed: {(run.stderr or run.stdout).strip()[-400:]}")


def save_own(project: Path, src: Path) -> Path:
    """The image chosen as the location's own logo, kept as <project>/logo.png (any format System.Drawing reads, as
    the builder does, written as PNG). It is shared with the project's stages, as their files are."""
    dst = project / "logo.png"
    tmp = project / "logo.png.part"
    _pwsh(
        ["-Command", "& { param($i, $o) Add-Type -AssemblyName System.Drawing; $b = [System.Drawing.Bitmap]::new($i); "
         "$b.Save($o, [System.Drawing.Imaging.ImageFormat]::Png); $b.Dispose() }", str(src), str(tmp)],
        "reading the image",
    )  # fmt: skip
    tmp.replace(dst)
    return dst


def remove_own(project: Path) -> bool:
    """Take the project's own logo.png away (the styles are used again); True when there was one."""
    p = project / "logo.png"
    if p.is_file():
        p.unlink()
        return True
    return False


def own_preview(builder: Path, own: Path, style: str = DEFAULT, frame: bool = True, tag: bool = True) -> str:
    """The own logo as the builder makes the menu's 485x218 logo of it: put in the plate of the style
    (scripts/location-logo-frame.ps1) or fitted as it is (scripts/location-logo-png.ps1). A PNG data URL."""
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "logo.png"
        if frame:
            args = ["-File", str(builder / "scripts" / "location-logo-frame.ps1"), "-Style", check(style)]
            args += [] if tag else ["-NoTag"]
        else:
            args = ["-File", str(builder / "scripts" / "location-logo-png.ps1")]
        _pwsh([*args, "-In", str(own), "-Out", str(out)], "drawing the logo")
        return "data:image/png;base64," + base64.b64encode(out.read_bytes()).decode("ascii")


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
