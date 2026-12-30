"""Original illustrative atlas geometry. No patient data or diagnostic assertions."""
import bpy, math, random
from mathutils import Vector
from pathlib import Path
root=Path(__file__).resolve().parents[1]
out=root/'web'/'public'/'atlas';out.mkdir(parents=True,exist_ok=True)
random.seed(20)
def clear():
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
def mat(name,color):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1)
    m.use_nodes=True
    bsdf=m.node_tree.nodes.get('Principled BSDF');bsdf.inputs['Base Color'].default_value=(*color,1);bsdf.inputs['Roughness'].default_value=.34
    return m
artery=mat('Arterial clay',(.48,.15,.13));wall=mat('Vessel wall',(.66,.27,.19));plaque=mat('Illustrative plaque',(.86,.63,.26));lining=mat('Inner lining',(.91,.53,.35));ivory=mat('Porcelain',(.69,.76,.69));dark=mat('Section reference',(.19,.33,.28));grey=mat('CT illustration',(.25,.32,.30))
def mesh(name,verts,faces,material):
    d=bpy.data.meshes.new(name);d.from_pydata(verts,[],faces);d.update()
    ob=bpy.data.objects.new(name,d);bpy.context.collection.objects.link(ob);ob.data.materials.append(material)
    for p in d.polygons:p.use_smooth=True
    return ob
def tube(name,points,radius,material):
    c=bpy.data.curves.new(name,'CURVE');c.dimensions='3D';c.bevel_depth=radius;c.bevel_resolution=6;c.resolution_u=18;c.use_fill_caps=True
    sp=c.splines.new('BEZIER');sp.bezier_points.add(len(points)-1)
    for i,(p,co) in enumerate(zip(sp.bezier_points,points)):
        p.co=co;p.handle_left_type='AUTO';p.handle_right_type='AUTO';p.radius=1-.52*i/max(1,len(points)-1)
    o=bpy.data.objects.new(name,c);bpy.context.collection.objects.link(o);o.data.materials.append(material);return o
def orb(name,loc,scale,material):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=32,location=loc);o=bpy.context.object;o.name=name;o.scale=scale;o.data.materials.append(material)
    for p in o.data.polygons:p.use_smooth=True
    return o
def camera(loc,target=(0,0,0),scale=5.8):
    bpy.ops.object.camera_add(location=loc);o=bpy.context.object;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler();o.data.type='ORTHO';o.data.ortho_scale=scale;bpy.context.scene.camera=o
    s=bpy.context.scene;s.render.engine='BLENDER_WORKBENCH';s.render.resolution_x=880;s.render.resolution_y=620;s.render.resolution_percentage=100;s.display.shading.light='STUDIO';s.display.shading.studiolight_rotate_z=.4;s.display.shading.color_type='MATERIAL';s.display.shading.show_cavity=True;s.display.shading.cavity_type='BOTH';s.display.shading.show_shadows=True;s.display.shading.show_specular_highlight=True;s.render.film_transparent=True
def save(name,loc,scale=5.8,export=True):
    camera(loc,scale=scale);s=bpy.context.scene;s.render.filepath=str(out/(name+'.png'))
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(root/'art'/(name+'.blend')),compress=True)
    if export:bpy.ops.export_scene.gltf(filepath=str(out/(name+'.glb')),export_format='GLB',export_cameras=False,export_lights=False,export_texcoords=False)
    bpy.ops.render.render(write_still=True)
clear()
tube('Left descending branch',[(0,0,2.0),(-.24,0,1.55),(-.4,.1,.82),(-.52,.14,.1),(-.24,.22,-.8),(.03,.3,-1.75)],.18,artery)
tube('Circumflex',[(0,0,1.65),(.65,.08,1.42),(1.3,.44,1.19),(1.62,.58,.6),(1.15,.75,-.27)],.135,artery)
tube('Right coronary',[(.1,.25,1.75),(-.98,.34,1.36),(-1.55,.55,.7),(-1.62,.83,-.13),(-.99,1.04,-1.19)],.15,artery)
main=[(-.24,0,1.55),(-.4,.1,.82),(-.46,.12,.43),(-.52,.14,.1),(-.4,.18,-.35),(-.24,.22,-.8),(-.12,.25,-1.2)]
for i,(x,y,z) in enumerate(main):
    side=-1 if i%2==0 else 1
    junction=(x+side*.52,y+.12,z-.15)
    tube('Diagonal '+str(i),[(x,y,z),junction,(x+side*.94,y+.24,z-.41),(x+side*1.18,y+.41,z-.65)],.071-i*.004,artery)
    if i<5:
        tube('Secondary '+str(i),[junction,(junction[0]+side*.28,junction[1]+.05,junction[2]+.03),(junction[0]+side*.49,junction[1]+.16,junction[2]-.14)],.032,artery)
