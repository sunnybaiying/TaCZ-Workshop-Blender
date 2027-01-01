import json
from pathlib import Path

import bpy
from bpy.props import EnumProperty, StringProperty, IntProperty

from .i18n import tr, asset_tr, asset_lang

bl_info = {
    "name": "TaCZ Workshop",
    "author": "Codex",
    "version": (1, 2, 0),
    "blender": (5, 3, 0),
    "location": "3D View > Sidebar > TaCZ",
    "description": "Add rigged guns, separate parts and magazines; switch the current model's skins",
    "category": "3D View",
}

HERE = Path(__file__).resolve().parent
CAT = json.loads((HERE / "catalog.json").read_text(encoding="utf8"))
GUNS = ("Timeless_50Z", "Glock17", "MCS2_AK47", "MCS2_M4A1S", "AWM", "HK416A5")
PARTS = ("scout", "coyote", "ks", "silencer", "bipod")
SERIES = [(k, tr(CAT[k][1]), "") for k in GUNS]


def active(ctx):
    obj = ctx.active_object
    while obj:
        if obj.get("tw_id") in CAT:
            return obj
        obj = obj.parent


def select_root(ctx, root, pose):
    if ctx.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for obj in ctx.selected_objects:
        obj.select_set(False)
    root.select_set(True)
    ctx.view_layer.objects.active = root
    if pose:
        bpy.ops.object.mode_set(mode='POSE')


class TW_OT_load(bpy.types.Operator):
    bl_idname = "tacz_workshop.add"
    bl_label = tr("添加到 3D 游标")
    bl_options = {'REGISTER', 'UNDO'}
    asset: StringProperty(options={'HIDDEN'})

    @classmethod
    def description(cls, ctx, props):
        if props.asset in CAT:
            return tr("在 3D 游标处添加独立副本 · ") + tr(CAT[props.asset][1])
        return cls.bl_label

    @classmethod
    def poll(cls, ctx):
        return ctx.mode in {'OBJECT', 'POSE'}

    def execute(self, ctx):
        key = self.asset
        if key not in CAT:
            return {'CANCELLED'}
        raw_name, title, kind, skins = CAT[key]
        name = asset_tr(raw_name)
        path = HERE / 'assets' / asset_lang() / (key + '.blend')
        try:
            with bpy.data.libraries.load(str(path), link=False) as (src, dst):
                if name not in src.collections:
                    raise ValueError(name)
                dst.collections = [name]
            col = dst.collections[0]
            root = next(o for o in col.all_objects if o.get("tw_id") == key)
        except (OSError, RuntimeError, ValueError, StopIteration) as e:
            self.report({'ERROR'}, tr("无法读取资产，请检查插件安装文件 ") + str(e))
            return {'CANCELLED'}
        if ctx.mode == 'POSE':
            bpy.ops.object.mode_set(mode='OBJECT')
        ctx.scene.collection.children.link(col)
        root.location = ctx.scene.cursor.location
        ctx.view_layer.update()
        select_root(ctx, root, root.type == 'ARMATURE')
        if kind == "gun":
            ctx.window_manager.tw_series = key
        if ctx.space_data and ctx.space_data.type == 'VIEW_3D' and ctx.space_data.local_view:
            for o in col.all_objects:
                if o.visible_get(view_layer=ctx.view_layer) or not o.hide_viewport:
                    o.local_view_set(ctx.space_data, True)
        self.report({'INFO'}, tr("已添加 ") + tr(title))
        return {'FINISHED'}


class TW_OT_skin(bpy.types.Operator):
    bl_idname = "tacz_workshop.skin"
    bl_label = tr("应用贴图")
    bl_description = tr("只更换当前模型的贴图及对应网格，保留动画姿势")
    bl_options = {'UNDO'}
    index: IntProperty(min=0)

    def execute(self, ctx):
        root = active(ctx)
        if not root or self.index >= len(CAT[root['tw_id']][3]) or not root.is_editable:
            return {'CANCELLED'}
        root['tw_skin'] = self.index
        root.update_tag()
        ctx.view_layer.update()
        return {'FINISHED'}


