"""The check for a newer release (core/update.py): versions compared, the setting, and no request when off."""

from __future__ import annotations

import json

from acr_map_generator.core import update


def test_versions_are_compared_as_numbers():
    assert update.version_key("v0.7.10") == (0, 7, 10)
    assert update.is_newer("0.7.10", "0.7.9")
    assert update.is_newer("v0.8", "0.7.3")
    assert update.is_newer("0.7.3.1", "0.7.3")
    assert not update.is_newer("0.7.3", "0.7.3")
    assert not update.is_newer("v0.7.2", "0.7.3")
    assert not update.is_newer("0.8.0-beta.1", "0.7.3")  # not a plain version: never offered
    assert not update.is_newer("0.8.0", "")  # a source tree without a version: never told


def test_a_newer_release_is_offered(monkeypatch):
    rel = {
        "version": "0.8.0",
        "url": "https://github.com/icq4ever/ACRMapGenerator/releases/tag/v0.8.0",
        "name": "0.8.0",
    }
    monkeypatch.setattr(update, "latest_release", lambda timeout=5.0: rel)
    assert update.check("0.7.3") == {"current": "0.7.3", "latest": "0.8.0", "url": rel["url"], "name": "0.8.0"}
    assert update.check("0.8.0") is None
    monkeypatch.setattr(update, "latest_release", lambda timeout=5.0: None)  # offline
    assert update.check("0.7.3") is None


def test_off_in_settings_asks_nothing(monkeypatch):
    asked = []
    monkeypatch.setattr(update, "latest_release", lambda timeout=5.0: asked.append(1))
    assert update.enabled()
    update.set_enabled(False)
    assert not update.enabled()
    assert update.check("0.7.3") is None and asked == []
    update.set_enabled(True)
    assert update.enabled()


def test_the_release_is_read_from_githubs_answer(monkeypatch):
    class Answer:
        def __init__(self, data):
            self.data = json.dumps(data).encode()

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return self.data

    seen = {}

    def urlopen(req, timeout):
        seen["ua"] = req.get_header("User-agent")
        return Answer(
            {"tag_name": "v0.8.0", "html_url": "https://github.com/x/y/releases/tag/v0.8.0", "name": "v0.8.0"}
        )

    monkeypatch.setattr(update.urllib.request, "urlopen", urlopen)
    assert update.latest_release() == {
        "version": "0.8.0",
        "url": "https://github.com/x/y/releases/tag/v0.8.0",
        "name": "v0.8.0",
    }
    assert seen["ua"] == update.USER_AGENT  # the app's generic one, nothing about the user

    def offline(req, timeout):
        raise OSError("no network")

    monkeypatch.setattr(update.urllib.request, "urlopen", offline)
    assert update.latest_release() is None
