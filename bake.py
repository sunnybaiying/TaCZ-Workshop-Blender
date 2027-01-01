import bpy as B, bmesh
from pathlib import Path
from mathutils import Vector as V
D=B.data;C=B.context
here=Path(__file__).resolve().parent
out=here/'tacz_workshop'/'assets'/'zh'
out.mkdir(parents=True,exist_ok=True)
files=sorted(p for p in (here/'rigs').glob('*/*.blend') if p.parent.name in ('AWM','Glock17','HK416A5','MCS2_AK47','MCS2_M4A1S','Timeless50'))
def openfile(path):
 B.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
 if C.mode!='OBJECT':B.ops.object.mode_set(mode='OBJECT')
 r=next(o for o in C.scene.objects if o.type=='ARMATURE')
 return r
import json,re
from mathutils import Matrix
catalog={}
assert len(files)==6
def export(k,col,root,title,kind,skins=()):
 root['tw_id']=k
 col.name='TW  ·  '+title
 catalog[k]=[col.name,title,kind,list(skins)]
 D.libraries.write(str(out/(k+'.blend')),{col},compress=True)
def init_skin(r,n):
 r['tw_skin']=0
 r.id_properties_ui('tw_skin').update(min=0,max=n-1,default=0,description='工坊贴图编号，从 0 开始')
def switch(o,r,i):
 for prop in ('hide_viewport','hide_render'):
  o.driver_remove(prop)
  d=o.driver_add(prop).driver
  v=d.variables.new();v.name='skin';v.type='SINGLE_PROP'
  v.targets[0].id=r;v.targets[0].data_path='["tw_skin"]'
  d.expression='skin != '+str(i)
def trim(obj,discard):
 me=obj.data;bm=bmesh.new();bm.from_mesh(me)
 bmesh.ops.delete(bm,geom=[v for v in bm.verts if discard(v)],context='VERTS')
 bm.to_mesh(me);bm.free();me.update()
def center(objs):
 vs=[v.co for o in objs for v in o.data.vertices]
 return V([(min(v[i] for v in vs)+max(v[i] for v in vs))*.5 for i in range(3)])
def single(key,title,objs,group=None,skins=(),kind='part'):
 col=D.collections.new(key)
 root=D.objects.new(title+'  ·  总控',None);col.objects.link(root)
 root.empty_display_type='PLAIN_AXES'
 if skins:init_skin(root,len(skins))
 meshes=[]
 for i,src in enumerate(objs):
  o=src.copy();o.data=src.data.copy();o.animation_data_clear();o.modifiers.clear()
  o.parent=root;o.matrix_parent_inverse=Matrix.Identity(4);o.matrix_basis=Matrix.Identity(4)
  o.hide_select=o.hide_render=o.hide_viewport=False
  col.objects.link(o)
  if group:
   idx=o.vertex_groups[group].index
   trim(o,lambda v: not any(g.group==idx for g in o.data.vertices[v.index].groups))
  o.vertex_groups.clear()
  assert o.data.polygons[:]
  if skins:switch(o,root,i)
  meshes.append(o)
 pivot=center(meshes[:1] if skins else meshes)
 for o in meshes:
  o.data.transform(Matrix.Diagonal((*r.scale,1))@Matrix.Translation(-pivot))
 root.empty_display_size=max(v.co.length for v in meshes[0].data.vertices)*.52
 export(key,col,root,title,kind,skins)
def mount(path,r,col):
 vs,fs,uv=json.loads((path.parent/'source/mount.json').read_bytes())
 m=D.meshes.new('两脚架连接座');m.from_pydata(vs,[],fs);m.update()
 assert len(uv)==len(m.loops)
 for l,v in zip(m.uv_layers.new().data,uv):l.uv=v
 m.materials.append(D.objects['枪身'].data.materials[0])
 o=D.objects.new('两脚架 · 连接座',m);col.objects.link(o);o.parent=r
 o.vertex_groups.new(name='总控').add(list(range(len(vs))),1,'REPLACE')
 o.modifiers.new('刚性绑定','ARMATURE').object=r
 return o
