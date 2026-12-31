"""Original ArteryLab Xiaomai ceramic coronary scout.
Run headless with Blender. Outputs editable source, GLB and transparent poster."""
import bpy, math
from mathutils import Vector
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'web'/'public'/'exhibit'
OUT.mkdir(parents=True,exist_ok=True)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
for mat in list(bpy.data.materials):
    if not mat.users:bpy.data.materials.remove(mat)
def mat(name,color,metal=0,rough=.35,coat=.12,emission=None):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*color,1);p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=rough
    p.inputs['Coat Weight'].default_value=coat
    if emission:p.inputs['Emission Color'].default_value=(*color,1);p.inputs['Emission Strength'].default_value=emission
    return m
ivory=mat('01 Porcelain / coral glaze',(.62,.13,.085),.06,.27,.40)
ivoryLight=mat('02 Enamel / warm white',(.88,.80,.68),.04,.24,.35)
green=mat('03 Petrol / lacquered alloy',(.018,.22,.25),.28,.27,.35)
greenL=mat('04 Kingfisher / anodised alloy',(.045,.38,.48),.26,.25,.23)
dark=mat('05 Visor / bottle glass',(.013,.042,.033),.25,.13,.48)
joint=mat('06 Gaskets / soft graphite',(.035,.052,.043),.05,.55,0)
copper=mat('07 Coronary / satin copper',(.74,.38,.085),.52,.27,.16)
copperL=mat('08 Copper highlights',(.89,.55,.19),.42,.26,.18)
led=mat('09 Eye / opal LED',(.59,.91,.75),.04,.22,.15,.65)
smile=mat('10 Face / olive ink',(.18,.035,.04),.2,.34)
def empty(name,loc=(0,0,0),parent=None):
    o=bpy.data.objects.new(name,None);bpy.context.collection.objects.link(o);o.location=loc;o.parent=parent;return o
root=empty('ScoutRig')
def finish(o,name,m,parent=root):
    o.name=name
    if m:o.data.materials.append(m)
    for p in getattr(o.data,'polygons',[]):p.use_smooth=True
    o.parent=parent
    return o
def uv(name,loc,scale,m,parent=root,seg=40,rings=24):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg,ring_count=rings,location=loc)
    o=bpy.context.object;o.scale=scale
    return finish(o,name,m,parent)
def rounded(name,loc,dims,r,m,parent=root):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.dimensions=dims
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    b=o.modifiers.new('Precision radius','BEVEL');b.width=r;b.segments=6
    o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
    return finish(o,name,m,parent)
def tube(name,pts,r,m,parent=root):
    c=bpy.data.curves.new(name,'CURVE');c.dimensions='3D';c.resolution_u=20;c.bevel_depth=r;c.bevel_resolution=5;c.use_fill_caps=True
    sp=c.splines.new('BEZIER');sp.bezier_points.add(len(pts)-1)
    for p,co in zip(sp.bezier_points,pts):p.co=co;p.handle_left_type='AUTO';p.handle_right_type='AUTO'
    o=bpy.data.objects.new(name,c);bpy.context.collection.objects.link(o);return finish(o,name,m,parent)
def torus(name,loc,major,minor,m,rotation=(0,0,0),parent=root):
    bpy.ops.mesh.primitive_torus_add(major_segments=48,minor_segments=12,location=loc,rotation=rotation,major_radius=major,minor_radius=minor)
    return finish(bpy.context.object,name,m,parent)