def mag_index(r):
    master, style = asset_tr('总控'), asset_tr('弹匣款式')
    if r['tw_id']=='Timeless_50Z':
        return r.pose.bones[master][style]
    if r["tw_id"] in ("AWM","Glock17"):
        return int(r.pose.bones[style].location.x>.092001)
    return max(0,min(3,round(r.pose.bones[style].location.x/.28)))


class TW_OT_mag(bpy.types.Operator):
    bl_idname = "tacz_workshop.mag"
    bl_label = tr("切换弹匣款式")
    bl_options = {'UNDO'}
    index: IntProperty(min=0,max=3)

    def execute(self, ctx):
        r=active(ctx)
        if not r or r['tw_id'] not in {'HK416A5','Timeless_50Z','Glock17','AWM'}:
            return {'CANCELLED'}
        style = asset_tr('弹匣款式')
        if r['tw_id']=='Timeless_50Z':
            b=r.pose.bones[asset_tr('总控')]
            b[style]=self.index
            if ctx.scene.tool_settings.use_keyframe_insert_auto:
                b.keyframe_insert('["%s"]' % style)
        else:
            b=r.pose.bones[style]
            b.location.x=.28*self.index if r['tw_id']=='HK416A5' else .184*min(self.index,1)
            if ctx.scene.tool_settings.use_keyframe_insert_auto:
                b.keyframe_insert('location', index=0)
        r.update_tag()
        ctx.view_layer.update()
        return {'FINISHED'}


def legacy(r):
    if r['tw_id']=='bipod':
        return not any(o.get('tw_base') or o.name.startswith(asset_tr('两脚架 · 连接座')) for o in r.children)
    return r['tw_id'] in ('HK416A5','AWM','Glock17') and not r.get('tw_mag_ui')


def compact_mag(r, panel=None, style=None):
    import bmesh
    panel = panel or asset_tr('面板')
    style = style or asset_tr('弹匣款式')
    plate=next(o for o in r.children if o.parent_type=='BONE' and o.parent_bone==panel)
    mesh=plate.data.copy()
    bm=bmesh.new()
    bm.from_mesh(mesh)
    z=r.data.bones[style].head_local.z
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if abs(v.co.z-z)<.031],context='VERTS')
    for v in bm.verts:
        if v.co.z<z:
            v.co.z+=.064
    bm.to_mesh(mesh)
    bm.free()
    plate.data=mesh
    for p in r.pose.bones:
        if p.parent and p.parent.name==panel and p.bone.head_local.z<z-.031:
            p.custom_shape_translation.z+=.064
    r.data.bones[style].hide=True
    r.pose.bones[style].custom_shape_scale_xyz=(0,0,0)
    r['tw_mag_ui']=True


class TW_OT_upgrade(bpy.types.Operator):
    bl_idname = "tacz_workshop.upgrade"
    bl_label = tr("更新当前模型")
    bl_options = {'UNDO'}

    def execute(self,ctx):
        r=active(ctx)
        if not r or not legacy(r):
            return {'CANCELLED'}
        key=r['tw_id']
        if key in ('AWM','Glock17'):
            compact_mag(r)
        elif key=='HK416A5':
            import bmesh
            panel, style = asset_tr('面板'), asset_tr('弹匣款式')
            plate=next(o for o in r.children if o.parent_type=='BONE' and o.parent_bone==panel)
            mesh=plate.data.copy()
            bm=bmesh.new()
            bm.from_mesh(mesh)
            bmesh.ops.delete(bm,geom=[v for v in bm.verts if v.co.x<1.07],context='VERTS')
            bm.to_mesh(mesh)
            bm.free()
            plate.data=mesh
            r.data.bones[style].hide=True
            r.pose.bones[style].custom_shape_scale_xyz=(0,0,0)
            r['tw_mag_ui']=True
        else:
            with bpy.data.libraries.load(str(HERE/'assets'/asset_lang()/'bipod.blend'),link=False) as (src,dst):
                dst.meshes=[asset_tr('两脚架连接座')]
            mesh=dst.meshes[0]
            o=bpy.data.objects.new(asset_tr('两脚架 · 连接座'),mesh)
            r.users_collection[0].objects.link(o)
            o.parent=r
            o['tw_base']=True
            o.vertex_groups.new(name=asset_tr('总控')).add(list(range(len(mesh.vertices))),1,'REPLACE')
            o.modifiers.new(asset_tr('刚性绑定'),'ARMATURE').object=r
        return {'FINISHED'}