def articulated(path,scope):
 r=openfile(path)
 col=D.collections[path.stem];P=r.pose.bones
 key='scout' if scope else 'bipod'
 title='斥候 4–10× 光学瞄具' if scope else 'AWM 两脚架'
 r.name=title+'  |  RIG';r.data.name=title+'  |  控制骨架'
 rows=['前镜盖','后镜盖'] if scope else ['两脚架']
 parts=['optic','cap_front','cap_rear'] if scope else ['R','L']
 keep=['总控','面板']+rows+parts
 meshes=[o for o in r.children if set(o.vertex_groups.keys())&set(parts)]
 plate=next(o for o in r.children if o.parent_type=='BONE')
 pivot=center(meshes)
 if not scope:meshes.append(mount(path,r,col))
 shapes=[P[n].custom_shape for n in keep]
 for o in list(col.all_objects):
  if o!=r and o not in meshes+[plate]+shapes:D.objects.remove(o,do_unlink=True)
 for d in list(r.animation_data.drivers):
  if not any(d.data_path.startswith(P[n].path_from_id()+'.rotation') for n in parts):
   r.animation_data.drivers.remove(d)
 for o in meshes:o.data.transform(Matrix.Translation(-pivot))
 lo=P[rows[-1]].head.z-.0315;hi=P[rows[0]].head.z+.0315
 trim(plate,lambda v:not lo<v.co.z<hi)
 dx=-1.799;dz=-lo-.30 if scope else -lo-.315
 plate.data.transform(Matrix.Translation((dx,0,dz)))
 bm=bmesh.new();bm.from_mesh(plate.data)
 for z0,z1,idx,y in [(lo+dz-.012,hi+dz+.012,0,.008),(hi+dz+.009,hi+dz+.013,3,.004)]:
  f=bm.faces.new([bm.verts.new((x,y,z)) for x,z in [(-.239,z0),(.239,z0),(.239,z1),(-.239,z1)]])
  f.material_index=idx
 bm.to_mesh(plate.data);bm.free()
 C.view_layer.objects.active=r;B.ops.object.mode_set(mode='EDIT')
 eb=r.data.edit_bones
 for b in list(eb):
  if b.name not in keep:eb.remove(b)
 for n in parts:eb[n].translate(-pivot)
 for n in rows:eb[n].translate(V((dx,0,dz)))
 eb['面板'].translate(V((.222,0,(lo+hi)*.5+dz))-eb['面板'].head)
 B.ops.object.mode_set(mode='OBJECT')
 P=r.pose.bones
 P['总控'].custom_shape_translation=(.315,0,.129)
 for n in parts:P[n].scale=(1,1,1)
 C.view_layer.update()
 plate.matrix_parent_inverse=(P['面板'].matrix@Matrix.Translation((0,P['面板'].length,0))).inverted()
 r.data.bones.active=r.data.bones[rows[0]]
 export(key,col,r,title,'part')
names=['精密国际 AWM','格洛克 17','HK-416A5','AK-47','M4A1-S','永恒 .50 Z']
for path,title in zip(files,names):
 k=path.stem;r=openfile(path);col=D.collections[k]
 children=list(r.children)
 def vg(group):return sorted([o for o in children if group in o.vertex_groups],key=lambda o:o.name)
 variants=sorted([o for o in children if re.match(r'\d\d  /  ',o.name)],key=lambda o:o.name)
 skins=[o.name.split('  /  ')[1] for o in variants]
 if skins:
  plate=next(o for o in children if o.parent_type=='BONE')
  trim(plate,lambda v:v.co.x<(.91 if k.endswith('47') else 1.105))
  shape=r.pose.bones['皮肤'].custom_shape
  init_skin(r,len(skins))
  for i,o in enumerate(variants):
   switch(o,r,i)
   if 'M4A1S' in k:switch(D.objects['M4A1-S 消音器 · '+skins[i]],r,i)
  C.view_layer.objects.active=r;B.ops.object.mode_set(mode='EDIT')
  r.data.edit_bones.remove(r.data.edit_bones['皮肤'])
  B.ops.object.mode_set(mode='OBJECT')
  D.objects.remove(shape,do_unlink=True)
 if k=='HK416A5':
  plate=next(o for o in children if o.parent_type=='BONE')
  trim(plate,lambda v:v.co.x<1.07)
  r.data.bones['弹匣款式'].hide=True
  r.pose.bones['弹匣款式'].custom_shape_scale_xyz=(0,0,0)
  r['tw_mag_ui']=True
 if k in ('AWM','Glock17'):
  import sys
  sys.path.insert(0,str(here))
  from tacz_workshop import compact_mag
  compact_mag(r,'面板','弹匣款式')
 export(k,col,r,title,'gun',skins)
 if 'M4A1S' in k:single('silencer','M4A1-S 消音器',[D.objects['M4A1-S 消音器 · '+s] for s in skins[:7]],skins=skins[:7])
 if k=='HK416A5':
  single('coyote','Coyote 红点瞄具',vg('red'))
  single('ks','KS 战术枪托',vg('ks'))
 if skins:single(k+'_0',title+' 弹匣',variants,'magazine',skins,'mag')
 else:
  mags=([D.objects['弹匣 · '+s] for s in ['标准','扩容 I','扩容 II','扩容 III']] if k=='HK416A5' else [vg(s)[0] for s in ['magazine1','magazine4','magazine3','magazine2'] if vg(s)])
  for i,o in enumerate(mags):
   single(k+'_'+str(i),title+' · '+['标准弹匣','扩容 I 弹匣','扩容 II 弹匣','扩容 III 弹匣'][i],[o],'magazine' if k=='HK416A5' else None,kind='mag')
 for n,g in [('整弹','bullet_in_barrel'),('弹壳','bullet_in_barrel_case'),('弹头','projectile')]:
  single(k+'_'+g,title+' · '+n,vg(g),kind='ammo')
for scope in (True,False):articulated(files[0],scope)
(out.parent/'catalog.json').write_text(json.dumps(catalog,ensure_ascii=False,indent=1),encoding='utf8')
print('Exported',len(catalog))
