"""The replay's TV cameras beside the road, placed so the car stays in sight: <Stage IR>/replay/cameras.json, read by the
builder (builder/docs/stage-ir.md, "replay cameras"; what it does not find there it places by the ground alone).

Each camera films one stretch of the road, from where the one before hands over to where the next one takes it. Where the
cameras stand and where they hand over is chosen together, over the whole road:

1. Sight: the Stage IR as built on a grid of CELL m near the road: the top of what stands on the ground (collision.glb, then
   the houses, walls, rocks and bushes of `objects`, each as large as its mesh in render/objects.glb) and the trees' crowns
   with the air below them. A camera sees the car where the straight line between them meets neither.
2. Places: on both sides of the road every STEP m, at the OUT_M distances and OVER_ROAD_M heights, clear of every part of
   the road and, as far as there is a choice, of what stands there.
3. The choice: the stretches and cameras with the least cost over the road (dynamic programming over its STEP m points):
   the metres of road the camera in use does not see, then how usual the camera is. The usual is that of the game's own
   stages (1250 cameras measured): a camera per 150 m of road, 6 m from the centre line, 2 m up, 40 % into its stretch.

Distances along the road are on the Stage IR's gates[].distance scale."""

from __future__ import annotations

import json
import struct
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

from .mesh_ground import MeshGround

SCHEMA = "replay_cameras/1"
FILE = "replay/cameras.json"  # in the Stage IR's folder

CAR_M = 1.0  # the point of the car that is looked for, over the road
STEP = 10.0  # m of road between the places tried, and between the hand-overs tried
USUAL_M, SHORTEST_M, LONGEST_M = 150.0, 70.0, 260.0  # m of road per camera
USUAL_PLACE, PLACE_FROM, PLACE_TO = 0.4, 0.15, 0.75  # where in its stretch a camera stands, as a part of it
FROM_CENTRE_M, CLEAR_M = 6.0, 2.0  # from the centre line; beyond the edge of any part of the road, at least
OUT_M = (0.0, -1.5, 2.0, 4.5, 8.0)  # further out than that (nearer: where CLEAR_M leaves room)
OVER_ROAD_M, OVER_GROUND_M = (2.0, 3.5, 5.0), 1.5  # the lens over the road, and over the ground it stands on at least
GROUND_TO = 12.0  # m over the road: no camera stands on ground higher than this
# what a camera costs besides the metres it does not see, in the same metres
LENGTH_COST = 20.0  # 100 m of road more or less than USUAL_M (by the square)
PLACE_COST = 20.0  # the whole stretch away from USUAL_PLACE
OUT_COST, HEIGHT_COST = 0.5, 1.0  # per metre further out or nearer, and higher
DROP_COST, DROP_M = 1.0, 5.0  # per metre the ground is below the road (the camera is in the air there), to DROP_M
BLOCKED_COST = 150.0  # in a tree or a wall: only where the road has no other place for long

CELL = 1.0  # m: the grid of what stands beside the road
BAND_M = 60.0  # m from the road the grid reaches; beyond it nothing is seen
TILE = 64  # cells along a side of the blocks the grid is kept in
ROOM_M = 0.5  # nothing nearer above or below a camera than this
LOW_M = 0.6  # what is lower than this hides nothing (grass, small stones)
CHUNK = 1_000_000  # points looked up in the grid at a time
GAP_M = 10.0  # m of road out of sight that are worth a line


def _glb(path: Path) -> tuple[dict, memoryview]:
    """A .glb's JSON and its binary chunk."""
    data = path.read_bytes()
    n = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20 : 20 + n]), memoryview(data)[28 + n :]


def _read(gltf: dict, blob: memoryview, accessor: int) -> np.ndarray:
    a = gltf["accessors"][accessor]
    at = gltf["bufferViews"][a["bufferView"]].get("byteOffset", 0) + a.get("byteOffset", 0)
    vec = 3 if a["type"] == "VEC3" else 1
    out = np.frombuffer(blob, np.float32 if a["componentType"] == 5126 else np.uint32, a["count"] * vec, at)
    return out.reshape(-1, vec)