for i,origin in enumerate([(.65,.08,1.42),(1.30,.44,1.19),(1.62,.58,.60),(1.39,.67,.17)]):
    x,y,z=origin
    tube('Marginal '+str(i),[origin,(x+.27,y+.25,z-.28),(x+.12,y+.48,z-.62)],.065,artery)
save('coronary',(4,-8,4),5.8)
clear()
# Longitudinal cutaway; actual annular surface with open top, not an inferred patient's lesion.
n=86;length=3.5;steps=18;verts=[]
for j in range(steps+1):
    z=-length/2+length*j/steps
    for r in (.74,.94):
        for i in range(n+1):
            a=math.radians(35+285*i/n);verts.append((r*math.cos(a),r*math.sin(a),z))
faces=[];stride=2*(n+1)
for j in range(steps):
    for k in range(2):
        for i in range(n):
            a=j*stride+k*(n+1)+i;faces.append((a,a+1,a+1+stride,a+stride))
    for i in (0,n):
        a=j*stride+i;faces.append((a,a+n+1,a+n+1+stride,a+stride))
for j in (0,steps):
    for i in range(n):
        a=j*stride+i;faces.append((a,a+1,a+n+2,a+n+1))
mesh('Cut vessel wall',verts,faces,wall)
orb('Illustrative eccentric plaque',(-.51,-.18,.18),(.29,.46,1.17),plaque)
tube('Lumen boundary',[(-.62,-.36,-1.66),(-.64,-.36,-.3),(-.62,-.36,1.66)],.035,lining)
for z in (-1.75,1.75):
    for radius,matl,thick in [(.77,lining,.027),(.88,artery,.021),(.93,wall,.018)]:
        pts=[(radius*math.cos(math.radians(35+285*i/48)),radius*math.sin(math.radians(35+285*i/48)),z) for i in range(49)]
        tube('Wall stratum ring',pts,thick,matl)
save('plaque',(6,5,5),6.2)
clear()
# Physical slice-stack teaching model. Synthetic anatomy shapes, not real image voxels.
for j in range(6):
    z=-1.5+j*.58
    bpy.ops.mesh.primitive_cylinder_add(vertices=96,radius=1.35-.035*j,depth=.075,location=(0,0,z));o=bpy.context.object;o.name='Slice '+str(j+1);o.data.materials.append(ivory if j!=3 else dark)
    for i in range(3):
        angle=i*2.1+j*.27
        orb('Synthetic lumen',(.64*math.cos(angle),.58*math.sin(angle),z+.055),(.18+.03*i,.22,.025),artery)
    orb('Anatomy silhouette',(-.13,.17,z+.045),(.5,.42,.025),grey)
tube('Volume axis',[(0,0,-1.75),(0,0,1.75)],.035,dark)
save('slices',(5,-7,5),6.0)
# Preserve the original editable heart, make a separate illuminated specimen render.
bpy.ops.wm.open_mainfile(filepath=str(root/'art'/'heart.blend'))
for m in bpy.data.materials:
    if m.name in ('Ventricle','Atrium'):m.diffuse_color=(.57,.29,.24,1)
    elif m.name=='Artery':m.diffuse_color=(.71,.18,.11,1)
    elif m.name=='Vein':m.diffuse_color=(.21,.36,.34,1)
    elif m.name=='Thread':m.diffuse_color=(.74,.48,.40,1)
save('heart-editorial',(2,-8,2.9),6.2,False)