class TW_OT_control(bpy.types.Operator):
    bl_idname = "tacz_workshop.control"
    bl_label = tr("选择总控或骨架")
    bl_options = {'UNDO'}
    pose: bpy.props.BoolProperty(default=False)

    def execute(self, ctx):
        root = active(ctx)
        if not root or ctx.mode not in {'OBJECT', 'POSE'}:
            return {'CANCELLED'}
        select_root(ctx, root, self.pose and root.type == 'ARMATURE')
        return {'FINISHED'}


class TW_OT_view(bpy.types.Operator):
    bl_idname = "tacz_workshop.view"
    bl_label = tr("原色预览")
    bl_description = tr("当前视图使用实体纹理与平直照明，显示骨架和叠加层")

    def execute(self, ctx):
        view = ctx.space_data
        view.shading.type = 'SOLID'
        view.shading.color_type = 'TEXTURE'
        view.shading.light = 'FLAT'
        view.overlay.show_overlays = True
        view.overlay.show_bones = True
        view.overlay.show_relationship_lines = False
        view.show_object_viewport_armature = True
        return {'FINISHED'}


class TWPanel:
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'TaCZ'


def add_button(layout, key, text=None):
    layout.operator("tacz_workshop.add", text=text or tr(CAT[key][1]), icon='ADD').asset = key


class TW_PT_library(TWPanel, bpy.types.Panel):
    bl_label = tr("TaCZ  ·  枪械工坊")

    def draw(self, ctx):
        ui = self.layout
        grid = ui.grid_flow(columns=2, even_columns=True, row_major=True, align=True)
        grid.scale_y = 1.3
        for key in GUNS:
            add_button(grid, key, 'AWM' if key == 'AWM' else None)
        row = ui.row()
        row.label(text=tr("添加至 3D 游标"), icon='PIVOT_CURSOR')
        row.operator("tacz_workshop.view", icon='SHADING_TEXTURE')


