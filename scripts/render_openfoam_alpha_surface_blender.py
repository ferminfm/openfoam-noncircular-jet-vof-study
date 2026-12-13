#!/usr/bin/env python3
"""Render OpenFOAM alpha-surface OBJ frames with headless Blender.

Run with Blender, passing script arguments after ``--``:

  blender --background --python scripts/render_openfoam_alpha_surface_blender.py -- \
    --manifest /tmp/surface_sequence_manifest.json \
    --output-dir /tmp/frames_surface

The input OBJ files should be generated outside Git by
``convert_openfoam_vtp_surface_sequence.py``.
"""

from __future__ import annotations

import argparse
import json
import mathutils
import sys
from pathlib import Path

import bpy


def parse_args() -> argparse.Namespace:
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    parser = argparse.ArgumentParser(
        description="Render a true time-resolved OpenFOAM alpha-surface frame sequence."
    )
    parser.add_argument("--manifest", type=Path, required=True, help="OBJ sequence manifest JSON.")
    parser.add_argument("--output-dir", type=Path, required=True, help="PNG frame output directory.")
    parser.add_argument("--summary-json", type=Path, default=None, help="Optional render summary JSON.")
    parser.add_argument("--width", type=int, default=1280, help="Frame width in pixels.")
    parser.add_argument("--height", type=int, default=720, help="Frame height in pixels.")
    parser.add_argument("--samples", type=int, default=32, help="Render samples.")
    parser.add_argument("--camera-scale", type=float, default=0.078, help="Orthographic scale.")
    parser.add_argument("--max-frames", type=int, default=0, help="Limit rendered frames for tests.")
    parser.add_argument(
        "--view",
        choices=("oblique", "side"),
        default="oblique",
        help="Camera view. oblique preserves cross-slot depth cues; side matches the older view.",
    )
    return parser.parse_args(argv)


def look_at(obj: bpy.types.Object, target: tuple[float, float, float]) -> None:
    direction = mathutils.Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def clear_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()


def make_material(name: str, color: tuple[float, float, float, float]) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    material.diffuse_color = color
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = 0.55
        bsdf.inputs["Metallic"].default_value = 0.0
    return material


def add_text(name: str, location: tuple[float, float, float], size: float) -> bpy.types.Object:
    bpy.ops.object.text_add(location=location, rotation=(0.0, 0.0, 0.0))
    text_obj = bpy.context.object
    text_obj.name = name
    text_obj.data.align_x = "LEFT"
    text_obj.data.align_y = "CENTER"
    text_obj.data.size = size
    text_obj.data.materials.append(make_material(f"{name}_mat", (0.92, 0.95, 1.0, 1.0)))
    return text_obj


def import_obj(path: Path) -> list[bpy.types.Object]:
    before = set(bpy.context.scene.objects)
    if hasattr(bpy.ops.wm, "obj_import"):
        bpy.ops.wm.obj_import(filepath=str(path))
    else:
        bpy.ops.import_scene.obj(filepath=str(path))
    after = set(bpy.context.scene.objects)
    return list(after - before)