class _Road:
    """The Stage IR's road by distance: its centre line (road_line: x, y, z, width, evenly spaced) and its measured edges
    (the gates'), which are not always half its width from the line."""

    def __init__(self, ir: dict):
        self.line, self.length = np.array(ir["road_line"], float), ir["total_distance_m"]
        self.s = np.linspace(0, self.length, len(self.line))
        self.tree = cKDTree(self.line[:, [0, 2]])
        at = [g["distance"] for g in ir["gates"]]
        self.edges = {
            side: np.column_stack([np.interp(self.s, at, [g[name][k] for g in ir["gates"]]) for k in (0, 2)])
            for side, name in ((1, "right"), (-1, "left"))
        }
        self.edge_tree = cKDTree(np.vstack(list(self.edges.values())))

    def at(self, s) -> np.ndarray:
        """x, y, z, width at s."""
        return np.column_stack([np.interp(s, self.s, c) for c in self.line.T])

    def right(self, s) -> np.ndarray:
        """Unit vectors to the right of the road (x, z) at s."""
        d = self.at(np.minimum(s + 1, self.length))[:, [0, 2]] - self.at(np.maximum(s - 1, 0))[:, [0, 2]]
        d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
        return np.column_stack([-d[:, 1], d[:, 0]])

    def clear(self, xz: np.ndarray) -> np.ndarray:
        """m from each place to the nearest edge of any part of the road."""
        d, k = self.tree.query(xz)
        return np.minimum(self.edge_tree.query(xz)[0], d - self.line[k, 3] / 2)

    def half(self, s: np.ndarray, side: np.ndarray) -> np.ndarray:
        """m from the centre line to the road's edge on that side (1: right) at s."""
        out = np.empty(len(s))
        for k, e in self.edges.items():
            far = np.linalg.norm(e - self.line[:, [0, 2]], axis=1)
            out[side == k] = np.interp(s[side == k], self.s, far)
        return out


