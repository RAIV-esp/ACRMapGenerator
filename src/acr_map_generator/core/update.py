"""Is there a newer release? The app asks GitHub for the project's latest release when it starts (Settings can turn it
off) and shows a link to it when it is newer than the app. Nothing is downloaded or installed; nothing about the user
or their projects is sent: one anonymous request with the app's generic User-Agent.

The latest release is GitHub's "latest": the newest one that is not a draft or a pre-release."""

from __future__ import annotations

import json
import re
import urllib.request

from . import paths
from .registry import USER_AGENT

LATEST = "https://api.github.com/repos/icq4ever/ACRMapGenerator/releases/latest"
SETTING = "check_updates"  # settings.json: false turns the check off (on by default)


def version_key(v: str) -> tuple[int, ...] | None:
    """ "v0.7.3" or "0.7.3" as (0, 7, 3); None for what is not a plain version (a dev build, a tag of another kind)."""
    m = re.fullmatch(r"v?(\d+(?:\.\d+)*)", (v or "").strip())
    return tuple(int(x) for x in m.group(1).split(".")) if m else None


def is_newer(latest: str, current: str) -> bool:
    a, b = version_key(latest), version_key(current)
    if a is None or b is None:
        return False
    n = max(len(a), len(b))
    return a + (0,) * (n - len(a)) > b + (0,) * (n - len(b))


def enabled() -> bool:
    return paths.load_settings().get(SETTING, True) is not False


def set_enabled(on: bool) -> None:
    s = paths.load_settings()
    if on:
        s.pop(SETTING, None)
    else:
        s[SETTING] = False
    paths.save_settings(s)


def latest_release(timeout: float = 5.0) -> dict | None:
    """{"version", "url", "name"} of the latest release, or None (offline, GitHub not answering, no release)."""
    req = urllib.request.Request(LATEST, headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
    except (OSError, ValueError):
        return None
    tag = str(data.get("tag_name") or "")
    url = str(data.get("html_url") or "")
    if not tag or not url.startswith("https://github.com/"):
        return None
    return {"version": tag.lstrip("v"), "url": url, "name": str(data.get("name") or tag)}


def check(current: str | None = None) -> dict | None:
    """{"current", "latest", "url", "name"} when a newer release is out; None when it is not, when the check is off,
    when it cannot be told (a source tree without a version) or when GitHub cannot be reached."""
    current = paths.app_version() if current is None else current
    if not enabled() or version_key(current) is None:
        return None
    rel = latest_release()
    if rel is None or not is_newer(rel["version"], current):
        return None
    return {"current": current, "latest": rel["version"], "url": rel["url"], "name": rel["name"]}