def setup_scene(args: argparse.Namespace) -> dict[str, bpy.types.Object]:
    clear_scene()
    bpy.context.scene.render.resolution_x = args.width
    bpy.context.scene.render.resolution_y = args.height
    bpy.context.scene.render.film_transparent = False
    bpy.context.scene.world = bpy.data.worlds.new("KHProxyWorld")
    bpy.context.scene.world.color = (0.015, 0.018, 0.025)

    # Eevee is fast and sufficient for a geometry-evidence animation.
    bpy.context.scene.render.engine = "BLENDER_EEVEE_NEXT"
    bpy.context.scene.eevee.taa_render_samples = args.samples
    if hasattr(bpy.context.scene.eevee, "use_gtao"):
        bpy.context.scene.eevee.use_gtao = True
    if hasattr(bpy.context.scene.eevee, "gtao_distance"):
        bpy.context.scene.eevee.gtao_distance = 0.035
    if hasattr(bpy.context.scene.eevee, "gtao_factor"):
        bpy.context.scene.eevee.gtao_factor = 1.25

    camera_data = bpy.data.cameras.new("Camera")
    camera = bpy.data.objects.new("Camera", camera_data)
    bpy.context.collection.objects.link(camera)
    if args.view == "side":
        camera.location = (0.032, 0.0, 0.085)
    else:
        # The OBJ converter maps OpenFOAM (x,y,z) to Blender (z,x,y).
        # An oblique view keeps axial progression visible while exposing the
        # OpenFOAM y/depth axis that the older side view hid.
        camera.location = (0.055, -0.075, 0.038)
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = args.camera_scale
    camera.data.clip_start = 0.0001
    camera.data.clip_end = 2.0
    look_at(camera, (0.032, 0.0, 0.0))
    bpy.context.scene.camera = camera

    light_data = bpy.data.lights.new("KeyLight", type="AREA")
    light = bpy.data.objects.new("KeyLight", light_data)
    bpy.context.collection.objects.link(light)
    light.location = (0.012, -0.045, 0.065)
    light.data.energy = 620
    light.data.size = 0.06

    fill_data = bpy.data.lights.new("FillLight", type="POINT")
    fill = bpy.data.objects.new("FillLight", fill_data)
    bpy.context.collection.objects.link(fill)
    fill.location = (0.070, 0.050, 0.040)
    fill.data.energy = 70

    title = add_text("Timestamp", (0.0005, 0.0205, 0.0050), 0.00145)
    caveat = add_text("Caveat", (0.0005, -0.0205, 0.0045), 0.00105)
    caveat.data.body = "Scaled high-density KH deformation proxy - not validated atomization"

    axis_material = make_material("AxisMaterial", (0.55, 0.58, 0.64, 1.0))
    mesh = bpy.data.meshes.new("AxialReferenceMesh")
    mesh.from_pydata(
        [
            (0.0, -0.0025, 0.0),
            (0.066, -0.0025, 0.0),
            (0.0, -0.0025, 0.0),
            (0.0, 0.0060, 0.0),
            (0.0, -0.0025, 0.0),
            (0.0, -0.0025, 0.0030),
        ],
        [(0, 1), (2, 3), (4, 5)],
        [],
    )
    axis = bpy.data.objects.new("AxialReference", mesh)
    axis.data.materials.append(axis_material)
    bpy.context.collection.objects.link(axis)

    surface_material = make_material("AlphaSurfaceMaterial", (0.08, 0.64, 0.92, 1.0))
    return {"title": title, "surface_material": surface_material}


def render_sequence(args: argparse.Namespace) -> dict[str, object]:
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    frames = manifest.get("frames", [])
    if args.max_frames and args.max_frames > 0:
        frames = frames[: args.max_frames]
    if not frames:
        raise SystemExit("Manifest contains no frames")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    scene_objects = setup_scene(args)
    active_mesh_objects: list[bpy.types.Object] = []
    outputs: list[dict[str, object]] = []

    for frame in frames:
        for obj in active_mesh_objects:
            bpy.data.objects.remove(obj, do_unlink=True)
        active_mesh_objects = []

        obj_path = Path(frame["obj_path"])
        if not obj_path.exists():
            raise SystemExit(f"Missing OBJ frame: {obj_path}")
        imported = import_obj(obj_path)
        for obj in imported:
            if obj.type == "MESH":
                obj.data.materials.clear()
                obj.data.materials.append(scene_objects["surface_material"])
                bpy.context.view_layer.objects.active = obj
                obj.select_set(True)
                try:
                    bpy.ops.object.shade_smooth()
                except RuntimeError:
                    pass
                obj.select_set(False)
                active_mesh_objects.append(obj)

        time_value = float(frame["time"])
        scene_objects["title"].data.body = f"hp20/U12 alpha=0.5 surface, t = {time_value:.4f} s"
        frame_name = f"surface_{int(frame['index']):04d}.png"
        frame_path = args.output_dir / frame_name
        bpy.context.scene.render.filepath = str(frame_path)
        bpy.ops.render.render(write_still=True)
        outputs.append(
            {
                "index": int(frame["index"]),
                "time": time_value,
                "source_obj": str(obj_path),
                "rendered_frame": str(frame_path),
            }
        )

    summary = {
        "renderer": "blender",
        "view": args.view,
        "manifest": str(args.manifest),
        "output_dir": str(args.output_dir),
        "frame_count": len(outputs),
        "frames": outputs,
        "scientific_caveat": "scaled high-density KH deformation proxy, not validated atomization",
    }
    if args.summary_json:
        args.summary_json.parent.mkdir(parents=True, exist_ok=True)
        args.summary_json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> int:
    args = parse_args()
    summary = render_sequence(args)
    print(f"Rendered {summary['frame_count']} Blender frames to {summary['output_dir']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
