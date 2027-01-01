"""
Headless Blender (`bpy`) 3D "What If" Scene Builder & Renderer.

Run via:
  blender --background --python scene_builder.py -- --project <dir> --mode <preview|full> --fps 24 --res 1280x720
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy  # type: ignore[import-not-found]
from mathutils import Vector  # type: ignore[import-not-found]


def _clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _mat(name: str, rgba: tuple[float, float, float, float], roughness: float = 0.45, metallic: float = 0.0) -> bpy.types.Material:
    m = bpy.data.materials.new(name=name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if rgba[3] < 1.0 and "Alpha" in bsdf.inputs:
            bsdf.inputs["Alpha"].default_value = rgba[3]
    if rgba[3] < 1.0 and hasattr(m, "blend_method"):
        m.blend_method = "BLEND"
    return m


def _box(name: str, loc: tuple[float, float, float], scale: tuple[float, float, float], mat: bpy.types.Material, parent=None) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
    return obj


def _sphere(name: str, loc: tuple[float, float, float], scale: tuple[float, float, float], mat: bpy.types.Material, parent=None, segs: int = 24) -> bpy.types.Object:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=16, radius=0.5, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.shade_smooth()
    obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
    return obj


def _build_bedroom() -> None:
    """Builds a warm stylized 3D bedroom with bookshelf & window for scale contrast."""
    m_floor = _mat("WoodFloor", (0.45, 0.28, 0.14, 1.0), roughness=0.55)
    m_wall = _mat("CreamWall", (0.92, 0.88, 0.80, 1.0), roughness=0.75)
    m_shelf = _mat("ShelfWood", (0.30, 0.18, 0.09, 1.0), roughness=0.5)
    m_desk = _mat("DeskWhite", (0.95, 0.95, 0.97, 1.0), roughness=0.35)
    m_rug = _mat("BlueRug", (0.18, 0.42, 0.72, 1.0), roughness=0.85)
    book_cols = [
        _mat("BookRed", (0.85, 0.22, 0.22, 1.0)),
        _mat("BookTeal", (0.12, 0.65, 0.62, 1.0)),
        _mat("BookGold", (0.92, 0.72, 0.18, 1.0)),
        _mat("BookPurple", (0.48, 0.28, 0.75, 1.0)),
    ]

    # Floor, back wall, left wall, ceiling (warm bright ceiling so no black void!)
    _box("Floor", (0.0, 0.0, -0.05), (9.0, 9.0, 0.1), m_floor)
    _box("Rug", (0.0, 0.0, 0.015), (3.4, 2.4, 0.03), m_rug)
    _box("BackWall", (0.0, 3.2, 2.8), (9.0, 0.15, 5.6), m_wall)
    _box("LeftWall", (-3.8, 0.0, 2.8), (0.15, 9.0, 5.6), m_wall)
    _box("Ceiling", (0.0, 0.0, 5.5), (9.0, 9.0, 0.15), m_wall)

    # Bookshelf on left-back (height = 2.0m so hero growing past 2.0m is visually obvious!)
    _box("BookshelfFrame", (-1.85, 2.65, 1.0), (1.1, 0.45, 2.0), m_shelf)
    for idx, sz in enumerate((0.45, 0.95, 1.45, 1.92)):
        _box(f"ShelfPlank_{idx}", (-1.85, 2.60, sz), (1.05, 0.48, 0.05), m_shelf)
        for bi in range(4):
            _box(f"Book_{idx}_{bi}", (-2.18 + bi * 0.21, 2.55, sz + 0.16), (0.14, 0.28, 0.28), book_cols[(idx + bi) % len(book_cols)])

    # Desk + monitor on right-back
    _box("DeskTop", (2.0, 2.5, 0.75), (1.5, 0.7, 0.07), m_desk)
    _box("DeskLegL", (1.35, 2.5, 0.37), (0.08, 0.6, 0.74), m_shelf)
    _box("DeskLegR", (2.65, 2.5, 0.37), (0.08, 0.6, 0.74), m_shelf)
    _box("Monitor", (2.0, 2.65, 1.12), (0.75, 0.05, 0.44), _mat("Screen", (0.10, 0.14, 0.22, 1.0), roughness=0.2))


def _build_hero() -> dict[str, bpy.types.Object]:
    """Builds a stylized rigged 3D hero anchored at ground z=0 so scaling keeps feet on floor."""
    root = bpy.data.objects.new("HeroRoot", None)
    bpy.context.collection.objects.link(root)
    root.location = (0.0, 0.4, 0.0)

    m_skin = _mat("Skin", (0.98, 0.80, 0.66, 1.0), roughness=0.45)
    m_hoodie = _mat("HoodieBlue", (0.15, 0.45, 0.92, 1.0), roughness=0.55)
    m_pants = _mat("PantsDark", (0.14, 0.16, 0.22, 1.0), roughness=0.65)
    m_shoe = _mat("ShoeWhite", (0.95, 0.95, 0.98, 1.0), roughness=0.35)
    m_hair = _mat("HairDark", (0.12, 0.09, 0.07, 1.0), roughness=0.6)
    m_eye = _mat("EyeBlack", (0.03, 0.03, 0.04, 1.0), roughness=0.15)
    m_eye_white = _mat("EyeWhite", (1.0, 1.0, 1.0, 1.0), roughness=0.2)
    m_mouth = _mat("MouthRed", (0.75, 0.18, 0.20, 1.0), roughness=0.35)

    # Rounded Legs + Shoes
    leg_l = _sphere("LegL", (-0.12, 0.0, 0.36), (0.16, 0.16, 0.56), m_pants, parent=root)
    leg_r = _sphere("LegR", (0.12, 0.0, 0.36), (0.16, 0.16, 0.56), m_pants, parent=root)
    _sphere("ShoeL", (-0.12, -0.05, 0.05), (0.17, 0.27, 0.11), m_shoe, parent=root)
    _sphere("ShoeR", (0.12, -0.05, 0.05), (0.17, 0.27, 0.11), m_shoe, parent=root)

    # Torso (hoodie)
    torso = _sphere("Torso", (0.0, 0.0, 0.88), (0.44, 0.32, 0.54), m_hoodie, parent=root)

    # Rounded Arms pivoted at shoulders
    arm_l_piv = bpy.data.objects.new("ArmLPivot", None)
    bpy.context.collection.objects.link(arm_l_piv)
    arm_l_piv.parent = root
    arm_l_piv.location = (-0.25, 0.0, 1.06)
    _sphere("ArmL", (-0.05, 0.0, -0.18), (0.14, 0.14, 0.40), m_hoodie, parent=arm_l_piv)
    _sphere("HandL", (-0.05, 0.0, -0.39), (0.12, 0.12, 0.12), m_skin, parent=arm_l_piv)

    arm_r_piv = bpy.data.objects.new("ArmRPivot", None)
    bpy.context.collection.objects.link(arm_r_piv)
    arm_r_piv.parent = root
    arm_r_piv.location = (0.25, 0.0, 1.06)
    _sphere("ArmR", (0.05, 0.0, -0.18), (0.14, 0.14, 0.40), m_hoodie, parent=arm_r_piv)
    _sphere("HandR", (0.05, 0.0, -0.39), (0.12, 0.12, 0.12), m_skin, parent=arm_r_piv)

    # Head + Eyes + Brows + Mouth + Hair
    head_piv = bpy.data.objects.new("HeadPivot", None)
    bpy.context.collection.objects.link(head_piv)
    head_piv.parent = root
    head_piv.location = (0.0, 0.0, 1.36)
    _sphere("Head", (0.0, 0.0, 0.0), (0.42, 0.40, 0.44), m_skin, parent=head_piv)
    _sphere("HairCap", (0.0, 0.03, 0.13), (0.44, 0.42, 0.28), m_hair, parent=head_piv)
    _sphere("EyeWL", (-0.09, -0.17, 0.02), (0.09, 0.05, 0.10), m_eye_white, parent=head_piv)
    _sphere("EyeWR", (0.09, -0.17, 0.02), (0.09, 0.05, 0.10), m_eye_white, parent=head_piv)
    _sphere("PupilL", (-0.09, -0.19, 0.02), (0.05, 0.03, 0.06), m_eye, parent=head_piv)
    _sphere("PupilR", (0.09, -0.19, 0.02), (0.05, 0.03, 0.06), m_eye, parent=head_piv)
    brow_l = _box("BrowL", (-0.09, -0.19, 0.09), (0.08, 0.02, 0.02), m_hair, parent=head_piv)
    brow_r = _box("BrowR", (0.09, -0.19, 0.09), (0.08, 0.02, 0.02), m_hair, parent=head_piv)
    mouth = _sphere("Mouth", (0.0, -0.18, -0.09), (0.10, 0.04, 0.04), m_mouth, parent=head_piv)

    # Wispy translucent sneeze/dust mist puffs (small scattered droplets, never a big solid ball)
    m_puff = _mat("MistPuff", (0.95, 0.97, 1.0, 0.28), roughness=1.0)
    puffs = []
    for idx in range(7):
        pf = _sphere(f"MistPuff_{idx}", (0.0, -0.25, 1.24), (0.001, 0.001, 0.001), m_puff, parent=root, segs=14)
        puffs.append(pf)

    return {
        "root": root,
        "torso": torso,
        "head": head_piv,
        "arm_l": arm_l_piv,
        "arm_r": arm_r_piv,
        "brow_l": brow_l,
        "brow_r": brow_r,
        "mouth": mouth,
        "puffs": puffs,
        "leg_l": leg_l,
        "leg_r": leg_r,
    }


def _setup_lighting_and_camera() -> tuple[bpy.types.Object, bpy.types.Object]:
    # 3-Point + Rim Lighting + World Ambient
    if bpy.context.scene.world is None:
        bpy.context.scene.world = bpy.data.worlds.new("World")
    bpy.context.scene.world.use_nodes = True
    bg = bpy.context.scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.72, 0.80, 0.92, 1.0)
        bg.inputs[1].default_value = 0.65

    sun_data = bpy.data.lights.new("KeySun", type="SUN")
    sun_data.energy = 3.6
    sun_data.color = (1.0, 0.95, 0.86)
    sun = bpy.data.objects.new("KeySun", sun_data)
    bpy.context.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(52), math.radians(-20), math.radians(32))

    area_data = bpy.data.lights.new("CoolFill", type="AREA")
    area_data.energy = 190.0
    area_data.color = (0.82, 0.90, 1.0)
    area_data.size = 5.0
    area = bpy.data.objects.new("CoolFill", area_data)
    bpy.context.collection.objects.link(area)
    area.location = (-1.6, -2.8, 3.0)
    area.rotation_euler = (math.radians(48), 0.0, math.radians(-25))

    rim_data = bpy.data.lights.new("RimBack", type="AREA")
    rim_data.energy = 260.0
    rim_data.color = (1.0, 0.88, 0.72)
    rim_data.size = 3.5
    rim = bpy.data.objects.new("RimBack", rim_data)
    bpy.context.collection.objects.link(rim)
    rim.location = (1.8, 2.2, 3.2)
    rim.rotation_euler = (math.radians(125), 0.0, math.radians(25))

    # Camera + TrackTo target
    target = bpy.data.objects.new("CamTarget", None)
    bpy.context.collection.objects.link(target)
    target.location = (0.0, 0.4, 1.1)

    cam_data = bpy.data.cameras.new("MainCam")
    cam_data.lens = 28.0
    cam = bpy.data.objects.new("MainCam", cam_data)
    bpy.context.collection.objects.link(cam)
    cam.location = (0.6, -2.8, 1.45)

    ttc = cam.constraints.new(type="TRACK_TO")
    ttc.target = target
    ttc.track_axis = "TRACK_NEGATIVE_Z"
    ttc.up_axis = "UP_Y"

    bpy.context.scene.camera = cam
    return cam, target


def _apply_beat_keyframes(
    hero: dict[str, bpy.types.Object],
    cam: bpy.types.Object,
    target: bpy.types.Object,
    beat: dict,
    f_start: int,
    f_end: int,
) -> None:
    scale = float(beat.get("hero_scale", 1.0))
    pose = str(beat.get("pose", "idle"))
    expr = str(beat.get("expression", "neutral"))
    cam_mode = str(beat.get("camera", "medium_closeup"))
    prop_action = str(beat.get("prop_action", "none"))

    f_snap = min(f_end - 1, f_start + 6)  # 0.25s snappy transition instead of slow drift!

    # 1. Hero scale (snaps to new scale in 6 frames, then holds with subtle breathing)
    hero["root"].scale = (scale, scale, scale)
    hero["root"].keyframe_insert("scale", frame=f_snap)
    hero["root"].keyframe_insert("scale", frame=f_end - 1)

    # 2. Pose (arms & head tilt — snappy 6-frame transition + lively bobbing)
    if pose == "sneeze_prep":
        al, ar, hd = (math.radians(-70), 0.0, math.radians(-25)), (math.radians(-70), 0.0, math.radians(25)), (math.radians(15), 0.0, 0.0)
    elif pose == "arms_wide":
        al, ar, hd = (math.radians(-20), math.radians(-75), 0.0), (math.radians(-20), math.radians(75), 0.0), (math.radians(-12), 0.0, 0.0)
    elif pose == "crouched_ceiling":
        al, ar, hd = (math.radians(-135), 0.0, 0.0), (math.radians(-135), 0.0, 0.0), (math.radians(22), 0.0, 0.0)
    elif pose == "celebrating":
        al, ar, hd = (math.radians(-155), math.radians(-25), 0.0), (math.radians(-155), math.radians(25), 0.0), (math.radians(-8), 0.0, 0.0)
    else:
        al, ar, hd = (0.0, math.radians(-10), 0.0), (0.0, math.radians(10), 0.0), (0.0, 0.0, 0.0)

    hero["arm_l"].rotation_euler = al
    hero["arm_r"].rotation_euler = ar
    hero["head"].rotation_euler = hd
    for k in ("arm_l", "arm_r", "head"):
        hero[k].keyframe_insert("rotation_euler", frame=f_snap)

    # Continuous secondary motion (bobbing arms & head every 8 frames)
    for fi, f in enumerate(range(f_snap + 8, f_end, 8)):
        wob = 0.08 if fi % 2 == 0 else -0.06
        hero["arm_l"].rotation_euler = (al[0] + wob, al[1], al[2])
        hero["arm_r"].rotation_euler = (ar[0] - wob, ar[1], ar[2])
        hero["head"].rotation_euler = (hd[0] + wob * 0.6, hd[1], hd[2] + wob * 0.5)
        for k in ("arm_l", "arm_r", "head"):
            hero[k].keyframe_insert("rotation_euler", frame=f)

    # 3. Mouth + Eyebrow expression (snappy)
    if expr in ("surprised", "panicked"):
        hero["mouth"].scale = (0.14, 0.05, 0.14)
        hero["brow_l"].rotation_euler = (0.0, math.radians(18 if expr == "panicked" else -15), 0.0)
        hero["brow_r"].rotation_euler = (0.0, math.radians(-18 if expr == "panicked" else 15), 0.0)
    elif expr == "proud":
        hero["mouth"].scale = (0.15, 0.04, 0.06)
        hero["brow_l"].rotation_euler = (0.0, math.radians(-10), 0.0)
        hero["brow_r"].rotation_euler = (0.0, math.radians(10), 0.0)
    else:
        hero["mouth"].scale = (0.09, 0.04, 0.04)
        hero["brow_l"].rotation_euler = (0.0, 0.0, 0.0)
        hero["brow_r"].rotation_euler = (0.0, 0.0, 0.0)
    hero["mouth"].keyframe_insert("scale", frame=f_snap)
    hero["brow_l"].keyframe_insert("rotation_euler", frame=f_snap)
    hero["brow_r"].keyframe_insert("rotation_euler", frame=f_snap)

    # 4. Wispy scattered mist burst (fast 10-frame puff, never a big solid ball)
    puffs = hero["puffs"]
    burst_end = min(f_end - 1, f_snap + 10)
    for idx, pf in enumerate(puffs):
        ang = (idx - 3) * 0.28
        pf.location = (0.0, -0.22, 1.24)
        pf.scale = (0.001, 0.001, 0.001)
        pf.keyframe_insert("location", frame=f_snap)
        pf.keyframe_insert("scale", frame=f_snap)
        if prop_action in ("dust_puff", "sneeze_cloud"):
            r_s = 0.08 if prop_action == "dust_puff" else 0.13
            pf.location = (math.sin(ang) * 0.34, -0.46 - (idx % 3) * 0.08, 1.18 + math.cos(ang * 2) * 0.10)
            pf.scale = (r_s, r_s, r_s)
            pf.keyframe_insert("location", frame=min(burst_end, f_snap + 4))
            pf.keyframe_insert("scale", frame=min(burst_end, f_snap + 4))
            pf.scale = (0.001, 0.001, 0.001)
            pf.keyframe_insert("scale", frame=burst_end)

    # 5. Camera framing (snappy cut in 4 frames + brisk push-in)
    f_cam_cut = min(f_end - 1, f_start + 4)
    hero_chest_z = 1.15 * scale
    target.location = (-0.25 if cam_mode != "medium_closeup" else 0.0, 0.4, min(3.4, hero_chest_z))
    target.keyframe_insert("location", frame=f_cam_cut)
    target.keyframe_insert("location", frame=f_end - 1)

    if cam_mode == "medium_closeup":
        cam.location = (0.35, -2.2, 1.45 * scale)
    elif cam_mode == "wide_low_angle":
        cam.location = (1.1, -4.4, 0.95)
    elif cam_mode == "wide_room":
        cam.location = (1.5, -5.6, 2.2)
    else:
        cam.location = (-1.1, -3.0, 1.55 * scale)
    cam.keyframe_insert("location", frame=f_cam_cut)

    cam.location = (cam.location.x + 0.22, cam.location.y + 0.25, cam.location.z)
    cam.keyframe_insert("location", frame=f_end - 1)


def _enable_compositor_bloom(scene: bpy.types.Scene) -> None:
    """Adds subtle cinematic Fog Glow bloom via Blender's compositor."""
    try:
        scene.use_nodes = True
        tree = scene.node_tree
        if not tree:
            return
        rl = next((n for n in tree.nodes if n.type == "R_LAYERS"), None)
        comp = next((n for n in tree.nodes if n.type == "COMPOSITE"), None)
        if not rl or not comp:
            return
        glare = tree.nodes.new("CompositorNodeGlare")
        glare.glare_type = "FOG_GLOW"
        glare.quality = "MEDIUM"
        glare.threshold = 1.15
        glare.size = 6
        tree.links.new(rl.outputs["Image"], glare.inputs["Image"])
        tree.links.new(glare.outputs["Image"], comp.inputs["Image"])
    except Exception:
        pass


