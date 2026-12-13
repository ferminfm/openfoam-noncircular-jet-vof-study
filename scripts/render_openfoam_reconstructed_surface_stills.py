#!/usr/bin/env python3
"""Render stills from reconstructed OpenFOAM alpha.water visualization meshes.

Run with Blender and pass arguments after ``--``:

  blender --background --python scripts/render_openfoam_reconstructed_surface_stills.py -- \
    --mesh reconstructed.obj --output-dir /tmp/reconstructed-stills \
    --material-preset smooth_deep_aqua --context-preset dark_studio_fluid_only \
    --camera-preset downstream_zoom_oblique
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import bpy
import mathutils


MATERIAL_PRESETS = (
    "smooth_deep_aqua",
    "frosted_translucent_water",
    "semiopaque_blue_surface",
    "glass_with_surface_tint",
)
CONTEXT_PRESETS = ("dark_studio_fluid_only", "minimal_nozzle_reference", "downstream_zoom_context")
CAMERA_PRESETS = (
    "downstream_zoom_oblique",
    "probe_close_final",
    "whole_jet_oblique",
    "front_cross_slot",
    "top_view",
    "side_view",
)
CAVEAT = "Smoothed/thickened surface is a rendering reconstruction from alpha.water data, not additional CFD resolution."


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
    parser.add_argument("--mesh", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--summary-json", type=Path)
    parser.add_argument("--material-preset", choices=MATERIAL_PRESETS, required=True)
    parser.add_argument("--context-preset", choices=CONTEXT_PRESETS, required=True)
    parser.add_argument("--camera-preset", choices=CAMERA_PRESETS, required=True)
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--samples", type=int, default=96)
    parser.add_argument("--gpu", choices=("optix_or_cuda", "cuda", "cpu"), default="optix_or_cuda")
    parser.add_argument("--subdivision-levels", type=int, default=1)
    parser.add_argument("--bevel-m", type=float, default=0.0)
    parser.add_argument("--time-s", type=float, default=0.012)
    parser.add_argument("--show-caveat", action="store_true")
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
                face = tuple(int(token.split("/")[0]) - 1 for token in line.split()[1:])
                if len(face) >= 3:
                    faces.append(face)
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


def make_principled_material(
    name: str,
    color: tuple[float, float, float, float],
    *,
    roughness: float,
    alpha: float,
    specular: float,
    transmission: float,
    emission: float = 0.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = color
    mat.use_nodes = True
    mat.blend_method = "BLEND" if alpha < 0.98 else "OPAQUE"
    mat.show_transparent_back = False
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        set_socket(bsdf, ("Base Color",), color)
        set_socket(bsdf, ("Alpha",), alpha)
        set_socket(bsdf, ("Roughness",), roughness)
        set_socket(bsdf, ("Specular IOR Level", "Specular"), specular)
        set_socket(bsdf, ("Transmission Weight", "Transmission"), transmission)
        set_socket(bsdf, ("IOR",), 1.333)
        set_socket(bsdf, ("Emission Color",), color)
        set_socket(bsdf, ("Emission Strength",), emission)
    return mat


def material_from_preset(preset: str) -> bpy.types.Material:
    if preset == "frosted_translucent_water":
        return make_principled_material(
            "frosted_translucent_water",
            (0.14, 0.72, 0.95, 0.72),
            roughness=0.20,
            alpha=0.72,
            specular=0.82,
            transmission=0.10,
            emission=0.01,
        )
    if preset == "semiopaque_blue_surface":
        return make_principled_material(
            "semiopaque_blue_surface",
            (0.03, 0.42, 0.82, 0.96),
            roughness=0.08,
            alpha=0.96,
            specular=0.90,
            transmission=0.00,
        )
    if preset == "glass_with_surface_tint":
        return make_principled_material(
            "glass_with_surface_tint",
            (0.19, 0.84, 1.00, 0.58),
            roughness=0.025,
            alpha=0.58,
            specular=1.00,
            transmission=0.24,
            emission=0.015,
        )
    return make_principled_material(
        "smooth_deep_aqua",
        (0.00, 0.33, 0.70, 0.98),
        roughness=0.055,
        alpha=0.98,
        specular=1.0,
        transmission=0.00,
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
    scene.view_settings.exposure = -0.42
    scene.view_settings.gamma = 0.98
    prefs = bpy.context.preferences.addons["cycles"].preferences
    order = ["CPU"] if gpu_policy == "cpu" else (["CUDA", "CPU"] if gpu_policy == "cuda" else ["OPTIX", "CUDA", "CPU"])
    for dtype in order:
        try:
            prefs.compute_device_type = dtype
            prefs.get_devices()
        except Exception:
            continue
        selected = []
        for dev in prefs.devices:
            dev.use = (dev.type != "CPU") if dtype != "CPU" else (dev.type == "CPU")
            if dev.use:
                selected.append({"name": dev.name, "type": dev.type})
        if dtype != "CPU" and selected:
            scene.cycles.device = "GPU"
            return {"selected_type": dtype, "selected_devices": selected}
    if gpu_policy != "cpu":
        raise SystemExit("No OPTIX/CUDA device selectable")
    scene.cycles.device = "CPU"
    return {"selected_type": "CPU", "selected_devices": [{"name": "CPU", "type": "CPU"}]}


def add_surface(
    vertices: list[tuple[float, float, float]],
    faces: list[tuple[int, ...]],
    material: bpy.types.Material,
    subdivision_levels: int,
    bevel_m: float,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new("reconstructed_alpha_surface_mesh")
    mesh.from_pydata(vertices, [], faces)
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    mesh.update(calc_edges=True)
    obj = bpy.data.objects.new("reconstructed_alpha_surface", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(material)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    try:
        bpy.ops.object.shade_smooth()
    except RuntimeError:
        pass
    obj.select_set(False)
    if subdivision_levels > 0:
        sub = obj.modifiers.new("visual_surface_subdivision", "SUBSURF")
        sub.levels = subdivision_levels
        sub.render_levels = subdivision_levels
    if bevel_m > 0:
        bevel = obj.modifiers.new("tiny_visual_bevel", "BEVEL")
        bevel.width = bevel_m
        bevel.segments = 2
        bevel.affect = "EDGES"
    obj.modifiers.new("weighted_normals", "WEIGHTED_NORMAL")
    return obj


def add_box(
    name: str,
    location: tuple[float, float, float],
    scale: tuple[float, float, float],
    material: bpy.types.Material,
) -> None:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(material)


def add_context(preset: str, center: mathutils.Vector, extents: mathutils.Vector, mins: mathutils.Vector, maxs: mathutils.Vector) -> None:
    dark = make_principled_material("charcoal_matte_context", (0.055, 0.063, 0.068, 1.0), roughness=0.86, alpha=1.0, specular=0.05, transmission=0.0)
    metal = make_principled_material("subtle_nozzle_reference", (0.28, 0.30, 0.31, 1.0), roughness=0.52, alpha=1.0, specular=0.20, transmission=0.0)
    dx, dy, dz = float(extents.x), float(extents.y), float(extents.z)
    floor_z = float(mins.z - max(dz * 0.38, 0.0013))
    if preset in {"minimal_nozzle_reference", "downstream_zoom_context"}:
        add_box("low_dark_floor", (float(center.x), float(center.y), floor_z), (dx * 0.38, max(dy * 1.2, 0.006), 0.000045), dark)
    if preset == "minimal_nozzle_reference":
        add_box(
            "slot_exit_reference",
            (float(mins.x + dx * 0.07), float(center.y), float(center.z)),
            (0.00017, max(dy * 0.32, 0.0012), max(dz * 0.24, 0.0008)),
            metal,
        )
    if preset == "downstream_zoom_context":
        add_box(
            "downstream_scale_reference",
            (float(mins.x + dx * 0.57), float(maxs.y + dy * 0.45), float(mins.z - dz * 0.04)),
            (dx * 0.16, max(dy * 0.018, 0.000035), max(dz * 0.018, 0.000035)),
            metal,
        )


def add_lights(center: mathutils.Vector, extents: mathutils.Vector) -> None:
    world = bpy.data.worlds.new("reconstructed_dark_world")
    world.color = (0.008, 0.011, 0.015)
    bpy.context.scene.world = world
    dx = float(extents.x)
    settings = [
        ("large_soft_key", (center.x + dx * 0.12, center.y - dx * 0.50, center.z + dx * 0.38), 5.8, 0.075),
        ("thin_rim_light", (center.x - dx * 0.30, center.y + dx * 0.30, center.z + dx * 0.34), 7.6, 0.030),
        ("low_fill", (center.x + dx * 0.55, center.y + dx * 0.15, center.z + dx * 0.10), 1.1, 0.090),
    ]
    for name, loc, energy, size in settings:
        data = bpy.data.lights.new(name, type="AREA")
        obj = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(obj)
        obj.location = loc
        data.energy = energy
        data.size = size


def add_caveat_label(camera: bpy.types.Object, center: mathutils.Vector, extents: mathutils.Vector) -> bpy.types.Object:
    mat = make_principled_material(
        "small_caveat_text",
        (0.78, 0.86, 0.90, 1.0),
        roughness=0.5,
        alpha=1.0,
        specular=0.0,
        transmission=0.0,
    )
    bpy.ops.object.text_add(location=(center.x, center.y, center.z))
    obj = bpy.context.object
    obj.name = "render_reconstruction_caveat"
    obj.data.body = "render reconstruction from alpha.water data - not additional CFD resolution"
    obj.data.align_x = "CENTER"
    obj.data.align_y = "CENTER"
    obj.data.size = max(float(max(extents)) * 0.018, 0.00055)
    obj.data.materials.append(mat)
    direction = camera.location - center
    up = camera.matrix_world.to_quaternion() @ mathutils.Vector((0.0, 1.0, 0.0))
    obj.location = center + direction.normalized() * float(max(extents)) * 0.11 - up * float(max(extents)) * 0.16
    obj.rotation_euler = camera.rotation_euler
    return obj


def look_at(obj: bpy.types.Object, target: mathutils.Vector) -> None:
    direction = target - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def add_camera(
    name: str,
    location: mathutils.Vector,
    target: mathutils.Vector,
    *,
    lens: float = 62.0,
    ortho_scale: float | None = None,
) -> bpy.types.Object:
    data = bpy.data.cameras.new(name)
    camera = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(camera)
    camera.location = location
    if ortho_scale is None:
        data.type = "PERSP"
        data.lens = lens
    else:
        data.type = "ORTHO"
        data.ortho_scale = ortho_scale
    data.clip_start = 0.0001
    data.clip_end = 10.0
    look_at(camera, target)
    return camera


def camera_for_preset(preset: str, center: mathutils.Vector, extents: mathutils.Vector, mins: mathutils.Vector) -> bpy.types.Object:
    dx = float(extents.x)
    downstream = mathutils.Vector((mins.x + dx * 0.74, center.y, center.z + extents.z * 0.05))
    if preset == "probe_close_final":
        return add_camera("probe_close_final", downstream + mathutils.Vector((dx * 0.09, -dx * 0.20, dx * 0.11)), downstream, lens=78.0)
    if preset == "whole_jet_oblique":
        return add_camera("whole_jet_oblique", center + mathutils.Vector((dx * 0.36, -dx * 0.84, dx * 0.34)), center, lens=58.0)
    if preset == "front_cross_slot":
        return add_camera("front_cross_slot", downstream + mathutils.Vector((dx * 0.43, 0.0, dx * 0.04)), downstream, ortho_scale=max(float(extents.y) * 4.4, 0.016))
    if preset == "top_view":
        return add_camera("top_view", downstream + mathutils.Vector((0.0, -dx * 0.015, dx * 0.58)), downstream, ortho_scale=max(dx * 0.24, 0.014))
    if preset == "side_view":
        return add_camera("side_view", center + mathutils.Vector((0.0, -dx * 0.62, dx * 0.05)), center, ortho_scale=max(dx * 0.34, 0.018))
    return add_camera("downstream_zoom_oblique", downstream + mathutils.Vector((dx * 0.17, -dx * 0.34, dx * 0.18)), downstream, lens=70.0)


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
    surface = add_surface(vertices, faces, material, args.subdivision_levels, args.bevel_m)
    add_context(args.context_preset, center, extents, mins, maxs)
    add_lights(center, extents)
    camera = camera_for_preset(args.camera_preset, center, extents, mins)
    bpy.context.scene.camera = camera
    if args.show_caveat:
        add_caveat_label(camera, center, extents)
    out = args.output_dir / f"{args.material_preset}_{args.context_preset}_{args.camera_preset}.png"
    bpy.context.scene.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)

    summary = {
        "mesh": str(args.mesh.resolve()),
        "material_preset": args.material_preset,
        "context_preset": args.context_preset,
        "camera_preset": args.camera_preset,
        "width": args.width,
        "height": args.height,
        "samples": args.samples,
        "subdivision_levels": args.subdivision_levels,
        "bevel_m": args.bevel_m,
        "time_s": args.time_s,
        "show_caveat": args.show_caveat,
        "point_count": len(vertices),
        "face_count": len(faces),
        "bbox_min": list(mins),
        "bbox_max": list(maxs),
        "bbox_extents": list(extents),
        "device_info": device_info,
        "rendered": [{"camera": args.camera_preset, "path": str(out)}],
        "surface_object": surface.name,
        "caveat": CAVEAT,
    }
    if args.summary_json:
        args.summary_json.parent.mkdir(parents=True, exist_ok=True)
        args.summary_json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
