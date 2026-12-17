"""The replay's cameras (export/replay_cameras.py): beside the road, in road order, where they see the car; on synthetic
Stage IRs. No network."""

from __future__ import annotations

import json

import numpy as np
import pytest

from acr_map_generator import pipeline
from acr_map_generator.export import replay_cameras as rc
from acr_map_generator.export.gltf import write_glb, write_glb_meshes
from acr_map_generator.export.scenery import _cylinder_cone, _unit_box


def _ground(x0, x1, z0, z1, y=100.0):
    pos = np.array([[x0, y, z0], [x1, y, z0], [x1, y, z1], [x0, y, z1]], np.float32)
    return pos, np.array([[0, 2, 1], [0, 3, 2]], np.uint32)


def _ir(folder, line, objects=(), right=3.0):
    """A Stage IR with flat ground at 100 m: line (x, z) of the road, 6 m wide (`right`: m of them right of the line),
    objects [(template, x, z, scale, yaw)]."""
    folder.mkdir(parents=True, exist_ok=True)
    line = np.asarray(line, float)
    length = float(np.linalg.norm(np.diff(line, axis=0), axis=1).sum())
    pos, tri = _ground(*(line[:, 0].min() - 80, line[:, 0].max() + 80), *(line[:, 1].min() - 80, line[:, 1].max() + 80))
    write_glb(folder / "collision.glb", pos, None, None, {"GRS+": tri})
    (folder / "render").mkdir(exist_ok=True)
    write_glb_meshes(
        folder / "render/objects.glb",
        {"box": (*_unit_box()[:3], "m"), "tree": (*_cylinder_cone(0.2, 3.0, 3.0, 12.0), "m")},
    )
    placed = [
        {
            "template": t,
            "transform": {
                "position": [x, 100.0, z],
                "rotation": [0.0, np.sin(yaw / 2), 0.0, np.cos(yaw / 2)],
                "scale": scale,
            },
        }
        for t, x, z, scale, yaw in objects
    ]
    ahead = np.gradient(line, axis=0)
    ahead /= np.linalg.norm(ahead, axis=1, keepdims=True)
    to_right = np.column_stack([-ahead[:, 1], ahead[:, 0]])
    edge = {"right": line + right * to_right, "left": line - (6 - right) * to_right}
    s = np.linspace(0, length, len(line))
    ir = {
        "total_distance_m": length,
        "gates": [
            {"distance": s[i], **{k: [e[i, 0], 100.0, e[i, 1]] for k, e in edge.items()}}
            for i in [*range(0, len(line) - 1, 10), len(line) - 1]
        ],
        "road_line": [[x, 100.0, z, 6.0] for x, z in line],
        "collision": {"file": "collision.glb"},
        "objects": {
            "render": {"file": "render/objects.glb"},
            "templates": {"box": {}, "tree": {}},
            "instances": placed,
        }
        if placed
        else None,
    }
    (folder / "stage.json").write_text(json.dumps(ir), encoding="utf-8")
    return folder


def _straight(length):
    return np.column_stack([np.arange(length + 1.0), np.zeros(int(length) + 1)])


def _in_order(r):
    start = [c["from_m"] for c in r["cameras"]] + [r["length_m"]]
    assert start[0] == 0 and all(a < b for a, b in zip(start, start[1:], strict=False))
    assert all(a <= c["at_m"] <= b for c, a, b in zip(r["cameras"], start, start[1:], strict=False))
    return np.diff(start)


def test_an_open_road_has_the_usual_cameras(tmp_path):
    r = rc.write(_ir(tmp_path / "ir", _straight(1500)))
    assert json.loads((tmp_path / "ir" / rc.FILE).read_text(encoding="utf-8")) == r
    assert r["schema"] == rc.SCHEMA and len(r["cameras"]) == 10  # one per 150 m
    assert np.allclose(_in_order(r), 150, atol=10)
    assert r["coverage"] == 1 and r["gaps"] == []
    for c in r["cameras"]:
        x, y, z = c["position"]
        assert abs(z) == pytest.approx(rc.FROM_CENTRE_M) and y == pytest.approx(100 + rc.OVER_ROAD_M[0])
        assert x == pytest.approx(c["at_m"], abs=0.1)
        assert c["side"] == ("right" if z > 0 else "left")  # driving to the east (+x), the right is south (+z)


def test_the_cameras_stand_on_the_side_that_sees_the_car(tmp_path):
    # a wall 3 m high along the left, 4 m from the centre line: behind it nothing is seen
    r = rc.write(_ir(tmp_path, _straight(600), [("box", 300, -4, [600, 3, 0.4], 0.0)]))
    _in_order(r)
    assert {c["side"] for c in r["cameras"]} == {"right"} and r["coverage"] == 1


def test_no_camera_stands_in_a_hedge(tmp_path):
    # hedges on both sides, 7 to 11 m from the centre line
    walls = [("box", 150, z, [300, 8, 4], 0.0) for z in (-9, 9)]
    r = rc.write(_ir(tmp_path, _straight(300), walls))
    _in_order(r)
    for c in r["cameras"]:
        assert not 6.5 < abs(c["position"][2]) < 11.5
    assert r["coverage"] == 1


