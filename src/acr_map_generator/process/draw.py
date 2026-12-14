"""Drawing a new stage's line on a map: legs between clicked points that follow the OSM roads.

The first point fixes the working CRS. Roads are fetched (and cached, see route_import._cached_roads) around the
points with a margin; a point near the edge of what was fetched fetches a larger area. Each leg goes from the road
node nearest one point to the one nearest the next, by the shortest way along the roads; where there is no road
near a point, or no way between them, or roads are not wanted, the leg is a straight line.

A point of the line can be moved, put in or taken out afterwards (`Drawer.through`): only the legs either side of it
are made again. The points beside it stay exactly where they are, also between two road nodes (a line refined on the
LiDAR, an imported one), so the rest of the line still joins them.
"""

from __future__ import annotations

import threading
from typing import NamedTuple

import numpy as np
from pyproj import Transformer

from ..core import registry
from ..core.area import Area
from .route import OFF_ROUTE_PENALTY, Node, RoadGraph, _dijkstra, _key
from .route_import import _cached_roads, default_crs

DRAW_MARGIN_M = 6000.0  # roads fetched this far around the points (a larger area costs Overpass little more time)
EDGE_M = 500.0  # a point closer than this to the edge of the fetched area fetches a larger one
SNAP_MAX_M = 150.0  # a point further than this from any road node is not snapped: the leg is straight
# (road nodes are OSM vertices, sparse on long straight roads)
ON_ROAD_M = 1.0  # a leg's end this close to a road is on it (a point dropped between two nodes): it stays there
JOIN_M = 10.0  # a point of the line this close to its road stands for the road there: the leg starts at it


class _Site(NamedTuple):
    """A place on a road: between two nodes of the graph, or one of them."""

    node: Node
    ends: tuple[Node, Node]  # the road's nodes either side of it
    dist: float  # m from the point it was asked for