class TW_PT_current(TWPanel, bpy.types.Panel):
    bl_label = tr("贴图/模型控制")

    def draw(self, ctx):
        ui = self.layout
        r = active(ctx)
        if not r:
            ui.label(text=tr("选中工坊模型或骨架"), icon='RESTRICT_SELECT_OFF')
            return
        k = r["tw_id"]
        _, title, kind, skins = CAT[k]
        ui.label(text=tr(title), icon='ARMATURE_DATA' if r.pose else 'OBJECT_DATA')
        if skins:
            grid = ui.grid_flow(columns=2, even_columns=True, row_major=True, align=True)
            grid.scale_y = 1.22
            for i, name in enumerate(skins):
                grid.operator("tacz_workshop.skin", text=tr(name), depress=r.get('tw_skin') == i).index = i
            if k == "MCS2_M4A1S" and r.get('tw_skin') in (7, 8):
                ui.label(text=tr("消音器沿用原版贴图"), icon='INFO')
        else:
            ui.label(text=tr("原版贴图"), icon='TEXTURE')
        if k in {'HK416A5','Timeless_50Z','Glock17','AWM'}:
            ui.label(text=tr("弹匣款式"))
            grid=ui.grid_flow(columns=2,even_columns=True,row_major=True,align=True)
            grid.scale_y=1.2
            for i,name in enumerate((tr('标准'),tr('加长')) if k in ('AWM','Glock17') else (tr('标准'),tr('扩容 I'),tr('扩容 II'),tr('扩容 III'))):
                grid.operator('tacz_workshop.mag',text=name,depress=mag_index(r)==i).index=i
            if k=='Timeless_50Z':
                master, style = asset_tr('总控'), asset_tr('弹匣款式')
                spare=next((b for b in r.pose.bones if b.name!=master and style in b),None)
                if spare:
                    ui.prop(spare,'["%s"]' % style,text=tr("备用匣 (-1 跟随)"))
        if legacy(r):
            ui.operator('tacz_workshop.upgrade',text=tr("补齐两脚架连接座") if k=='bipod' else tr("移除旧弹匣款式栏"))
        row = ui.row(align=True)
        row.enabled = ctx.mode in {'OBJECT', 'POSE'}
        row.operator("tacz_workshop.control", text=tr("选中总控"), icon='OBJECT_ORIGIN').pose = False
        if r.pose:
            row.operator("tacz_workshop.control", text=tr("姿态模式"), icon='POSE_HLT').pose = True
        if k in {'AWM','scout'}:
            ui.label(text=tr("前后镜盖可分别拖动插帧"), icon='KEY_HLT')
            for n in ('前镜盖','后镜盖'):
                bone = asset_tr(n)
                row = ui.row(align=True)
                row.label(text=tr(n))
                row.prop(r.pose.bones[bone], 'location', index=0, text='')
                op = row.operator('tacz_workshop.cap', text=tr('开'))
                op.bone = bone
                op.close = False
                op = row.operator('tacz_workshop.cap', text=tr('合'))
                op.bone = bone
                op.close = True


class TW_OT_cap(bpy.types.Operator):
    bl_idname = "tacz_workshop.cap"
    bl_label = tr("切换镜盖")
    bl_description = tr("设置镜盖位置，与视图滑轨同步。鼠标悬停数值按 I 插帧")
    bl_options = {'UNDO'}
    bone: StringProperty()
    close: bpy.props.BoolProperty(default=False)

    def execute(self, ctx):
        r = active(ctx)
        if not r or r['tw_id'] not in {'scout','AWM'} or self.bone not in {asset_tr('前镜盖'), asset_tr('后镜盖')}:
            return {'CANCELLED'}
        b = r.pose.bones[self.bone]
        b.location.x = b.constraints[0].max_x if self.close else 0
        if ctx.scene.tool_settings.use_keyframe_insert_auto:
            b.keyframe_insert('location', index=0, group=b.name)
        return {'FINISHED'}


class TW_PT_parts(TWPanel, bpy.types.Panel):
    bl_label = tr("独立配件")

    def draw(self, ctx):
        ui = self.layout.column(align=True)
        ui.scale_y = 1.16
        for k in PARTS:
            add_button(ui, k, tr('斥候 4–10×  ·  含前后翻盖') if k == 'scout' else None)


class TW_PT_mags(TWPanel, bpy.types.Panel):
    bl_label = tr("弹匣与弹药")
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, ctx):
        ui = self.layout
        ui.prop(ctx.window_manager, "tw_series", text="")
        series = ctx.window_manager.tw_series
        col = ui.column(align=True)
        for k, (_, title, kind, _) in CAT.items():
            if kind == 'mag' and k.startswith(series+'_'):
                add_button(col, k, tr(title.split(' · ')[-1]))
        row = ui.row(align=True)
        for k in ('bullet_in_barrel','bullet_in_barrel_case','projectile'):
            add_button(row, series+'_'+k, tr(CAT[series+'_'+k][1].split(' · ')[-1]))


classes = (TW_OT_mag, TW_OT_upgrade, TW_OT_load, TW_OT_skin, TW_OT_control, TW_OT_view, TW_OT_cap,
           TW_PT_library, TW_PT_current, TW_PT_parts, TW_PT_mags)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.WindowManager.tw_series = EnumProperty(items=SERIES, name=tr("所属型号"))


def unregister():
    del bpy.types.WindowManager.tw_series
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