def _try_load_custom_world(world_name: str) -> bool:
    worlds_dir = Path(__file__).resolve().parent / "assets" / "worlds"
    for ext in (".glb", ".gltf"):
        cand = worlds_dir / f"{world_name}{ext}"
        if cand.exists():
            bpy.ops.import_scene.gltf(filepath=str(cand))
            return True
    return False


def _try_load_custom_hero() -> bpy.types.Object | None:
    heroes_dir = Path(__file__).resolve().parent / "assets" / "heroes"
    if not heroes_dir.exists():
        return None
    for cand in sorted(heroes_dir.glob("*.glb")) + sorted(heroes_dir.glob("*.gltf")):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(cand))
        imported = [o for o in bpy.data.objects if o not in before]
        if imported:
            root = bpy.data.objects.new("HeroRoot", None)
            bpy.context.collection.objects.link(root)
            root.location = (0.0, 0.4, 0.0)
            for o in imported:
                if o.parent is None:
                    o.parent = root
            return root
    return None


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--mode", choices=["preview", "full"], default="full")
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--res", default="1280x720")
    args = parser.parse_args(argv)

    w_str, h_str = args.res.lower().split("x")
    width, height = int(w_str), int(h_str)

    synced = json.loads((args.project / "build" / "synced_beats.json").read_text(encoding="utf-8"))
    beats = synced["beats"]
    total_dur = float(synced["total_duration_sec"])
    total_frames = max(1, int(round(total_dur * args.fps)))

    _clear_scene()
    world_name = str(synced.get("world", "bedroom_day"))
    if not _try_load_custom_world(world_name):
        _build_bedroom()
    custom_root = _try_load_custom_hero()
    hero = _build_hero() if custom_root is None else {
        "root": custom_root, "torso": custom_root, "head": custom_root,
        "arm_l": custom_root, "arm_r": custom_root, "brow_l": custom_root,
        "brow_r": custom_root, "mouth": custom_root, "puffs": [],
        "leg_l": custom_root, "leg_r": custom_root,
    }
    cam, target = _setup_lighting_and_camera()

    scene = bpy.context.scene
    engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
    if hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 8 if args.mode == "preview" else 16
    _enable_compositor_bloom(scene)

    scene.render.fps = args.fps
    scene.frame_start = 1
    scene.frame_end = total_frames
    scene.render.image_settings.file_format = "PNG"

    # Keyframe every beat
    beat_mid_frames: list[int] = []
    for b in beats:
        f0 = max(1, int(round(float(b["start_sec"]) * args.fps)) + 1)
        f1 = max(f0 + 2, int(round(float(b["end_sec"]) * args.fps)))
        beat_mid_frames.append((f0 + f1) // 2)
        _apply_beat_keyframes(hero, cam, target, b, f0, f1)

    if args.mode == "preview":
        prev_dir = args.project / "build" / "preview_shots"
        prev_dir.mkdir(parents=True, exist_ok=True)
        scene.render.resolution_x = 640
        scene.render.resolution_y = 360
        for idx, f_mid in enumerate(beat_mid_frames, start=1):
            scene.frame_set(f_mid)
            scene.render.filepath = str(prev_dir / f"shot_{idx:03d}.png")
            bpy.ops.render.render(write_still=True)
    else:
        frames_dir = args.project / "build" / "frames"
        frames_dir.mkdir(parents=True, exist_ok=True)
        scene.render.resolution_x = width
        scene.render.resolution_y = height
        scene.render.filepath = str(frames_dir / "frame_####.png")
        bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