class Drawer:
    def __init__(self, name: str, log=print, root=None):
        self.name = name
        self.root = root  # the roads cache: <root>/import/ (a project's _cache/draw/; None: the app cache)
        self.log = log
        self.crs: str | None = None
        self.t = self.inv = None
        self.bbox: tuple[float, float, float, float] | None = None  # fetched area, working CRS
        self.graph: RoadGraph | None = None
        self._segs: tuple[np.ndarray, np.ndarray] | None = None  # the graph's roads, node to node: from, to
        self._lock = threading.Lock()  # the GUI calls from several threads (a prefetch and the first click)

    def _project(self, lonlat) -> np.ndarray:
        if self.crs is None:
            self.crs = default_crs(*lonlat)
            self.t = Transformer.from_crs("EPSG:4326", self.crs, always_xy=True)
            self.inv = Transformer.from_crs(self.crs, "EPSG:4326", always_xy=True)
        return np.array(self.t.transform(*lonlat))

    def _covers(self, xy: np.ndarray) -> bool:
        if self.bbox is None:
            return False
        x0, y0, x1, y1 = self.bbox
        return x0 + EDGE_M <= xy[0] <= x1 - EDGE_M and y0 + EDGE_M <= xy[1] <= y1 - EDGE_M

    def _ensure(self, pts: list[np.ndarray]) -> None:
        if all(self._covers(p) for p in pts) and self.graph is not None:
            return
        xs = [p[0] for p in pts] + ([self.bbox[0], self.bbox[2]] if self.bbox else [])
        ys = [p[1] for p in pts] + ([self.bbox[1], self.bbox[3]] if self.bbox else [])
        x0, y0 = min(xs) - DRAW_MARGIN_M, min(ys) - DRAW_MARGIN_M
        x1, y1 = max(xs) + DRAW_MARGIN_M, max(ys) + DRAW_MARGIN_M
        lons, lats = zip(*(self.inv.transform(x, y) for x in (x0, x1) for y in (y0, y1)))
        area = Area(self.name, self.name, min(lons), min(lats), max(lons), max(lats), self.crs, 1.0, root=self.root)
        features = _cached_roads(registry.select("roads", area), area, self.log)
        self.graph = RoadGraph(features, [])
        segs = np.array([(u, v) for u, near in self.graph.adj.items() for v, _, _ in near if u < v]).reshape(-1, 2, 2)
        self._segs = segs[:, 0], segs[:, 1]
        self.bbox = (x0, y0, x1, y1)

    def snap(self, lonlat) -> dict:
        """The point on the nearest road node (within SNAP_MAX_M), for the first point of a line."""
        with self._lock:
            return self._snap(lonlat)

    def leg(self, a, b, follow_roads: bool = True) -> dict:
        """The way from a to b (lon, lat): along the roads, or straight. Returns {coords: [[lon, lat], ...] from a
        to b, on_roads: bool}."""
        with self._lock:
            return self._leg(a, b, follow_roads)

    def roads_around(self, points: list) -> None:
        """The roads around a whole line (its points), before it is changed: one download for all its changes."""
        with self._lock:
            self._ensure([self._project(p) for p in points])

    def through(self, points: list, moved: int | None = None, follow_roads: bool = True) -> dict:
        """The legs through a few points of a line ((lon, lat), in order): the one changed, `moved` (its index; None
        when one was taken out), and those beside it, which stay where they are. The moved one goes on the nearest
        road (within SNAP_MAX_M). Returns {points: as given, the moved one where it went, legs: [[[lon, lat], ...]
        from each point to the next], on_roads: whether every leg follows the roads}."""
        with self._lock:
            return self._through([[float(c) for c in p] for p in points], moved, follow_roads)

    def _through(self, points: list, moved: int | None, follow_roads: bool) -> dict:
        if not follow_roads:
            return {"points": points, "legs": [[a, b] for a, b in zip(points, points[1:])], "on_roads": False}
        xy = [self._project(p) for p in points]
        self._ensure(xy)
        sites = [self._site(p) for p in xy]
        if moved is not None and sites[moved] is not None:
            points[moved] = self._lonlat(sites[moved].node)
            sites[moved] = sites[moved]._replace(dist=0.0)
        legs, on_roads = [], True
        for (a, sa), (b, sb) in zip(zip(points, sites), zip(points[1:], sites[1:])):
            way = self._way(sa, sb) if sa and sb else None
            if way is None:
                legs.append([a, b])
                on_roads = False
                continue
            leg = [self._lonlat(n) for n in way]
            # from the points themselves: in place of the road's, or before it when they are some way off it
            leg = [a] + (leg[1:] if sa.dist <= JOIN_M else leg)
            leg = (leg[:-1] if sb.dist <= JOIN_M and len(leg) > 1 else leg) + [b]
            legs.append(leg)
        return {"points": points, "legs": legs, "on_roads": on_roads}

    def _lonlat(self, node: Node) -> list[float]:
        return list(self.inv.transform(*node))

    def _site(self, xy: np.ndarray) -> _Site | None:
        """The nearest place on a road, between its nodes too; None further than SNAP_MAX_M."""
        a, b = self._segs
        if not len(a):
            return None
        d = b - a
        along = np.clip(((xy - a) * d).sum(axis=1) / (d * d).sum(axis=1), 0.0, 1.0)
        at = a + along[:, None] * d
        dist = np.hypot(*(at - xy).T)
        i = int(dist.argmin())
        if dist[i] > SNAP_MAX_M:
            return None
        ends = ((float(a[i, 0]), float(a[i, 1])), (float(b[i, 0]), float(b[i, 1])))
        return _Site(_key(*map(float, at[i])), ends, float(dist[i]))

    def _way(self, a: _Site, b: _Site) -> list[Node] | None:
        """The shortest way between two places along the roads; None when there is none."""
        if a.node == b.node:
            return [a.node]
        if a.ends == b.ends:
            return [a.node, b.node]
        adj = self.graph.adj
        put = []  # the places between nodes are nodes of the graph for this search only
        for s in (a, b):
            if s.node in adj:
                continue
            put.append(s)
            for n in s.ends:
                d = float(np.hypot(n[0] - s.node[0], n[1] - s.node[1]))
                cost = d * OFF_ROUTE_PENALTY  # as every road's in this graph: none is preferred
                adj[s.node].append((n, cost, d))
                adj[n].append((s.node, cost, d))
        try:
            return _dijkstra(adj, a.node, b.node)
        except RuntimeError:  # no way between them along the roads
            return None
        finally:
            for s in reversed(put):
                for n in s.ends:
                    adj[n].pop()
                del adj[s.node]

    def _snap(self, lonlat) -> dict:
        p = self._project(lonlat)
        self._ensure([p])
        node, d = self.graph.snap(*p)
        if d > SNAP_MAX_M:
            return {"coords": [list(lonlat)], "on_road": False}
        return {"coords": [self._lonlat(node)], "on_road": True}

    def _leg(self, a, b, follow_roads: bool) -> dict:
        if not follow_roads:
            return {"coords": [list(a), list(b)], "on_roads": False}
        pa, pb = self._project(a), self._project(b)
        self._ensure([pa, pb])
        sa, sb = self._leg_end(pa), self._leg_end(pb)
        path = self._way(sa, sb) if sa and sb else None
        if path is None:  # no road there, or no way between them along the roads
            return {"coords": [list(a), list(b)], "on_roads": False}
        return {"coords": [self._lonlat(n) for n in path], "on_roads": True}

    def _leg_end(self, xy: np.ndarray) -> _Site | None:
        """Where a leg starts or ends: the road's nearest node, or the point itself when it is on a road already
        (dropped between two nodes: from the node the line would turn back on itself)."""
        site = self._site(xy)
        if site is None or site.dist <= ON_ROAD_M:
            return site
        node, d = self.graph.snap(*xy)
        return _Site(node, (node, node), d) if d <= SNAP_MAX_M else None
