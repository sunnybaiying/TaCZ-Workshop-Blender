"""Generate localized copies (en, ru) of the exported .blend assets."""
import re
import shutil
import sys
from pathlib import Path

import bpy

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from tacz_workshop import i18n

CJK = re.compile(r"[\u4e00-\u9fff]")


def _copy_ui(source, target, key):
    try:
        data = source.id_properties_ui(key).as_dict()
    except Exception:
        return {}
    keep = {}
    for name in ("description", "default", "min", "max", "soft_min", "soft_max",
                 "subtype", "step"):
        if name in data and data[name] is not None:
            keep[name] = data[name]
    return keep


def _rename_props(idblock, translate, prop_map, kind):
    for key in list(idblock.keys()):
        new = translate(key)
        if new == key:
            continue
        value = idblock[key]
        ui = _copy_ui(idblock, key, key)
        del idblock[key]
        idblock[new] = value
        prop_map.setdefault(key, new)
        if ui:
            if "description" in ui:
                ui["description"] = translate(ui["description"])
            try:
                idblock.id_properties_ui(new).update(**ui)
            except Exception as exc:
                print(f"warning: ui {kind} {new}: {exc}")


def localize_blend(src, dst, lang):
    translate = lambda text: i18n.translate_asset(text, lang)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        dst.unlink()
    bpy.ops.wm.open_mainfile(filepath=str(src), load_ui=False, use_scripts=False)
    d = bpy.data
    scene = d.scenes[0] if d.scenes else None
    # asset files store collections unlinked; link them so the armature can be
    # edited in edit mode, then unlink again before saving.
    for col in d.collections:
        if col.name not in scene.collection.children:
            try:
                scene.collection.children.link(col)
            except Exception:
                pass
    bpy.context.view_layer.update()

    prop_map = {}
    for group in (d.objects, d.meshes, d.materials, d.armatures, d.collections):
        for block in group:
            if block.keys():
                _rename_props(block, translate, prop_map, type(block).__name__)

    bones = {}
    arrays = [o for o in d.objects if o.type == "ARMATURE"]
    for obj in arrays:
        for pb in obj.pose.bones:
            _rename_props(pb, translate, prop_map, "PoseBone")
        bone_map = {}
        for bone in obj.data.bones:
            new = translate(bone.name)
            if new != bone.name:
                bone_map[bone.name] = new
                bones[bone.name] = new
        if bone_map:
            bpy.ops.object.select_all(action="DESELECT")
            obj.select_set(True)
            bpy.context.view_layer.objects.active = obj
            if obj.mode != "OBJECT":
                bpy.ops.object.mode_set(mode="OBJECT")
            bpy.ops.object.mode_set(mode="EDIT")
            edit_bones = obj.data.edit_bones
            for old, new in bone_map.items():
                edit_bones[old].name = new
            bpy.ops.object.mode_set(mode="OBJECT")
            for old, new in bone_map.items():
                if new not in obj.data.bones:
                    raise RuntimeError(f"bone rename failed: {old!r} -> {new!r}")

    for obj in list(d.objects):
        obj.name = translate(obj.name)
        for mod in obj.modifiers:
            mod.name = translate(mod.name)
        for con in obj.constraints:
            con.name = translate(con.name)
        for vg in obj.vertex_groups:
            vg.name = translate(vg.name)
        if obj.type == "ARMATURE":
            for pb in obj.pose.bones:
                for con in pb.constraints:
                    con.name = translate(con.name)
    for mesh in list(d.meshes):
        mesh.name = translate(mesh.name)
    for mat in list(d.materials):
        mat.name = translate(mat.name)
        if mat.node_tree:
            for node in mat.node_tree.nodes:
                if node.label:
                    node.label = translate(node.label)
                node.name = translate(node.name)
    for arm in list(d.armatures):
        arm.name = translate(arm.name)
    for col in list(d.collections):
        col.name = translate(col.name)
    for obj in d.objects:
        if obj.type == "ARMATURE":
            for pb in obj.pose.bones:
                for key in list(pb.keys()):
                    pass

    def fix_path(path):
        for old, new in bones.items():
            path = path.replace('pose.bones["%s"]' % old, 'pose.bones["%s"]' % new)
        for old, new in prop_map.items():
            path = path.replace('["%s"]' % old, '["%s"]' % new)
        return path

    for obj in d.objects:
        if obj.animation_data:
            for dr in obj.animation_data.drivers:
                dr.data_path = fix_path(dr.data_path)
                for var in dr.driver.variables:
                    for target in var.targets:
                        if target.data_path:
                            target.data_path = fix_path(target.data_path)
                        if target.bone_target in bones:
                            target.bone_target = bones[target.bone_target]
        for con in obj.constraints:
            subtarget = getattr(con, "subtarget", None)
            if subtarget in bones:
                con.subtarget = bones[subtarget]
        if obj.type == "ARMATURE":
            for pb in obj.pose.bones:
                for con in pb.constraints:
                    subtarget = getattr(con, "subtarget", None)
                    if subtarget in bones:
                        con.subtarget = bones[subtarget]

    if scene:
        for col in list(scene.collection.children):
            scene.collection.children.unlink(col)

    children = {child for col in d.collections for child in col.children}
    roots = {col for col in d.collections if col not in children}

    leftovers = []

    def check(value, where):
        if isinstance(value, str) and CJK.search(value):
            leftovers.append((where, value))

    for col in d.collections:
        check(col.name, "collection")
    for obj in d.objects:
        check(obj.name, "object")
        for mod in obj.modifiers:
            check(mod.name, "modifier")
            check(mod.object.name if mod.type == "ARMATURE" and mod.object else "", "modifier.object")
        for con in obj.constraints:
            check(con.name, "constraint")
        for vg in obj.vertex_groups:
            check(vg.name, "vertex_group")
        for key in obj.keys():
            check(key, "prop_key")
            if isinstance(obj[key], str):
                check(obj[key], "prop_val")
        if obj.type == "ARMATURE":
            for bone in obj.data.bones:
                check(bone.name, "bone")
            for pb in obj.pose.bones:
                for key in pb.keys():
                    check(key, "pose_prop_key")
                    if isinstance(pb[key], str):
                        check(pb[key], "pose_prop_val")
                for con in pb.constraints:
                    check(con.name, "pose_constraint")
        if obj.animation_data:
            for dr in obj.animation_data.drivers:
                check(dr.data_path, "driver_path")
                for var in dr.driver.variables:
                    for target in var.targets:
                        check(target.data_path, "driver_target_path")
                        check(getattr(target, "bone_target", "") or "", "driver_target_bone")
    for mesh in d.meshes:
        check(mesh.name, "mesh")
        if mesh.shape_keys:
            for kb in mesh.shape_keys.key_blocks:
                check(kb.name, "shape_key")
        for uv in mesh.uv_layers:
            check(uv.name, "uv_layer")
        for attr in mesh.color_attributes:
            check(attr.name, "color_attribute")
    for group in d.node_groups:
        check(group.name, "node_group")
        for node in group.nodes:
            check(node.label, "node_label")
            check(node.name, "node_name")
    for image in d.images:
        check(image.name, "image")
    for action in d.actions:
        check(action.name, "action")
        for fcurve in action.fcurves:
            check(fcurve.data_path, "fcurve_path")
    for mat in d.materials:
        check(mat.name, "material")
        if mat.node_tree:
            for node in mat.node_tree.nodes:
                check(node.label, "node_label")
                check(node.name, "node_name")
    for arm in d.armatures:
        check(arm.name, "armature")
        for bone in arm.bones:
            check(bone.name, "bone")
    for text in d.texts:
        check(text.name, "text_name")
        check(text.as_string(), "text_body")
    if leftovers:
        raise RuntimeError(f"{src.name} [{lang}] untranslated: {leftovers[:20]}")
    # Write the collections back as a library file (like bake.py does) so the
    # top collection, which has no scene users, is kept.
    bpy.data.libraries.write(str(dst), roots, compress=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if len(argv) >= 3:
        assets = Path(argv[0])
        langs = argv[1].split(",")
        target = Path(argv[2])
    else:
        assets = HERE / "tacz_workshop" / "assets"
        langs = ["en", "ru"]
        target = assets
    src_dir = assets / "zh"
    files = sorted(src_dir.glob("*.blend"))
    if not files:
        raise SystemExit(f"no zh assets in {src_dir}")
    for lang in langs:
        out_dir = target / lang
        if out_dir.exists():
            shutil.rmtree(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        for src in files:
            localize_blend(src, out_dir / src.name, lang)
        print(f"localized {len(files)} assets -> {out_dir}")


if __name__ == "__main__":
    main()