def cyl(name,loc,r,depth,m,parent=root,rot=(0,0,0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=r,depth=depth,location=loc,rotation=rot)
    o=bpy.context.object;b=o.modifiers.new('Edge fillet','BEVEL');b.width=min(.025,depth/4);b.segments=3
    o.modifiers.new('Weighted normals','WEIGHTED_NORMAL');return finish(o,name,m,parent)
# Anatomical-inspired, asymmetrical sculpt: taper to apex, gently split upper lobes.
verts=[];faces=[];N=96;M=64
for j in range(1,M):
    phi=math.pi*j/M
    u=math.cos(phi)
    for i in range(N):
        th=2*math.pi*i/N
        width=.77*math.sin(phi)*(1+.22*u)
        x=width*math.cos(th)+.09*(1-u)*.5
        y=.53*math.sin(phi)*math.sin(th)*(1+.10*u)
        split=.11*math.sin(phi)*math.exp(-((u-.75)/.27)**2)*(1-abs(math.cos(th)))
        z=1.05+.80*u-split
        verts.append((x,y,z))
for j in range(M-2):
    for i in range(N):
        k=j*N+i;n=j*N+(i+1)%N
        faces.append((k,k+N,n+N,n))
top=len(verts);verts.append((0,0,1.85))
bottom=len(verts);verts.append((.09,0,.25))
last=(M-2)*N
for i in range(N):
    n=(i+1)%N
    faces.append((top,i,n))
    faces.append((bottom,last+n,last+i))
mesh=bpy.data.meshes.new('Sculpted ceramic myocardium');mesh.from_pydata(verts,[],faces);mesh.update()
body=bpy.data.objects.new('HeartShell / editable surface',mesh);bpy.context.collection.objects.link(body);finish(body,body.name,ivory)
sub=body.modifiers.new('Ceramic shell finish','SUBSURF');sub.levels=1;sub.render_levels=1
# Offset seam behind the body, a sculpted front visor and tiny metal surround.
rounded('Face bezel / copper inlay',(.01,-.501,1.11),(1.02,.23,.49),.20,copper)
rounded('Face visor / dark glass',(.01,-.595,1.115),(.94,.19,.405),.17,dark)
rounded('Eye_L',(-.235,-.700,1.14),(.125,.038,.166),.056,led)
rounded('Eye_R',(.255,-.700,1.14),(.125,.038,.166),.056,led)
tube('Visor seam highlight',[(-.35,-.690,1.265),(0,-.702,1.294),(.36,-.69,1.265)],.009,greenL)
tube('Friendly smile',[(-.10,-.488,.80),(0,-.514,.76),(.12,-.481,.81)],.023,smile)
# Raised coronary trace routes around the face and sprouts along the lower shell.
tube('LAD / copper trace',[(-.13,-.22,1.73),(-.44,-.27,1.57),(-.57,-.35,1.32),(-.52,-.38,1.06),(-.38,-.42,.78),(-.19,-.35,.53),(.08,-.21,.35)],.036,copper)
tube('Circumflex trace',[(-.49,-.33,1.39),(-.70,-.12,1.17),(-.61,.19,.95),(-.42,.30,.72)],.025,copper)
tube('Diagonal trace',[(-.39,-.42,.80),(-.54,-.34,.70),(-.49,-.22,.52)],.019,copperL)
tube('RCA trace',[(.20,-.19,1.76),(.51,-.28,1.54),(.67,-.23,1.32),(.58,-.39,1.03),(.44,-.40,.73),(.23,-.30,.49)],.032,copper)
tube('Marginal trace',[(.59,-.33,1.04),(.70,-.16,.89),(.55,-.14,.66)],.019,copperL)
# Twin arterial inlet modules, open-looking rims and compression collars.
tube('Aortic ceramic assembly',[(-.22,.065,1.58),(-.28,.08,1.84),(-.16,.075,2.04),(.04,.04,2.09)],.145,green)
tube('Arterial branch',[(.28,.14,1.62),(.31,.12,1.88),(.44,.10,2.01)],.111,greenL)
torus('Aortic inlet brass collar',(.04,.04,2.09),.118,.022,copperL,rotation=(0,math.pi/2,0))
cyl('Aortic inlet inner core',(.045,.04,2.09),.100,.018,joint,rot=(0,math.pi/2,0))
torus('Pulmonary inlet collar',(.44,.10,2.01),.091,.018,copper,rotation=(0,.85,0))
cyl('Pulmonary inlet inner core',(.447,.10,2.015),.076,.018,joint,rot=(0,.85,0))
# Mechanical shoulder gimbals and separate pose pivots.
for sign,label in [(-1,'Left'),(1,'Right')]:
    sx=sign*.64
    uv(label+' shoulder socket',(sx,.015,1.09),(.16,.18,.17),green)
    torus(label+' shoulder collar',(sx,-.11,1.09),.117,.025,copper,rotation=(math.pi/2,0,0))
    pivot=empty('WavePivot' if sign==1 else 'RestPivot',(sx,0,1.09),root)
    tube(label+' arm / curved alloy',[(0,0,0),(sign*.20,-.035,-.15),(sign*.32,-.065,-.31)],.10,green,pivot)
    uv(label+' elbow',(sign*.23,-.045,-.21),(.115,.105,.12),joint,pivot)
    uv(label+' mitten',(sign*.34,-.075,-.34),(.15,.12,.16),ivoryLight,pivot)
    tube(label+' hand seam',[(sign*.32,-.18,-.29),(sign*.36,-.188,-.36),(sign*.41,-.14,-.38)],.015,copper,pivot)
    uv(label+' ankle',(sign*.29,0,.40),(.11,.12,.18),green)
    rounded(label+' boot',(sign*.30,-.05,.20),(.38,.42,.22),.10,green)
    rounded(label+' sole',(sign*.30,-.06,.105),(.40,.44,.055),.025,joint)
    rounded(label+' boot inlay',(sign*.30,-.25,.22),(.19,.025,.055),.022,copperL)
# Three small rivets and badge on rear so the model reads well from another angle.
rounded('Rear spine plate',(0,.43,1.12),(.33,.12,.64),.12,greenL)
for z in (.92,1.12,1.32):cyl('Rear fastener',(.0,.50,z),.035,.018,copperL,rot=(math.pi/2,0,0))
# Export selected model only; camera and studio are retained in .blend for editing.
def descendants(o):
    yield o
    for ch in o.children:yield from descendants(ch)
bpy.ops.object.select_all(action='DESELECT')
for o in descendants(root):o.select_set(True)
bpy.context.view_layer.objects.active=root
bpy.ops.export_scene.gltf(filepath=str(OUT/'xiaomai.glb'),export_format='GLB',use_selection=True,export_apply=True)
# Studio lighting / transparent product portrait
def point_at(o,target):o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
def area(name,loc,target,energy,size,color):
    d=bpy.data.lights.new(name,'AREA');d.energy=energy;d.shape='DISK';d.size=size;d.color=color
    o=bpy.data.objects.new(name,d);bpy.context.collection.objects.link(o);o.location=loc;point_at(o,target)
area('Softbox key',(-3,-4,4.7),(0,0,1.1),430,4.0,(1,.91,.76))
area('Softbox fill',(4,-2,2.8),(0,0,1.1),310,3.5,(.79,.94,.86))
area('Edge light',(1,3,4.6),(0,0,1.3),500,3.0,(.92,1,.94))
scene=bpy.context.scene
scene.world.color=(.36,.36,.36)
scene.render.engine='BLENDER_EEVEE'
scene.render.film_transparent=True
scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA'
scene.render.resolution_x=900;scene.render.resolution_y=900;scene.render.resolution_percentage=100
cam_data=bpy.data.cameras.new('Product portrait');cam=bpy.data.objects.new('Product portrait',cam_data);bpy.context.collection.objects.link(cam)
cam.location=(2.8,-7.5,3.15);point_at(cam,(.01,0,1.11));cam_data.type='ORTHO';cam_data.ortho_scale=2.90;scene.camera=cam
scene.view_settings.view_transform='AgX'
scene.render.filepath=str(OUT/'xiaomai.png')
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'art'/'xiaomai.blend'))
bpy.ops.render.render(write_still=True)
print('Xiaomai: finished editable Blender source, GLB and portrait')