class Sight:
    """What stands between two places near the road, on a grid of CELL m kept in blocks of TILE x TILE cells, those near the
    road only: block 0 is everywhere else. pos, prims: the ground's mesh (MeshGround)."""

    def __init__(self, road: _Road, pos: np.ndarray, prims: dict[str, np.ndarray]):
        side = CELL * TILE
        xz = road.line[:, [0, 2]]
        self.lo = np.floor(xz.min(0) - BAND_M) - side  # a ring of blocks 0 all round
        size = ((xz.max(0) + BAND_M - self.lo) // side).astype(int) + 2
        self.last = size * TILE - 1
        ij = np.indices(size).reshape(2, -1).T
        near = road.tree.query(self.lo + (ij + 0.5) * side, distance_upper_bound=BAND_M + side * np.sqrt(0.5))[0]
        ij = ij[np.isfinite(near)]
        self.block = np.zeros(size, np.int64)  # where each block starts in the flat arrays
        self.block[tuple(ij.T)] = np.arange(1, len(ij) + 1) * TILE**2
        cells = (np.indices((TILE, TILE)).reshape(2, -1).T + 0.5) * CELL
        at = (self.lo + ij[:, None] * side + cells).reshape(-1, 2)
        d, k = road.tree.query(at, distance_upper_bound=BAND_M)
        band = np.flatnonzero(np.isfinite(d))
        h = MeshGround(pos, prims, (0.0, 0.0)).height(at[band] * [1, -1], road.line[k[band], 1])
        # beyond the band, and where there is no ground: nothing is seen through it
        self.ground = np.full((len(ij) + 1) * TILE**2, np.inf, np.float32)
        self.ground[band + TILE**2] = np.where(np.isfinite(h), h, np.inf)
        self.top = self.ground.copy()
        self.crown_lo, self.crown_hi = np.full_like(self.top, np.inf), np.full_like(self.top, -np.inf)

    def cell(self, x: np.ndarray, z: np.ndarray) -> np.ndarray:
        """The grid's cell at each place: its index in the flat arrays."""
        i = np.clip((x - self.lo[0]) / CELL, 0, self.last[0]).astype(np.int64)
        j = np.clip((z - self.lo[1]) / CELL, 0, self.last[1]).astype(np.int64)
        return self.block[i // TILE, j // TILE] + i % TILE * TILE + j % TILE

    def add(self, shape: np.ndarray, at: np.ndarray, turn: np.ndarray, scale: np.ndarray) -> None:
        """Objects of one shape (its mesh's vertices): their places (n, 3), quaternions (n, 4) and scales (n, 3). A shape
        that is widest above its foot (a tree) is a cone there, with air below; the others are boxes from the ground up."""
        lo, hi = shape.min(0), shape.max(0)
        r = np.hypot(shape[:, 0], shape[:, 2])
        base = shape[r > 0.6 * r.max(), 1].min()  # the lowest of its wide part
        crown = base - lo[1] > LOW_M
        # its top, as points near enough for every cell under the largest
        n = np.ceil((hi - lo) * scale.max(0) / (0.7 * CELL)).astype(int) + 1
        x, z = (g.ravel() for g in np.meshgrid(*(np.linspace(lo[c], hi[c], n[c]) for c in (0, 2)), indexing="ij"))
        out = np.hypot(x, z) / r.max()
        points = np.column_stack([x, hi[1] - (hi[1] - base) * out if crown else np.full(len(x), hi[1]), z])
        if crown:
            points = points[out <= 1]
        matrix = Rotation.from_quat(turn).as_matrix() * scale[:, None]
        n = max(1, CHUNK // len(points))
        for k in range(0, len(at), n):
            w = points @ matrix[k : k + n].transpose(0, 2, 1) + at[k : k + n, None]
            cell, high = self.cell(w[..., 0], w[..., 2]).ravel(), w[..., 1].ravel().astype(np.float32)
            if crown:
                foot = (at[k : k + n, 1] + base * scale[k : k + n, 1]).astype(np.float32)
                np.minimum.at(self.crown_lo, cell, np.repeat(foot, len(points)))
                np.maximum.at(self.crown_hi, cell, high)
            else:
                np.maximum.at(self.top, cell, high)

    def _hit(self, x: np.ndarray, y: np.ndarray, z: np.ndarray, room: float = 0.0) -> np.ndarray:
        """Whether something stands at each place, or within `room` m above or below it."""
        c = self.cell(x, z)
        return (y < self.top[c] + room) | ((y > self.crown_lo[c] - room) & (y < self.crown_hi[c] + room))

    def free(self, p: np.ndarray) -> np.ndarray:
        """Whether a camera at each place (n, 3) is in the open: nothing there nor in the cells round it."""
        around = np.array([(dx, 0, dz) for dx in (-CELL, 0, CELL) for dz in (-CELL, 0, CELL)])
        return ~self._hit(*(p[:, None] + around).transpose(2, 0, 1), room=ROOM_M).any(1)

    def sees(self, a: np.ndarray, b: np.ndarray) -> np.ndarray:
        """Whether nothing stands on the straight line from each a to each b (n, 3)."""
        steps = np.maximum(np.ceil(np.hypot(*(b - a)[:, [0, 2]].T) / CELL).astype(int), 1)
        out = np.ones(len(a), bool)
        # every eighth place along the lines first: most of those that are blocked are found so
        for every, start in ((8, 4), (1, 0)):
            left = np.flatnonzero(out)
            n = (steps[left] - start + every - 1) // every  # places looked up on each line
            part = np.cumsum(n) // CHUNK  # so many lines at a time
            for q in np.split(np.arange(len(left)), np.flatnonzero(np.diff(part)) + 1):
                k, m = left[q], n[q]
                j = np.repeat(np.arange(len(k)), m)
                nth = start + every * (np.arange(len(j)) - np.repeat(np.cumsum(m) - m, m))
                t = (nth + 0.5) / steps[k][j]
                hit = self._hit(*(a[k, c][j] + (b[k, c] - a[k, c])[j] * t for c in range(3)))
                out[k[j[hit]]] = False
        return out


def _scene(folder: Path, ir: dict, road: _Road) -> Sight:
    """The Stage IR's ground and objects near the road."""
    gltf, blob = _glb(folder / ir["collision"]["file"])
    prims = gltf["meshes"][0]["primitives"]
    pos = _read(gltf, blob, prims[0]["attributes"]["POSITION"])
    sight = Sight(road, pos, {str(i): _read(gltf, blob, p["indices"]) for i, p in enumerate(prims)})
    objects = ir.get("objects")
    if not objects or not objects["instances"]:
        return sight
    gltf, blob = _glb(folder / objects["render"]["file"])
    shapes = {m["name"]: np.vstack([_read(gltf, blob, p["attributes"]["POSITION"]) for p in m["primitives"]])
              for m in gltf["meshes"]}  # fmt: skip
    by: dict[str, list[dict]] = {}
    for x in objects["instances"]:
        by.setdefault(x["template"], []).append(x["transform"])
    for name, placed in by.items():
        shape = shapes.get(name)
        if shape is None or "acr_strip" in objects["templates"][name]:  # a tape: thin, its box is not
            continue
        at = np.array([t["position"] for t in placed], float)
        scale = np.array([t["scale"] or (1, 1, 1) for t in placed], float)
        near = (np.ptp(shape[:, 1]) * scale[:, 1] > LOW_M) & (road.tree.query(at[:, [0, 2]])[0] < BAND_M)
        if near.any():
            turn = np.array([t["rotation"] for t in placed], float)
            sight.add(shape, at[near], turn[near], scale[near])
    return sight


def _places(road: _Road, sight: Sight) -> dict[str, np.ndarray]:
    """Where a camera can stand: pos (n, 3), its point of the road (nth STEP), side (1: right) and cost."""
    points = np.arange(max(1, round(road.length / STEP)))
    nth, side, out, high = (g.ravel() for g in np.meshgrid(points, (1, -1), OUT_M, OVER_ROAD_M, indexing="ij"))
    s = (nth + 0.5) * road.length / len(points)
    c = road.at(s)
    edge = road.half(s, side) + CLEAR_M + 0.05  # (a bend's edge is nearer than the one abreast)
    off = np.maximum(np.maximum(FROM_CENTRE_M, edge) + out, edge)
    xz = c[:, [0, 2]] + road.right(s) * (side * off)[:, None]
    ground = sight.ground[sight.cell(xz[:, 0], xz[:, 1])] - c[:, 1]
    ok = (ground <= GROUND_TO) & (road.clear(xz) >= CLEAR_M)
    over = np.maximum(high, np.where(ok, ground, 0) + OVER_GROUND_M)
    # each place once: no nearer place where the road leaves no room for one, one height where the ground sets it
    ok &= ((out >= 0) | (edge < FROM_CENTRE_M)) & ((over == high) | (high == OVER_ROAD_M[0]))
    pos = np.column_stack([xz[:, 0], c[:, 1] + over, xz[:, 1]])
    pos, nth, side, out, over, ground = (v[ok] for v in (pos, nth, side, out, over, ground))
    cost = OUT_COST * np.abs(out) + HEIGHT_COST * (over - OVER_ROAD_M[0]) + DROP_COST * np.clip(-ground, 0, DROP_M)
    free = sight.free(pos)
    return {"pos": pos, "nth": nth, "side": side, "free": free, "cost": cost + np.where(free, 0, BLOCKED_COST)}


def _choose(
    unseen: np.ndarray, first: np.ndarray, places: dict, points: int, step: float
) -> list[tuple[int, int, int]]:
    """The stretches [(from, to, place)] (in points of the road) with the least cost. unseen (n, m + 1): per place the metres
    it does not see, summed up from its point `first` on."""
    nth = places["nth"]
    by = np.searchsorted(nth, np.arange(points + 1))
    best, via = np.full(points + 1, np.inf), [(0, -1)] * (points + 1)
    best[0] = 0
    shortest, longest = max(1, round(SHORTEST_M / step)), max(1, round(LONGEST_M / step))
    for a in range(points):
        if not np.isfinite(best[a]):
            continue
        ends = np.arange(min(a + shortest, points) if a == 0 else a + shortest, min(a + longest, points) + 1)
        k = np.arange(by[a], by[min(a + longest, points)])
        if not len(ends) or not len(k):
            continue
        place = (nth[k, None] + 0.5 - a) / (ends - a)
        # (clipped: only for places too near an end of the stretch, left out below)
        till, since = (np.clip(x - first[k, None], 0, unseen.shape[1] - 1) for x in (ends, a))
        hidden = unseen[k[:, None], till] - unseen[k[:, None], since]
        cost = hidden + places["cost"][k, None] + PLACE_COST * np.abs(place - USUAL_PLACE)
        cost += LENGTH_COST * (((ends - a) * step - USUAL_M) / 100) ** 2
        cost[(place < PLACE_FROM) | (place > PLACE_TO)] = np.inf
        i = cost.argmin(0)
        total = best[a] + cost[i, np.arange(len(ends))]
        for n in np.flatnonzero(total < best[ends]):
            best[ends[n]], via[ends[n]] = total[n], (a, int(k[i[n]]))
    if not np.isfinite(best[points]):
        return []
    out, b = [], points
    while b > 0:
        a, c = via[b]
        out.append((a, b, c))
        b = a
    return out[::-1]


def _coverage(road: _Road, sight: Sight, cameras: list[dict]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """About every metre of the road (s): the camera in use there, and whether it sees the car."""
    s = (np.arange(max(1, round(road.length))) + 0.5) * road.length / max(1, round(road.length))
    used = np.searchsorted([c["from_m"] for c in cameras], s, side="right") - 1
    car = road.at(s)[:, :3] + [0, CAR_M, 0]
    return s, used, sight.sees(np.array([c["position"] for c in cameras])[used], car)


def place(road: _Road, sight: Sight) -> dict:
    """The cameras of a road, with how much of it they see."""
    places = _places(road, sight)
    points = max(1, round(road.length / STEP))
    step = road.length / points
    cameras: list[dict] = []
    if len(places["nth"]):
        # each place's view of the points of the road a stretch of it can have
        back, ahead = round(LONGEST_M * PLACE_TO / step) + 1, round(LONGEST_M * (1 - PLACE_FROM) / step) + 1
        first = places["nth"] - back
        to = first[:, None] + np.arange(back + ahead + 1)
        on = (to >= 0) & (to < points)
        look = on & places["free"][:, None]  # one in a tree sees nothing
        car = road.at((np.arange(points) + 0.5) * step)[:, :3] + [0, CAR_M, 0]
        seen = np.zeros(on.shape, bool)
        seen[look] = sight.sees(places["pos"][np.nonzero(look)[0]], car[to[look]])
        unseen = np.pad(np.cumsum(on & ~seen, axis=1), ((0, 0), (1, 0))) * step
        for a, _b, k in _choose(unseen, first, places, points, step):
            cameras.append({
                "from_m": round(a * step, 2),
                "at_m": round((places["nth"][k] + 0.5) * step, 2),
                "side": "right" if places["side"][k] > 0 else "left",
                "position": places["pos"][k].round(3).tolist(),
            })  # fmt: skip
    out = {"schema": SCHEMA, "length_m": round(road.length, 3), "coverage": 0.0, "gaps": [], "cameras": cameras}
    if not cameras:
        return out
    s, used, seen = _coverage(road, sight, cameras)
    out["coverage"] = round(float(seen.mean()), 4)
    for i, c in enumerate(cameras):
        c["seen"] = round(float(seen[used == i].mean()), 3)
    edge = np.flatnonzero(np.diff(np.r_[True, seen, True].astype(int)))
    half = road.length / len(s) / 2
    for a, b in zip(edge[::2], edge[1::2], strict=True):
        if b - a >= GAP_M:
            out["gaps"].append([round(float(s[a] - half), 1), round(float(s[b - 1] + half), 1)])
    return out


def write(folder: Path) -> dict:
    """Places the cameras of the Stage IR in `folder` and writes them into it."""
    ir = json.loads((folder / "stage.json").read_text(encoding="utf-8"))
    road = _Road(ir)
    out = place(road, _scene(folder, ir, road))
    path = folder / FILE
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(out), encoding="utf-8")
    return out


def write_all(stage) -> list[Path]:
    """The cameras of each of the stage's Stage IRs (pipeline step replay_cameras)."""
    from ..core.stage import ir_dir

    irc, out = stage.config.export.stage_ir, []
    for v in irc.variants:
        folder = ir_dir(stage, irc.variant_id(v))
        r = write(folder)
        hidden = sum(b - a for a, b in r["gaps"])
        print(
            f"  replay cameras: {len(r['cameras'])}, the car in sight on {r['coverage']:.0%} of the road"
            + (f"; {len(r['gaps'])} stretches without, {hidden:.0f} m in all" if r["gaps"] else "")
        )
        out.append(folder / FILE)
    return out
