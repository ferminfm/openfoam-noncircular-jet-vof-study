#!/usr/bin/env python3
"""Render the OpenFOAM hp20/U12 alpha-surface showcase with Blender Cycles.

Run with Blender and pass script arguments after ``--``:

  blender --background --python scripts/render_openfoam_showcase_hd_blender.py -- \
    --manifest /path/to/RENDER_SOURCE_MANIFEST.json \
    --output-dir /tmp/openfoam_showcase_frames \
    --mode hero_sequence

Generated frames, videos, Blender files, and raw geometry stay outside Git.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path
from typing import Any

import bpy
import mathutils


CAVEAT = "scaled KH deformation proxy - not validated atomization"


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--summary-json", type=Path)
    parser.add_argument(
        "--mode",
        choices=(
            "hero_sequence",
            "multiview_sequence",
            "final_frame_flyby",
            "hero_stills",
            "technical_overlay",
        ),
        required=True,
    )
    parser.add_argument("--palette", choices=("dark_studio", "light_lab"), default="dark_studio")
    parser.add_argument("--width", type=int, default=1920)
    parser.add_argument("--height", type=int, default=1080)
    parser.add_argument("--samples", type=int, default=48)
    parser.add_argument("--device", choices=("OPTIX", "CUDA", "CPU", "AUTO"), default="OPTIX")
    parser.add_argument("--frame-indices", default="", help="Comma-separated frame indices.")
    parser.add_argument("--max-frames", type=int, default=0)
    parser.add_argument("--flyby-frames", type=int, default=72)
    parser.add_argument("--final-frame-index", type=int, default=-1)
    parser.add_argument("--disable-labels", action="store_true")
    return parser.parse_args(argv)


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def normalize_frames(data: dict[str, Any]) -> list[dict[str, Any]]:
    raw_frames = data.get("frame_list") or data.get("frames") or []
    frames: list[dict[str, Any]] = []
    for i, frame in enumerate(raw_frames):
        obj_path = Path(frame["obj_path"])
        bbox = frame.get("bbox") or frame.get("transformed_bbox")
        if not bbox:
            manifest_path = frame.get("manifest_path")
            if manifest_path:
                bbox = load_json(Path(manifest_path))["bbox"]
        frames.append(
            {
                "index": int(frame.get("index", i)),
                "time": float(frame.get("time_s", frame.get("time", 0.0))),
                "time_dir": frame.get("time_dir", ""),
                "obj_path": str(obj_path),
                "manifest_path": frame.get("manifest_path"),
                "source_vtp": frame.get("source_vtp"),
                "touches_outlet": bool(frame.get("touches_outlet", False)),
                "topology_altered_for_rendering": bool(frame.get("topology_altered_for_rendering", False)),
                "bbox": bbox,
            }
        )
    if not frames:
        raise SystemExit("Render manifest contains no frames")
    return frames


def vector_min(values: list[list[float]]) -> list[float]:
    return [min(v[i] for v in values) for i in range(3)]


def vector_max(values: list[list[float]]) -> list[float]:
    return [max(v[i] for v in values) for i in range(3)]


def sequence_bbox(frames: list[dict[str, Any]]) -> dict[str, list[float]]:
    return {
        "min": vector_min([frame["bbox"]["min"] for frame in frames]),
        "max": vector_max([frame["bbox"]["max"] for frame in frames]),
    }


def bbox_center_extents(bbox: dict[str, list[float]]) -> tuple[mathutils.Vector, mathutils.Vector]:
    mins = mathutils.Vector(bbox["min"])
    maxs = mathutils.Vector(bbox["max"])
    return (mins + maxs) * 0.5, maxs - mins


def clear_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()


def set_input(node: bpy.types.Node, name: str, value: Any) -> None:
    if name in node.inputs:
        node.inputs[name].default_value = value


def principled(
    name: str,
    color: tuple[float, float, float, float],
    roughness: float,
    metallic: float = 0.0,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    material.diffuse_color = color
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        set_input(bsdf, "Base Color", color)
        set_input(bsdf, "Alpha", color[3])
        set_input(bsdf, "Metallic", metallic)
        set_input(bsdf, "Roughness", roughness)
        set_input(bsdf, "Specular IOR Level", 0.78)
        set_input(bsdf, "Coat Weight", 0.20)
        set_input(bsdf, "Coat Roughness", roughness * 0.7)
        set_input(bsdf, "Emission Color", color)
        set_input(bsdf, "Emission Strength", emission_strength)
    material.blend_method = "OPAQUE"
    return material


def emission(name: str, color: tuple[float, float, float, float], strength: float) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    material.diffuse_color = color
    material.use_nodes = True
    nodes = material.node_tree.nodes
    for node in list(nodes):
        nodes.remove(node)
    emit = nodes.new(type="ShaderNodeEmission")
    emit.inputs["Color"].default_value = color
    emit.inputs["Strength"].default_value = strength
    out = nodes.new(type="ShaderNodeOutputMaterial")
    material.node_tree.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return material


def setup_cycles(samples: int, requested: str) -> dict[str, Any]:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "Filmic"
    scene.view_settings.look = "Medium High Contrast"
    scene.view_settings.exposure = -0.55
    scene.view_settings.gamma = 1.0
    info: dict[str, Any] = {"requested": requested, "selected": "CPU", "devices": []}
    prefs = bpy.context.preferences.addons["cycles"].preferences
    order = ["OPTIX", "CUDA", "CPU"] if requested == "AUTO" else [requested]
    for device_type in order:
        try:
            prefs.compute_device_type = device_type
            prefs.get_devices()
        except Exception as exc:
            info.setdefault("errors", []).append(f"{device_type}: {type(exc).__name__}: {exc}")
            continue
        usable = []
        for device in prefs.devices:
            device.use = device.type != "CPU" if device_type != "CPU" else device.type == "CPU"
            if device.use:
                usable.append({"name": device.name, "type": device.type})
        if usable and device_type != "CPU":
            scene.cycles.device = "GPU"
            info.update({"selected": device_type, "devices": usable})
            return info
        if usable and device_type == "CPU":
            scene.cycles.device = "CPU"
            info.update({"selected": "CPU", "devices": usable})
            return info
    raise SystemExit("Cycles could not select a render device")


def look_at(obj: bpy.types.Object, target: mathutils.Vector) -> None:
    direction = target - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def add_camera(name: str, location: tuple[float, float, float], target: mathutils.Vector, ortho_scale: float) -> bpy.types.Object:
    data = bpy.data.cameras.new(name)
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    data.type = "ORTHO"
    data.ortho_scale = ortho_scale
    data.clip_start = 0.00005
    data.clip_end = 10.0
    look_at(obj, target)
    return obj


def add_box(name: str, location: tuple[float, float, float], scale: tuple[float, float, float], material: bpy.types.Material) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(material)
    return obj


def add_text(camera: bpy.types.Object, name: str, body: str, x: float, y: float, size: float, material: bpy.types.Material) -> bpy.types.Object:
    bpy.ops.object.text_add(location=(x, y, -0.42), rotation=(0.0, 0.0, 0.0))
    obj = bpy.context.object
    obj.name = name
    obj.parent = camera
    obj.data.body = body
    obj.data.align_x = "LEFT"
    obj.data.align_y = "CENTER"
    obj.data.size = size
    obj.data.materials.append(material)
    obj["label_camera"] = camera.name
    return obj


def palette_materials(palette: str) -> dict[str, bpy.types.Material]:
    if palette == "light_lab":
        return {
            "water": principled("single_global_liquid_cyan", (0.02, 0.48, 0.78, 1.0), 0.18, emission_strength=0.08),
            "floor": principled("matte_neutral_floor", (0.74, 0.76, 0.75, 1.0), 0.43),
            "wall": principled("neutral_lab_wall", (0.86, 0.88, 0.88, 1.0), 0.48),
            "side": principled("soft_gray_side_wall", (0.70, 0.73, 0.74, 1.0), 0.50),
            "nozzle": principled("brushed_dark_nozzle", (0.08, 0.09, 0.09, 1.0), 0.34, 0.25),
            "label": emission("dark_label_text", (0.05, 0.06, 0.07, 1.0), 0.75),
        }
    return {
        "water": principled("single_global_liquid_deep_teal", (0.00, 0.27, 0.38, 1.0), 0.18, emission_strength=0.12),
        "floor": principled("matte_graphite_floor", (0.09, 0.10, 0.10, 1.0), 0.42),
        "wall": principled("dark_studio_back_wall", (0.055, 0.065, 0.075, 1.0), 0.44),
        "side": principled("cool_dark_side_wall", (0.075, 0.095, 0.105, 1.0), 0.46),
        "nozzle": principled("brushed_dark_metal_nozzle", (0.07, 0.08, 0.08, 1.0), 0.34, 0.25),
        "label": emission("light_label_text", (0.92, 0.96, 1.0, 1.0), 1.15),
    }


def add_context(center: mathutils.Vector, extents: mathutils.Vector, bbox: dict[str, list[float]], mats: dict[str, bpy.types.Material]) -> dict[str, float]:
    xmin, ymin, zmin = bbox["min"]
    xmax, ymax, zmax = bbox["max"]
    dx, dy, dz = float(extents.x), float(extents.y), float(extents.z)
    pad_y = max(dy * 2.7, 0.009)
    floor_z = zmin - max(dz * 0.34, 0.00135)
    length = dx * 1.12
    add_box("matte_floor", (center.x, center.y, floor_z), (length * 0.55, pad_y, 0.00010), mats["floor"])
    add_box("studio_back_wall", (center.x, ymax + pad_y * 0.48, center.z), (length * 0.55, 0.00010, max(dz * 2.1, 0.007)), mats["wall"])
    add_box("studio_side_wall", (xmin - dx * 0.035, center.y, center.z), (0.00010, pad_y, max(dz * 2.1, 0.007)), mats["side"])
    add_box("rectangular_slot_face_plate", (xmin - dx * 0.010, center.y, center.z), (0.00025, max(dy * 0.90, 0.0032), max(dz * 0.72, 0.0020)), mats["nozzle"])
    add_box("rectangular_slot_interior_shadow", (xmin + dx * 0.004, center.y, center.z), (0.00012, max(dy * 0.55, 0.0020), max(dz * 0.40, 0.00115)), mats["wall"])
    return {"floor_z": floor_z, "pad_y": pad_y}


def add_lighting(center: mathutils.Vector, extents: mathutils.Vector, palette: str) -> None:
    world = bpy.data.worlds.new("openfoam_showcase_world")
    world.color = (0.030, 0.034, 0.038) if palette == "dark_studio" else (0.82, 0.84, 0.86)
    bpy.context.scene.world = world
    dx = float(extents.x)
    light_specs = [
        ("key_area", (center.x - dx * 0.08, center.y - dx * 0.72, center.z + dx * 0.55), 0.70 if palette == "dark_studio" else 0.90, 0.075),
        ("fill_area", (center.x + dx * 0.40, center.y + dx * 0.55, center.z + dx * 0.36), 0.16 if palette == "dark_studio" else 0.30, 0.120),
        ("rim_area", (center.x - dx * 0.28, center.y + dx * 0.18, center.z + dx * 0.68), 0.36, 0.050),
    ]
    for name, loc, energy, size in light_specs:
        data = bpy.data.lights.new(name, type="AREA")
        obj = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(obj)
        obj.location = loc
        data.energy = energy
        data.size = size


def load_obj_mesh(path: Path) -> tuple[list[tuple[float, float, float]], list[tuple[int, ...]]]:
    vertices: list[tuple[float, float, float]] = []
    faces: list[tuple[int, ...]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.startswith("v "):
                _, x, y, z = line.split()[:4]
                vertices.append((float(x), float(y), float(z)))
            elif line.startswith("f "):
                face = tuple(int(token.split("/")[0]) - 1 for token in line.split()[1:])
                if len(face) >= 3:
                    faces.append(face)
    if not vertices or not faces:
        raise SystemExit(f"OBJ has no parseable mesh: {path}")
    return vertices, faces


def make_surface(frame: dict[str, Any], material: bpy.types.Material) -> bpy.types.Object:
    vertices, faces = load_obj_mesh(Path(frame["obj_path"]))
    mesh = bpy.data.meshes.new(f"alpha05_surface_{frame['index']:04d}")
    mesh.from_pydata(vertices, [], faces)
    mesh.update(calc_edges=False)
    obj = bpy.data.objects.new(mesh.name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(material)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    try:
        bpy.ops.object.shade_smooth()
    except RuntimeError:
        pass
    obj.select_set(False)
    obj.modifiers.new("weighted_normals_for_render_readability", "WEIGHTED_NORMAL")
    return obj


def remove_object(obj: bpy.types.Object | None) -> None:
    if obj is None or obj.name not in bpy.data.objects:
        return
    mesh = obj.data if hasattr(obj, "data") else None
    bpy.data.objects.remove(obj, do_unlink=True)
    if mesh and getattr(mesh, "users", 0) == 0:
        bpy.data.meshes.remove(mesh)


def pick_frames(frames: list[dict[str, Any]], indices: str, max_frames: int) -> list[dict[str, Any]]:
    if indices:
        wanted = {int(v.strip()) for v in indices.split(",") if v.strip()}
        selected = [frame for frame in frames if int(frame["index"]) in wanted]
    else:
        selected = list(frames)
    if max_frames > 0 and len(selected) > max_frames:
        selected = [selected[round(i * (len(selected) - 1) / (max_frames - 1))] for i in range(max_frames)]
    return selected


def setup_scene(args: argparse.Namespace, frames: list[dict[str, Any]]) -> dict[str, Any]:
    clear_scene()
    scene = bpy.context.scene
    scene.render.resolution_x = args.width
    scene.render.resolution_y = args.height
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    device = setup_cycles(args.samples, args.device)
    bbox = sequence_bbox(frames)
    center, extents = bbox_center_extents(bbox)
    mats = palette_materials(args.palette)
    context = add_context(center, extents, bbox, mats)
    add_lighting(center, extents, args.palette)
    dx, dy, dz = float(extents.x), float(extents.y), float(extents.z)
    target = mathutils.Vector((center.x + dx * 0.06, center.y, center.z))
    cameras = {
        "hero": add_camera("hero_downstream_oblique", (center.x + dx * 0.30, center.y - dx * 1.18, center.z + dx * 0.38), target, max(dx * 1.06, 0.064)),
        "side": add_camera("whole_jet_side", (center.x + dx * 0.10, center.y - dx * 1.62, center.z + dx * 0.06), target, max(dx * 1.07, 0.064)),
        "top": add_camera("slot_aspect_top", (center.x + dx * 0.05, center.y - dx * 0.02, center.z + dx * 1.48), target, max(dx * 1.08, 0.065)),
        "probe": add_camera("close_probe", (center.x + dx * 0.52, center.y - dx * 0.72, center.z + dx * 0.25), mathutils.Vector((center.x + dx * 0.55, center.y, center.z)), max(dx * 0.40, 0.024)),
    }
    if not args.disable_labels:
        for camera in cameras.values():
            add_text(camera, f"{camera.name}_title", "hp20/U12 alpha.water=0.5 surface", -0.031, 0.0165, 0.00175, mats["label"])
            add_text(camera, f"{camera.name}_time", "t = 0.0000 s", -0.031, 0.0130, 0.00125, mats["label"])
            add_text(camera, f"{camera.name}_caveat", CAVEAT, -0.031, -0.0178, 0.00102, mats["label"])
    return {
        "device": device,
        "bbox": bbox,
        "center": center,
        "extents": extents,
        "materials": mats,
        "cameras": cameras,
        "context": context,
    }


def set_labels(time_value: float, outlet: bool) -> None:
    suffix = " (outlet-limited)" if outlet else ""
    for obj in bpy.data.objects:
        if obj.type == "FONT" and obj.name.endswith("_time"):
            obj.data.body = f"t = {time_value:.4f} s{suffix}"


def render_still(path: Path, camera: bpy.types.Object) -> None:
    for obj in bpy.data.objects:
        if obj.type == "FONT" and "label_camera" in obj:
            hidden = obj["label_camera"] != camera.name
            obj.hide_viewport = hidden
            obj.hide_render = hidden
    bpy.context.scene.camera = camera
    bpy.context.scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def render_frame_views(args: argparse.Namespace, frames: list[dict[str, Any]], views: list[str]) -> dict[str, Any]:
    state = setup_scene(args, frames)
    selected = pick_frames(frames, args.frame_indices, args.max_frames)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    current: bpy.types.Object | None = None
    rendered: list[dict[str, Any]] = []
    for frame in selected:
        start = time.time()
        remove_object(current)
        current = make_surface(frame, state["materials"]["water"])
        set_labels(float(frame["time"]), bool(frame["touches_outlet"]))
        record: dict[str, Any] = {"index": frame["index"], "time": frame["time"], "touches_outlet": frame["touches_outlet"], "views": {}}
        for view in views:
            out_dir = args.output_dir if len(views) == 1 else args.output_dir / view
            out_dir.mkdir(parents=True, exist_ok=True)
            out = out_dir / f"{view}_{frame['index']:04d}.png"
            render_still(out, state["cameras"][view])
            record["views"][view] = str(out)
        record["elapsed_s"] = round(time.time() - start, 3)
        rendered.append(record)
    remove_object(current)
    return summary(args, state, rendered)


def render_flyby(args: argparse.Namespace, frames: list[dict[str, Any]]) -> dict[str, Any]:
    state = setup_scene(args, frames)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    source = frames[args.final_frame_index] if args.final_frame_index >= 0 else frames[-1]
    surface = make_surface(source, state["materials"]["water"])
    set_labels(float(source["time"]), bool(source["touches_outlet"]))
    center: mathutils.Vector = state["center"]
    extents: mathutils.Vector = state["extents"]
    camera = state["cameras"]["hero"]
    radius = float(extents.x) * 1.10
    rendered: list[dict[str, Any]] = []
    for i in range(args.flyby_frames):
        start = time.time()
        frac = i / max(args.flyby_frames - 1, 1)
        theta = math.radians(-72.0 + 126.0 * frac)
        camera.location = (
            float(center.x + math.cos(theta) * radius * 0.38),
            float(center.y + math.sin(theta) * radius),
            float(center.z + extents.x * (0.30 + 0.10 * math.sin(math.pi * frac))),
        )
        look_at(camera, mathutils.Vector((center.x + extents.x * 0.06, center.y, center.z)))
        camera.data.ortho_scale = max(float(extents.x) * 0.92, 0.055)
        out = args.output_dir / f"flyby_{i:04d}.png"
        render_still(out, camera)
        rendered.append({"index": i, "time": source["time"], "source_frame_index": source["index"], "rendered_frame": str(out), "elapsed_s": round(time.time() - start, 3)})
    remove_object(surface)
    return summary(args, state, rendered)


def render_hero_stills(args: argparse.Namespace, frames: list[dict[str, Any]]) -> dict[str, Any]:
    state = setup_scene(args, frames)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    safe = [f for f in frames if not f["touches_outlet"]]
    late_safe = safe[-1] if safe else frames[-1]
    mid = safe[len(safe) // 2] if safe else frames[len(frames) // 2]
    stills = [
        ("hero", late_safe, "hero"),
        ("side", late_safe, "side"),
        ("top", late_safe, "top"),
        ("probe", mid, "probe"),
    ]
    current: bpy.types.Object | None = None
    rendered: list[dict[str, Any]] = []
    for name, frame, view in stills:
        start = time.time()
        remove_object(current)
        current = make_surface(frame, state["materials"]["water"])
        set_labels(float(frame["time"]), bool(frame["touches_outlet"]))
        out = args.output_dir / f"openfoam_hp20_u12_{name}_still.png"
        render_still(out, state["cameras"][view])
        rendered.append({"name": name, "index": frame["index"], "time": frame["time"], "touches_outlet": frame["touches_outlet"], "view": view, "rendered_frame": str(out), "elapsed_s": round(time.time() - start, 3)})
    remove_object(current)
    return summary(args, state, rendered)


def summary(args: argparse.Namespace, state: dict[str, Any], rendered: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "mode": args.mode,
        "palette": args.palette,
        "resolution": {"width": args.width, "height": args.height},
        "samples": args.samples,
        "device_info": state["device"],
        "bbox": state["bbox"],
        "frame_count": len(rendered),
        "frames": rendered,
        "caveat": CAVEAT,
        "geometry_interpolation": False,
        "single_liquid_material": state["materials"]["water"].name,
        "output_dir": str(args.output_dir.resolve()),
    }


def main() -> int:
    args = parse_args()
    data = load_json(args.manifest.resolve())
    frames = normalize_frames(data)
    if args.mode == "hero_sequence" or args.mode == "technical_overlay":
        result = render_frame_views(args, frames, ["hero"])
    elif args.mode == "multiview_sequence":
        result = render_frame_views(args, frames, ["hero", "side", "top", "probe"])
    elif args.mode == "final_frame_flyby":
        result = render_flyby(args, frames)
    elif args.mode == "hero_stills":
        result = render_hero_stills(args, frames)
    else:
        raise SystemExit(f"Unhandled mode: {args.mode}")
    result["manifest"] = str(args.manifest.resolve())
    result["scientific_status"] = "OpenFOAM VOF exploratory scaled high-density gas proxy; no atomization, breakup, or validation claim."
    if args.summary_json:
        args.summary_json.parent.mkdir(parents=True, exist_ok=True)
        args.summary_json.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
