import re
import sys
from pathlib import Path

import bpy as B

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
import tacz_workshop as tw
from tacz_workshop import i18n

CJK = re.compile(r"[\u4e00-\u9fff]")

missing = [s for v in tw.CAT.values() for s in [v[1], *v[3]] if s not in i18n.EN or s not in i18n.RU]
assert not missing, missing
for lang in ("en", "ru"):
    for v in tw.CAT.values():
        for s in [v[0], v[1], *v[3]]:
            translated = i18n.translate_asset(s, lang)
            assert not CJK.search(translated), (lang, s, translated)

tw.register()
C = B.context
D = B.data
op = B.ops.tacz_workshop


def clear():
    if C.mode != "OBJECT":
        B.ops.object.mode_set(mode="OBJECT")
    for o in list(D.objects):
        D.objects.remove(o, do_unlink=True)
    for c in list(D.collections):
        D.collections.remove(c)
    for t in list(D.texts):
        D.texts.remove(t)
    try:
        D.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    except Exception:
        pass


def leftovers():
    bad = []

    def ck(value, where):
        if isinstance(value, str) and CJK.search(value):
            bad.append((where, value))

    for c in D.collections:
        ck(c.name, "collection")
    for o in D.objects:
        ck(o.name, "object")
        for m in o.modifiers:
            ck(m.name, "modifier")
        for g in o.vertex_groups:
            ck(g.name, "vertex_group")
        for k in o.keys():
            ck(k, "prop_key")
        if o.type == "ARMATURE":
            ck(o.data.name, "armature")
            for b in o.data.bones:
                ck(b.name, "bone")
            for pb in o.pose.bones:
                for k in pb.keys():
                    ck(k, "pose_prop_key")
                for con in pb.constraints:
                    ck(con.name, "pose_constraint")
        if o.animation_data:
            for dr in o.animation_data.drivers:
                ck(dr.data_path, "driver")
                for var in dr.driver.variables:
                    for target in var.targets:
                        ck(target.data_path, "driver_target")
                        ck(getattr(target, "bone_target", "") or "", "driver_bone")
    for mesh in D.meshes:
        ck(mesh.name, "mesh")
    for arm in D.armatures:
        ck(arm.name, "armature")
    for mat in D.materials:
        ck(mat.name, "material")
        if mat.node_tree:
            for node in mat.node_tree.nodes:
                ck(node.label, "node_label")
                ck(node.name, "node_name")
    for text in D.texts:
        ck(text.name, "text")
        ck(text.as_string(), "text_body")
    return bad


for lang, blender_locale in (("en", "en_US"), ("ru", "ru_RU"), ("zh", "zh_HANS")):
    C.preferences.view.language = blender_locale
    assert i18n.asset_lang() == lang, (lang, B.app.translations.locale)
    assert i18n.tr("添加到 3D 游标") == {
        "en": "Add to 3D Cursor",
        "ru": "Добавить в 3D-курсор",
        "zh": "添加到 3D 游标",
    }[lang]
    clear()
    roots = []
    for i, k in enumerate(list(tw.CAT) + ["MCS2_M4A1S", "MCS2_AK47", "scout"]):
        C.scene.cursor.location = (i, 0, 0)
        assert op.add(asset=k) == {"FINISHED"}
        r = tw.active(C)
        assert r["tw_id"] == k and abs(r.location.x - i) < .0001
        roots.append(r)
        if r.pose:
            assert i18n.asset_tr("皮肤") not in r.pose.bones
            plate = next(o for o in r.children if o.parent_type == "BONE")
            print("CTRL", lang, k, tuple(round(i, 3) for i in plate.bound_box[0]),
                  tuple(round(i, 3) for i in plate.bound_box[6]))
            if k in ("scout", "AWM"):
                for zh_name, b in [("前镜盖", "cap_front"), ("后镜盖", "cap_rear")]:
                    bone = i18n.asset_tr(zh_name)
                    p = r.pose.bones[b]
                    assert abs(p.rotation_axis_angle[0]) < .001
                    op.cap(bone=bone, close=True)
                    C.view_layer.update()
                    assert abs(p.rotation_axis_angle[0]) > 3.5
                    op.cap(bone=bone, close=False)
                    C.view_layer.update()
        if k == "scout":
            assert len(r.children) == 4
        if k == "bipod":
            assert not tw.legacy(r)
        skins = tw.CAT[k][3]
        for j, s in enumerate(skins):
            assert op.skin(index=j) == {"FINISHED"}
            active = [o for o in r.children if o.animation_data and len(o.animation_data.drivers)
                      and not o.hide_viewport and not o.hide_render]
            expected = i18n.asset_tr(s)
            assert len(active) == (2 if k == "MCS2_M4A1S" else 1) and all(expected in o.name for o in active), \
                (lang, k, s, expected, [o.name for o in active])
        if i >= 43 and skins:
            op.skin(index=0)
            assert roots[list(tw.CAT).index(k)]["tw_skin"] == len(skins) - 1
        assert any(o.type == "MESH" and not o.hide_render and o.data.polygons[:] for o in r.children)
        if k in ("HK416A5", "Timeless_50Z", "Glock17", "AWM"):
            tw.select_root(C, r, r.type == "ARMATURE")
            last = 1 if k in ("AWM", "Glock17") else (2 if k == "HK416A5" else 3)
            for target in (last, 0):
                assert op.mag(index=target) == {"FINISHED"}
                C.view_layer.update()
                assert tw.mag_index(r) == target, (lang, k, target, tw.mag_index(r))
    C.view_layer.update()
    assert not [(o.name, f.data_path) for o in C.scene.objects if o.animation_data
                for f in o.animation_data.drivers if not f.driver.is_valid]
    assert not [i.name for i in D.images if i.users and i.source == "FILE" and not i.packed_file]
    if lang != "zh":
        bad = leftovers()
        assert not bad, (lang, bad[:20])
    print("LOCALE", lang, "objects", len(D.objects), "images", len(D.images))

clear()
tw.unregister()
B.ops.wm.save_as_mainfile(filepath=str(here / "validation.blend"), compress=True)
B.ops.wm.open_mainfile(filepath=str(here / "validation.blend"))
print("PASS")
