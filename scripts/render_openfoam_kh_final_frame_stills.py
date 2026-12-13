#!/usr/bin/env python3
"""Render final-frame still candidates for the OpenFOAM hp20/U12 KH proxy.

Run with Blender and pass arguments after ``--``:

  blender --background --python scripts/render_openfoam_kh_final_frame_stills.py -- \
    --mesh final_frame.obj --output-dir /tmp/stills \
    --material-preset deep_aqua_specular \
    --context-preset fluid_only_dark_studio \
    --camera-preset downstream_zoom_oblique

This is a still-frame scene-design tool. It does not run OpenFOAM, does not
modify solver output, and does not create time-resolved animation.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import mathutils


MATERIAL_PRESETS = (
    "deep_aqua_specular",
    "blue_glass_rim",
    "semiopaque_water",
    "faithful_alpha_surface",
    "visual_thickened_water",
)
CONTEXT_PRESETS = (
    "fluid_only_dark_studio",
    "minimal_nozzle_dark",
    "cutaway_nozzle_floor",
    "reference_frame_only",
)
CAMERA_PRESETS = (
    "downstream_zoom_oblique",
    "whole_jet_oblique",
    "probe_close_final",
    "top_view",
    "side_view",
    "front_cross_slot",
    "multiview_contact",
)


def parse_args() -> argparse.Namespace:
    if "--" in sys.argv:
        argv = sys.argv[sys.argv.index("--") + 1 :]
    else:
        script_name = Path(__file__).name
        script_index = next((i for i, arg in enumerate(sys.argv) if Path(arg).name == script_name), len(sys.argv) - 1)
        argv = sys.argv[script_index + 1 :]
    if not argv:
        argv = ["--help"]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mesh", type=Path, required=True, help="Final-frame OBJ mesh.")
    parser.add_argument("--output-dir", type=Path, required=True, help="PNG output directory.")
    parser.add_argument("--summary-json", type=Path, help="Optional JSON render summary.")
    parser.add_argument("--material-preset", choices=MATERIAL_PRESETS, required=True)
    parser.add_argument("--context-preset", choices=CONTEXT_PRESETS, required=True)
    parser.add_argument("--camera-preset", choices=CAMERA_PRESETS, required=True)
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--samples", type=int, default=96)
    parser.add_argument("--visual-thickness-m", type=float, default=0.0)
    parser.add_argument("--edge-aid", action="store_true", help="Add subtle dark silhouette curve aids.")
    parser.add_argument("--time-s", type=float, default=0.012)
    parser.add_argument("--gpu", choices=("optix_or_cuda", "cuda", "cpu"), default="optix_or_cuda")
    return parser.parse_args(argv)


def load_obj(path: Path) -> tuple[list[tuple[float, float, float]], list[tuple[int, ...]]]:
    vertices: list[tuple[float, float, float]] = []
    faces: list[tuple[int, ...]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.startswith("v "):
                _, xs, ys, zs = line.split()[:4]
                vertices.append((float(xs), float(ys), float(zs)))
            elif line.startswith("f "):
                indices = tuple(int(token.split("/")[0]) - 1 for token in line.split()[1:])
                if len(indices) >= 3:
                    faces.append(indices)
    if not vertices or not faces:
        raise SystemExit(f"OBJ has no parseable vertices/faces: {path}")
    return vertices, faces


def bounds(points: list[tuple[float, float, float]]) -> tuple[mathutils.Vector, mathutils.Vector]:
    mins = mathutils.Vector([min(p[i] for p in points) for i in range(3)])
    maxs = mathutils.Vector([max(p[i] for p in points) for i in range(3)])
    return mins, maxs


def set_socket(node: bpy.types.Node, names: tuple[str, ...], value: object) -> None:
    for name in names:
        if name in node.inputs:
            node.inputs[name].default_value = value
            return


def make_material(
    name: str,
    color: tuple[float, float, float, float],
    *,
    roughness: float,
    specular: float,
    transmission: float,
    alpha: float,
    emission: float = 0.0,
) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    material.diffuse_color = color
    material.use_nodes = True
    material.blend_method = "BLEND" if alpha < 0.98 else "OPAQUE"
    material.show_transparent_back = False
    if hasattr(material, "use_screen_refraction"):
        material.use_screen_refraction = True
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        set_socket(bsdf, ("Base Color",), color)
        set_socket(bsdf, ("Alpha",), alpha)
        set_socket(bsdf, ("Roughness",), roughness)
        set_socket(bsdf, ("Specular IOR Level", "Specular"), specular)
        set_socket(bsdf, ("Transmission Weight", "Transmission"), transmission)
        set_socket(bsdf, ("IOR",), 1.333)
        set_socket(bsdf, ("Emission Color",), color)
        set_socket(bsdf, ("Emission Strength",), emission)
    return material


def material_from_preset(preset: str) -> bpy.types.Material:
    if preset == "faithful_alpha_surface":
        return make_material(
            "faithful_alpha05_surface",
            (0.18, 0.72, 0.94, 0.64),
            roughness=0.11,
            specular=0.72,
            transmission=0.00,
            alpha=0.64,
        )
    if preset == "semiopaque_water":
        return make_material(
            "semiopaque_water_surface",
            (0.06, 0.58, 0.92, 0.92),
            roughness=0.055,
            specular=0.95,
            transmission=0.03,
            alpha=0.92,
        )
    if preset == "blue_glass_rim":
        return make_material(
            "blue_glass_rim_surface",
            (0.20, 0.86, 1.0, 0.72),
            roughness=0.018,
            specular=1.0,
            transmission=0.18,
            alpha=0.72,
        )
    if preset == "visual_thickened_water":
        return make_material(
            "visual_thickened_water_surface",
            (0.03, 0.48, 0.86, 0.96),
            roughness=0.070,
            specular=0.88,
            transmission=0.00,
            alpha=0.96,
        )
    return make_material(
        "deep_aqua_specular_surface",
        (0.00, 0.36, 0.68, 0.95),
        roughness=0.035,
        specular=1.0,
        transmission=0.00,
        alpha=0.95,
    )


def clear_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()


def setup_cycles(samples: int, gpu_policy: str) -> dict[str, object]:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "Filmic"
    scene.view_settings.look = "Medium High Contrast"
    scene.view_settings.exposure = -0.38
    scene.view_settings.gamma = 0.98
    info: dict[str, object] = {"selected_type": "CPU", "selected_devices": []}
    prefs = bpy.context.preferences.addons["cycles"].preferences
    order = ["CPU"] if gpu_policy == "cpu" else (["CUDA", "CPU"] if gpu_policy == "cuda" else ["OPTIX", "CUDA", "CPU"])
    for dtype in order:
        try:
            prefs.compute_device_type = dtype
            prefs.get_devices()
        except Exception:
            continue
        usable = []
        for dev in prefs.devices:
            dev.use = (dev.type != "CPU") if dtype != "CPU" else (dev.type == "CPU")
            if dev.use:
                usable.append(dev)
        gpu_usable = [dev for dev in usable if dev.type != "CPU"]
        if gpu_usable:
            scene.cycles.device = "GPU"
            info["selected_type"] = dtype
            info["selected_devices"] = [{"name": d.name, "type": d.type} for d in gpu_usable]
            return info
    if gpu_policy != "cpu":
        raise SystemExit("No OPTIX/CUDA device selectable")
    scene.cycles.device = "CPU"
    info["selected_devices"] = [{"name": "CPU", "type": "CPU"}]
    return info


def add_surface(
    vertices: list[tuple[float, float, float]],
    faces: list[tuple[int, ...]],
    material: bpy.types.Material,
    visual_thickness: float,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new("final_alpha05_surface_mesh")
    mesh.from_pydata(vertices, [], faces)
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    mesh.update(calc_edges=True)
    obj = bpy.data.objects.new("final_alpha05_surface", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(material)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    try:
        bpy.ops.object.shade_smooth()
    except RuntimeError:
        pass
    obj.select_set(False)
    if visual_thickness > 0:
        solid = obj.modifiers.new("visual_only_solidify", "SOLIDIFY")
        solid.thickness = visual_thickness
        solid.offset = 0.0
    obj.modifiers.new("weighted_normals", "WEIGHTED_NORMAL")
    return obj


def add_box(
    name: str,
    location: tuple[float, float, float],
    scale: tuple[float, float, float],
    material: bpy.types.Material,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(material)
    return obj


def add_context(preset: str, center: mathutils.Vector, extents: mathutils.Vector, mins: mathutils.Vector, maxs: mathutils.Vector) -> None:
    dark_floor = make_material("dark_matte_floor", (0.065, 0.075, 0.080, 1.0), roughness=0.82, specular=0.05, transmission=0.0, alpha=1.0)
    slot_mat = make_material("subtle_slot_reference", (0.36, 0.38, 0.38, 1.0), roughness=0.55, specular=0.12, transmission=0.0, alpha=1.0)
    frame_mat = make_material("thin_reference_frame", (0.18, 0.24, 0.26, 1.0), roughness=0.64, specular=0.08, transmission=0.0, alpha=1.0)
    dx, dy, dz = float(extents.x), float(extents.y), float(extents.z)
    floor_z = float(mins.z - max(dz * 0.34, 0.0012))
    if preset in {"cutaway_nozzle_floor", "minimal_nozzle_dark"}:
        add_box("low_dark_floor", (float(center.x), float(center.y), floor_z), (dx * 0.42, max(dy * 1.2, 0.006), 0.000045), dark_floor)
    if preset in {"minimal_nozzle_dark", "cutaway_nozzle_floor"}:
        add_box(
            "small_slot_reference",
            (float(mins.x + dx * 0.07), float(center.y), float(center.z)),
            (0.00018, max(dy * 0.34, 0.0013), max(dz * 0.28, 0.0009)),
            slot_mat,
        )
    if preset == "reference_frame_only":
        thickness = max(dz * 0.010, 0.000025)
        y0 = float(mins.y - dy * 0.15)
        y1 = float(maxs.y + dy * 0.15)
        z0 = float(mins.z - dz * 0.15)
        z1 = float(maxs.z + dz * 0.15)
        x = float(mins.x + dx * 0.06)
        add_box("reference_frame_left", (x, y0, float(center.z)), (thickness, thickness, (z1 - z0) * 0.5), frame_mat)
        add_box("reference_frame_right", (x, y1, float(center.z)), (thickness, thickness, (z1 - z0) * 0.5), frame_mat)
        add_box("reference_frame_top", (x, float(center.y), z1), (thickness, (y1 - y0) * 0.5, thickness), frame_mat)
        add_box("reference_frame_bottom", (x, float(center.y), z0), (thickness, (y1 - y0) * 0.5, thickness), frame_mat)


def add_lights(center: mathutils.Vector, extents: mathutils.Vector) -> None:
    bpy.context.scene.world = bpy.data.worlds.new("final_frame_dark_world")
    bpy.context.scene.world.color = (0.010, 0.014, 0.018)
    dx = float(extents.x)
    for name, loc, energy, size in [
        ("soft_key", (center.x - dx * 0.18, center.y - dx * 0.42, center.z + dx * 0.36), 4.6, 0.062),
        ("cool_fill", (center.x + dx * 0.42, center.y + dx * 0.26, center.z + dx * 0.22), 1.15, 0.088),
        ("rim_highlight", (center.x - dx * 0.34, center.y + dx * 0.18, center.z + dx * 0.43), 6.8, 0.028),
    ]:
        data = bpy.data.lights.new(name, type="AREA")
        obj = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(obj)
        obj.location = loc
        data.energy = energy
        data.size = size


def look_at(obj: bpy.types.Object, target: mathutils.Vector) -> None:
    direction = target - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def add_camera(name: str, location: mathutils.Vector, target: mathutils.Vector, *, lens: float = 58.0, ortho_scale: float | None = None) -> bpy.types.Object:
    data = bpy.data.cameras.new(name)
    camera = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(camera)
    camera.location = location
    if ortho_scale is not None:
        data.type = "ORTHO"
        data.ortho_scale = ortho_scale
    else:
        data.type = "PERSP"
        data.lens = lens
    data.clip_start = 0.0001
    data.clip_end = 10.0
    look_at(camera, target)
    return camera


def camera_for_preset(preset: str, center: mathutils.Vector, extents: mathutils.Vector, mins: mathutils.Vector, maxs: mathutils.Vector) -> bpy.types.Object:
    dx = float(extents.x)
    downstream = mathutils.Vector((mins.x + dx * 0.74, center.y, center.z + extents.z * 0.06))
    if preset == "whole_jet_oblique":
        return add_camera("whole_jet_oblique", center + mathutils.Vector((dx * 0.38, -dx * 0.86, dx * 0.32)), center, lens=56.0)
    if preset == "probe_close_final":
        return add_camera("probe_close_final", downstream + mathutils.Vector((dx * 0.10, -dx * 0.22, dx * 0.12)), downstream, lens=72.0)
    if preset == "top_view":
        return add_camera("top_view", downstream + mathutils.Vector((0.0, -dx * 0.02, dx * 0.58)), downstream, ortho_scale=max(dx * 0.25, 0.015))
    if preset == "side_view":
        return add_camera("side_view", downstream + mathutils.Vector((0.0, -dx * 0.42, dx * 0.02)), downstream, ortho_scale=max(dx * 0.28, 0.017))
    if preset == "front_cross_slot":
        return add_camera("front_cross_slot", downstream + mathutils.Vector((dx * 0.42, 0.0, dx * 0.03)), downstream, ortho_scale=max(float(extents.y) * 4.8, 0.018))
    return add_camera("downstream_zoom_oblique", downstream + mathutils.Vector((dx * 0.17, -dx * 0.36, dx * 0.19)), downstream, lens=64.0)


def add_edge_aid(vertices: list[tuple[float, float, float]], mins: mathutils.Vector, maxs: mathutils.Vector) -> None:
    mat = make_material("subtle_edge_aid", (0.00, 0.08, 0.13, 1.0), roughness=0.4, specular=0.1, transmission=0.0, alpha=1.0)
    dx = float(maxs.x - mins.x)
    stride = max(1, len(vertices) // 300)
    for idx, point in enumerate(vertices[::stride]):
        if idx > 300:
            break
        x, y, z = point
        if x < mins.x + dx * 0.45:
            continue
        bpy.ops.mesh.primitive_uv_sphere_add(segments=8, ring_count=4, radius=max(dx * 0.00055, 0.000025), location=(x, y, z))
        bpy.context.object.name = "edge_aid_marker"
        bpy.context.object.data.materials.append(mat)


def render_still(path: Path, camera: bpy.types.Object) -> None:
    bpy.context.scene.camera = camera
    bpy.context.scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def render_multiview(args: argparse.Namespace, cameras: dict[str, bpy.types.Object]) -> list[dict[str, str]]:
    rendered = []
    for key in ["downstream_zoom_oblique", "probe_close_final", "side_view", "top_view"]:
        out = args.output_dir / f"{args.material_preset}_{args.context_preset}_{key}.png"
        render_still(out, cameras[key])
        rendered.append({"camera": key, "path": str(out)})
    return rendered


def main() -> int:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    vertices, faces = load_obj(args.mesh.resolve())
    mins, maxs = bounds(vertices)
    center = (mins + maxs) * 0.5
    extents = maxs - mins
    clear_scene()
    device_info = setup_cycles(args.samples, args.gpu)
    bpy.context.scene.render.resolution_x = args.width
    bpy.context.scene.render.resolution_y = args.height
    material = material_from_preset(args.material_preset)
    visual_thickness = args.visual_thickness_m
    if args.material_preset == "visual_thickened_water" and visual_thickness <= 0:
        visual_thickness = 0.00018
    surface = add_surface(vertices, faces, material, visual_thickness)
    add_context(args.context_preset, center, extents, mins, maxs)
    add_lights(center, extents)
    if args.edge_aid:
        add_edge_aid(vertices, mins, maxs)

    cameras = {
        key: camera_for_preset(key, center, extents, mins, maxs)
        for key in [
            "downstream_zoom_oblique",
            "whole_jet_oblique",
            "probe_close_final",
            "top_view",
            "side_view",
            "front_cross_slot",
        ]
    }
    rendered: list[dict[str, str]] = []
    if args.camera_preset == "multiview_contact":
        rendered = render_multiview(args, cameras)
    else:
        out = args.output_dir / f"{args.material_preset}_{args.context_preset}_{args.camera_preset}.png"
        render_still(out, cameras[args.camera_preset])
        rendered = [{"camera": args.camera_preset, "path": str(out)}]

    summary = {
        "mesh": str(args.mesh.resolve()),
        "material_preset": args.material_preset,
        "context_preset": args.context_preset,
        "camera_preset": args.camera_preset,
        "visual_thickness_m": visual_thickness,
        "edge_aid": args.edge_aid,
        "time_s": args.time_s,
        "point_count": len(vertices),
        "face_count": len(faces),
        "bbox_min": list(mins),
        "bbox_max": list(maxs),
        "bbox_extents": list(extents),
        "device_info": device_info,
        "rendered": rendered,
        "scientific_caveat": "visualization still; scaled KH deformation proxy, not validated atomization",
    }
    if args.summary_json:
        args.summary_json.parent.mkdir(parents=True, exist_ok=True)
        args.summary_json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