def test_a_camera_is_clear_of_the_edge_as_measured(tmp_path):
    # the line is not in the middle: 5 m of road on its right
    r = rc.write(_ir(tmp_path, _straight(600), [("box", 300, -8, [600, 9, 4], 0.0)], right=5.0))
    assert {c["side"] for c in r["cameras"]} == {"right"}
    assert min(c["position"][2] for c in r["cameras"]) >= 5 + rc.CLEAR_M


def test_under_a_crown_is_in_sight_through_it_is_not(tmp_path):
    folder = _ir(tmp_path, _straight(200), [("tree", 100, 20, None, 0.0)])
    ir = json.loads((folder / "stage.json").read_text(encoding="utf-8"))
    sight = rc._scene(folder, ir, rc._Road(ir))
    a = np.array([[100.0, 101.5, 30], [100, 105, 30], [100, 105, 30], [100, 120, 30]])
    b = np.array([[100.0, 101.0, 0], [100, 105, 10], [120, 105, 10], [100, 118, 10]])
    assert sight.sees(a, b).tolist() == [True, False, True, True]  # below, through, beside, over the crown
    assert sight.free(np.array([[100.0, 105, 20], [100, 105, 10], [100, 100.2, 10]])).tolist() == [False, True, False]


def test_a_turned_object_hides_where_it_stands(tmp_path):
    folder = _ir(tmp_path, _straight(200), [("box", 100, 20, [20, 5, 1], np.pi / 2)])  # along z, not x
    ir = json.loads((folder / "stage.json").read_text(encoding="utf-8"))
    sight = rc._scene(folder, ir, rc._Road(ir))
    a, b = np.array([[90.0, 102, 15], [92, 102, 5]]), np.array([[110.0, 102, 15], [108, 102, 5]])
    assert sight.sees(a, b).tolist() == [False, True]


def test_a_hairpins_cameras_are_clear_of_both_its_legs(tmp_path):
    turn = np.linspace(-np.pi / 2, np.pi / 2, 40)[1:-1]
    legs = np.arange(0, 301.0)
    line = np.vstack([
        np.column_stack([legs, np.full(301, -12.0)]),
        np.column_stack([300 + 12 * np.cos(turn), 12 * np.sin(turn)]),
        np.column_stack([legs[::-1], np.full(301, 12.0)]),
    ])  # fmt: skip
    r = rc.write(_ir(tmp_path, line))
    _in_order(r)
    at = np.array([c["position"] for c in r["cameras"]])[:, [0, 2]]
    assert np.linalg.norm(at[:, None] - line[None], axis=2).min() >= 3 + rc.CLEAR_M - 0.05


def test_a_road_out_of_sight_is_said_and_the_rest_keeps_its_cameras(tmp_path):
    # a house over 100 m of the road: no camera sees in
    r = rc.write(_ir(tmp_path / "a", _straight(600), [("box", 300, 0, [100, 6, 30], 0.0)]))
    _in_order(r)
    assert r["coverage"] < 0.95 and len(r["gaps"]) == 1
    a, b = r["gaps"][0]
    assert 230 <= a < b <= 370
    # 400 m with houses to the road's edge on both sides, longer than any stretch: the road before and after is filmed
    walls = [("box", 600, z, [400, 9, 26], 0.0) for z in (-16.2, 16.2)]
    r = rc.write(_ir(tmp_path / "b", _straight(1200), walls))
    _in_order(r)
    assert r["coverage"] > 0.6
    assert all(350 <= a < b <= 850 for a, b in r["gaps"])


def test_beside_a_drop_a_camera_stands_in_the_air_not_down_there(tmp_path):
    folder = _ir(tmp_path, _straight(300))
    pos, tri = _ground(-80, 380, -80, 80, y=60.0)  # 40 m below the road, on both sides of it
    deck, over = _ground(-80, 380, -4, 4)
    write_glb(folder / "collision.glb", np.vstack([pos, deck]), None, None, {"GRS+": np.vstack([tri, over + 4])})
    r = rc.write(folder)
    assert r["coverage"] == 1 and {c["position"][1] for c in r["cameras"]} == {102.0}


def test_a_road_shorter_than_a_stretch_has_one_camera(tmp_path):
    r = rc.write(_ir(tmp_path, _straight(50)))
    assert len(r["cameras"]) == 1 and r["cameras"][0]["from_m"] == 0


def test_the_step_comes_after_the_stage_ir_and_its_file_goes_with_it():
    names = [s.name for s in pipeline.STEPS]
    assert names.index("replay_cameras") > names.index("stage_ir")
    assert pipeline.BY_NAME["replay_cameras"].deps == ("stage_ir",)


def test_the_builder_reads_this_format():
    from acr_map_generator.install import folders

    text = (folders.BUILDER / "tools/acr-ref/ReplayCameras.cs").read_text(encoding="utf-8")
    assert f'Schema = "{rc.SCHEMA}"' in text
    assert "Path.Combine(ir.Dir, " + ", ".join(f'"{p}"' for p in rc.FILE.split("/")) + ")" in text
