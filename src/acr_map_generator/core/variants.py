"""The stage's other ways to drive it ([[variants]], core.stage.StageVariant): where their points fall on the road, the
checks, and the app's editing of them (1 · Route, Variants). export/variants.py builds them, by the same rules."""

from __future__ import annotations

import tomllib

import numpy as np

from .placement import MIN_AFTER_STOP_M, MIN_RUN_UP_M, TimingPlan

MIN_LENGTH = 200.0  # m from start to finish
STOP_ROOM = (
    140.0  # m after the finish that the stop zone needs without a stop of its own (Hafren South: 125 m after it)
)
KEYS = ("name", "label", "reverse", "start", "splits", "finish", "stop")  # what the app changes; pacenotes: by hand


def filled(at: dict[str, float], main: TimingPlan, length: float, room: tuple[float, float], reverse: bool) -> dict:
    """A variant's points {start, split 1.., finish, stop: m along the road as it is driven}, in order of driving, with what it
    does not say: the full stage's own points (main), or, driven the other way, the opposite ones, moved onto the road
    (room: the part of it built, the same way) when there is too little before the start or after the finish."""
    lo, hi = room
    at = dict(at)
    if "start" not in at:
        at["start"] = max(length - main.finish, lo + MIN_RUN_UP_M) if reverse else main.start
    if "finish" not in at:
        if reverse:
            at["finish"] = min(length - main.start, hi - (MIN_AFTER_STOP_M if "stop" in at else STOP_ROOM))
            if "stop" in at:
                at["finish"] = min(at["finish"], at["stop"] - MIN_AFTER_STOP_M)
        else:
            at["finish"] = main.finish
            if "stop" not in at and main.stop is not None:
                at["stop"] = main.stop
    names = ["start", *(n for n in at if n.startswith("split")), "finish", *(["stop"] if "stop" in at else [])]
    return {n: at[n] for n in names}


def problem(at: dict[str, float], room: tuple[float, float], reverse: bool) -> str | None:
    """What keeps a variant with these points (filled) from being built, or None."""
    lo, hi = room
    start, finish, stop = at["start"], at["finish"], at.get("stop")
    order = list(at.items())
    if any(b[1] <= a[1] for a, b in zip(order, order[1:])):
        got = ", ".join(f"{n} {m:.0f} m" for n, m in order)
        way = "from the route's end" if reverse else "along the route"
        return f"timing points out of order {way} ({got})"
    if finish - start < MIN_LENGTH:
        return f"{finish - start:.0f} m from start to finish (at least {MIN_LENGTH:.0f})"
    if start - lo < MIN_RUN_UP_M - 1e-6:
        return f"only {max(start - lo, 0):.0f} m of the stage's road before its start (need {MIN_RUN_UP_M:.0f})"
    left = hi - (finish if stop is None else stop)
    need = STOP_ROOM if stop is None else MIN_AFTER_STOP_M
    if left < need - 1e-6:
        last = "finish" if stop is None else "stop"
        return f"only {max(left, 0):.0f} m of the stage's road after its {last} (need {need:.0f})"
    return None


def _toml(v) -> str:
    import json

    return ("true" if v else "false") if isinstance(v, bool) else json.dumps(v, ensure_ascii=False)


def _point(p) -> str:
    note = f", note = {_toml(p.note)}" if getattr(p, "note", "") else ""
    return f"{{ lat = {p.lat:.7f}, lon = {p.lon:.7f}{note} }}"


