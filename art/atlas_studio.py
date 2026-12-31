"""ArteryLab atlas studio refinement. Original teaching geometry, not patient data.
Re-lights editable source exhibits and creates a separate neutral login sculpture."""
import bpy, math
from mathutils import Vector
from pathlib import Path
from math import sin, cos, pi
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'web/public/exhibit'
RUN=ROOT/'.runtime'
def aim(o,target): o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
def light(name,loc,power,size,color,target):
    d=bpy.data.lights.new(name,'AREA');d.energy=power;d.shape='DISK';d.size=size;d.color=color
    o=bpy.data.objects.new(name,d);bpy.context.collection.objects.link(o);o.location=loc;aim(o,target)
def material(name,rgb,metal=.12,rough=.34):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*rgb,1)
    p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*rgb,1);p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=rough
    return m
def ribbon(name,rad,offset,width,mat):
    verts=[];faces=[];n=220
    for i in range(n+1):
        a=2*pi*i/n
        for j in range(2):
            u=(j-.5)*width
            r=rad+u*cos(3*a+offset)
            verts.append((r*cos(a),r*sin(a),.49*sin(2*a+offset)+u*sin(3*a+offset)))
        if i:faces.append((2*i-2,2*i-1,2*i+1,2*i))
    me=bpy.data.meshes.new(name);me.from_pydata(verts,[],faces);me.update()
    o=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(o);me.materials.append(mat)
    for p in me.polygons:p.use_smooth=True
    s=o.modifiers.new('Ceramic thickness','SOLIDIFY');s.thickness=.065
    b=o.modifiers.new('Polished edge','BEVEL');b.width=.023;b.segments=4
    return o
def setup(scene,target,loc,scale,path):
    for obj in list(scene.objects):
        if obj.type in ('CAMERA','LIGHT'):bpy.data.objects.remove(obj,do_unlink=True)
    light('Large silk key',(-3,-5,6),1050,5,(1,.89,.79),target)
    light('Large cool fill',(4,-3,3),720,4,(.81,.94,1),target)
    light('Rear rim',(-1,4,5),1450,3,(1,.93,.81),target)
    d=bpy.data.cameras.new('Editorial orthographic');o=bpy.data.objects.new(d.name,d);bpy.context.collection.objects.link(o)
    o.location=loc;aim(o,target);d.type='ORTHO';d.ortho_scale=scale;scene.camera=o
    if scene.world is None:scene.world=bpy.data.worlds.new('Studio world')
    scene.world.color=(.28,.28,.28)
    scene.render.engine='BLENDER_EEVEE';scene.render.film_transparent=True
    scene.render.resolution_x=scene.render.resolution_y=1000;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA'
    scene.view_settings.view_transform='AgX';scene.render.filepath=str(path)
    bpy.context.preferences.filepaths.save_version=0
# Distinct flowing satin ribbon rather than second copy of sectional CT sculpture.
bpy.ops.wm.read_factory_settings(use_empty=True)
ivory=material('Porcelain satin',(.69,.72,.65),.14,.31)
sage=material('Pewter sage',(.29,.36,.31),.44,.29)
for i in range(9):
    ribbon(f'Streamline ribbon {i+1:02d}',.73+i*.17,.30*i,.12 if i%3 else .18,ivory if i%3 else sage)
scene=bpy.context.scene
setup(scene,(0,0,0),(5,-8,6),5.4,RUN/'login-flow.png')
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'art/login-flow.blend'),compress=True)
bpy.ops.render.render(write_still=True)
# Detailed editorial render; keep originals as source files. Physically based finishes
# and higher geometric fidelity added except for original clinical data (never touched).
finishes={'Wall':((.50,.15,.105),.40,.07),'Auricle':((.48,.12,.085),.38,.09),
'Aorta':((.68,.24,.12),.32,.13),'Left':((.92,.32,.075),.30,.23),'Right':((.80,.22,.055),.32,.16),
'Venous':((.075,.25,.26),.35,.10),'Pulmonary':((.15,.39,.34),.33,.12),'Fibres':((.55,.22,.14),.47,.02),
'Outer':((.36,.09,.07),.46,.03),'Media':((.70,.27,.17),.42,.05),'Intima':((.91,.52,.30),.33,.11),
'Core':((.93,.52,.13),.48,.02),'Cap':((.96,.71,.38),.35,.09),'Mineral':((.87,.83,.70),.41,.04),
'Surface':((.70,.24,.12),.36,.13),'Contour':((.25,.68,.51),.29,.18),'Plane':((.09,.23,.23),.32,.08)}
for name in ('heart','coronary','plaque','slices'):
    bpy.ops.wm.open_mainfile(filepath=str(ROOT/'art'/('exhibit-'+name+'.blend')))
    scene=bpy.context.scene
    for m in bpy.data.materials:
        if m.name not in finishes:continue
        col,rough,coat=finishes[m.name];m.diffuse_color=(*col,m.diffuse_color[3]);p=m.node_tree.nodes.get('Principled BSDF')
        p.inputs['Base Color'].default_value=(*col,1);p.inputs['Roughness'].default_value=rough;p.inputs['Coat Weight'].default_value=coat
        p.inputs['Subsurface Weight'].default_value=.055 if m.name in ('Wall','Auricle','Aorta','Media','Intima') else 0
        for n in m.node_tree.nodes:
            if n.type=='BUMP':n.inputs['Strength'].default_value=.27;n.inputs['Distance'].default_value=.012
    for o in scene.objects:
        if o.type=='MESH' and o.name.startswith(('Wall_','Auricle_','Left_','Right_','Outer','Media','Intima','Cap')):
            for mod in o.modifiers:
                if mod.type=='DECIMATE':mod.ratio=.76
            if o.name.startswith(('Left_','Right_')) and len(o.data.polygons)<110000:
                sub=o.modifiers.new('Fine branch curvature','SUBSURF');sub.levels=sub.render_levels=1
    target=(0,0,.20 if name in ('heart','coronary') else 0)
    loc={'heart':(-2,-8,1.8),'coronary':(2,-8,2),'plaque':(4,-7,5),'slices':(4,-7,4)}[name]
    setup(scene,target,loc,4.55 if name=='plaque' else 4.1,RUN/('atlas-studio-'+name+'.png'))
    # Additional close-up render for tour; physically lit still, not a separate unrelated image.
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'art'/('atlas-studio-'+name+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/('atlas-studio-'+name+'.glb')),export_format='GLB',export_apply=True,export_texcoords=False,export_animations=False,export_cameras=False,export_lights=False)
    bpy.ops.render.render(write_still=True)
    print('ATLAS READY',name,flush=True)