def set_text(text: str, variants: list[dict]) -> str:
    """Stage-file text with these [[variants]] ([]: none), checked as the build checks them. Each {name?, label, reverse,
    start, splits, finish, stop} (points {lat, lon}); one without a name gets one. A variant's calls changed by hand
    (pacenotes) stay with its name."""
    from ..process.route_import import replace_blocks
    from .stage import MAX_VARIANTS, StageError, StageVariant

    old = tomllib.loads(text).get("variants") or []
    if len(variants) > MAX_VARIANTS:
        raise StageError(f"at most {MAX_VARIANTS} variants besides the full stage")
    calls = {v.get("name"): v["pacenotes"] for v in old if v.get("pacenotes")}
    taken = {v["name"] for v in variants if v.get("name")}
    block = ""
    for v in variants:
        v = {k: v[k] for k in KEYS if v.get(k) is not None}
        if not v.get("name"):
            base = "reverse" if v.get("reverse") else "short"
            v["name"] = next(n for n in (base, *(f"{base}_{i}" for i in range(2, 9))) if n not in taken)
            taken.add(v["name"])
        try:
            cfg = StageVariant(**v, pacenotes=calls.get(v["name"], []))
        except ValueError as e:
            raise StageError(f"[[variants]]: {e}") from None
        block += f"[[variants]]\nname = {_toml(cfg.name)}\n"
        if cfg.label.strip():
            block += f"label = {_toml(cfg.label.strip())}\n"
        if cfg.reverse:
            block += "reverse = true\n"
        for k in ("start", "finish", "stop"):
            if (p := getattr(cfg, k)) is not None:
                block += f"{k} = {_point(p)}\n"
        if cfg.splits:
            block += f"splits = [{', '.join(_point(p) for p in cfg.splits)}]\n"
        block += "\n"
        for e in cfg.pacenotes:
            block += "[[variants.pacenotes]]\n"
            block += "".join(f"{k} = {_toml(x)}\n" for k, x in e.model_dump(mode="json", exclude_unset=True).items())
            block += "\n"
    if block:
        block = "# Other ways to drive the stage, beside it in the game's menu (docs/stage-format.md)\n" + block
    elif not old:
        return text
    return replace_blocks(text, {"variants": block})


def view(variants, coords: list, marks: list[dict], crs: str) -> list[dict]:
    """The variants on the stage's line as drawn (coords: [[lon, lat]]; marks: its placemarks), for the app's map: each
    with its points ([lon, lat], the ones it does not say too: `given` names those it does), length, line, and what
    keeps it from being built (`error`). Only a first look: the build places them on the road it measures."""
    from pyproj import Transformer

    from ..export.stage_ir import RUN_OUT, RUN_UP, kept_road
    from .placement import MAX_OFF_M, project

    t = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    xy = np.column_stack(t.transform(*np.array(coords, dtype=float).T))
    xy = xy[np.r_[True, np.hypot(*np.diff(xy, axis=0).T) > 1e-6]]
    s = np.r_[0.0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]
    length = float(s[-1])

    def on_line(lon: float, lat: float) -> tuple[float, float]:
        m, d = project(np.array([t.transform(lon, lat)]), xy, s)
        return float(m[0]), float(d[0])

    main = {m["timing"]: on_line(m["lon"], m["lat"])[0] for m in marks if m["timing"] in ("start", "finish", "stop")}
    plan = TimingPlan(main.get("start", min(RUN_UP, length / 2)), [], main.get("finish"), main.get("stop"))
    if plan.finish is None:
        plan.finish = length - RUN_OUT if length - RUN_OUT > plan.start + RUN_OUT else length
    s0, s1 = kept_road(length, plan.start, plan.finish, "start" in main, plan.stop)

    out = []
    for v in variants:

        def way(m: float, reverse=v.reverse) -> float:  # along the route <-> along the way it is driven
            return length - m if reverse else m

        def lonlat(m: float) -> list[float]:
            x, y = np.interp(m, s, xy[:, 0]), np.interp(m, s, xy[:, 1])
            return [round(float(c), 7) for c in t.transform(x, y, direction="INVERSE")]

        given = {"start": v.start, **{f"split {i + 1}": p for i, p in enumerate(v.splits)}, "finish": v.finish}
        given = {n: on_line(p.lon, p.lat) for n, p in {**given, "stop": v.stop}.items() if p is not None}
        room = (way(s1), way(s0)) if v.reverse else (s0, s1)
        at = filled({n: way(m) for n, (m, _) in given.items()}, plan, length, room, v.reverse)
        far = [f"its {n} is {d:.0f} m from the road" for n, (_, d) in given.items() if d > MAX_OFF_M]
        a, b = sorted((way(at["start"]), way(at["finish"])))
        inner = s[(s > a) & (s < b)]
        line = [lonlat(m) for m in (a, *inner, b)]
        out.append(
            {
                "name": v.name,
                "label": v.label,
                "title": v.title,
                "reverse": v.reverse,
                "length_m": round(at["finish"] - at["start"], 1),
                "points": {n: lonlat(way(m)) for n, m in at.items()},
                "given": list(given),
                "line": line[::-1] if v.reverse else line,
                "error": far[0] if far else problem(at, room, v.reverse),
            }
        )
    return out
