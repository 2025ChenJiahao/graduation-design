"""Original ArteryLab decorative atlas sculpture; not anatomical or diagnostic.
Run Blender in a factory background session: --python art/login_sculpture.py.
The rings remain individually editable; the web uses a low-opacity rendered still.
"""
import bpy, math
from pathlib import Path
from mathutils import Vector
from math import pi, sin, cos

ROOT=Path(__file__).resolve().parent.parent
OUT=ROOT/'web/public/exhibit'
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
def material(name, color, metal, rough, grain=0):
    m=bpy.data.materials.new(name); m.diffuse_color=(*color,1); m.use_nodes=True
    n=m.node_tree.nodes; p=n.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*color,1)
    p.inputs['Metallic'].default_value=metal; p.inputs['Roughness'].default_value=rough
    if grain:
        t=n.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value=105; t.inputs['Detail'].default_value=2
        b=n.new('ShaderNodeBump'); b.inputs['Strength'].default_value=grain; b.inputs['Distance'].default_value=.025
        m.node_tree.links.new(t.outputs['Fac'],b.inputs['Height']); m.node_tree.links.new(b.outputs['Normal'],p.inputs['Normal'])
    return m
porcelain=material('Satin porcelain · micro texture',(.68,.73,.65),.12,.34,.16)
jade=material('Brushed sage alloy',(.18,.29,.24),.62,.29,.10)
edge=material('Pale champagne alloy',(.55,.44,.28),.75,.25,.08)
shadow=material('Cool stone',(.34,.43,.37),.18,.39,.12)
def profile(t,a,inner=False):
    # A smoothly twisting non-anatomical cross section, inspired by CT contours.
    env=.80+.25*cos(t*pi/2)
    twist=.46*t+.19*sin(t*2)
    aa=a+twist
    cx=.52*sin(t*1.9)+.19*t
    cy=.24*sin(t*2.8)
    outer=env*(1+.115*sin(3*a+1.6*t)+.055*cos(5*a-t))
    if inner: outer*=.55+.10*cos(a+1.3*t)
    return (cx+1.72*outer*cos(aa),cy+1.30*outer*sin(aa))
def ring(i, count, mat):
    t=2*i/(count-1)-1; z=t*2.48
    start=-.29+.23*t; stop=2*pi-.86+.34*t
    n=128; verts=[]; faces=[]
    th=.076 if i%6 else .10
    for j in range(n+1):
        a=start+(stop-start)*j/n
        for inn,dz in ((False,-th/2),(True,-th/2),(True,th/2),(False,th/2)):
            x,y=profile(t,a,inn)
            # Delicate tilt changes from section to section.
            verts.append((x,y,z+dz+.15*sin(a+2*t)*cos(t*pi/2)))
        if j:
            for k in range(4): faces.append((4*(j-1)+k,4*j+k,4*j+(k+1)%4,4*(j-1)+(k+1)%4))
    faces.extend([(3,2,1,0),(4*n,4*n+1,4*n+2,4*n+3)])
    mesh=bpy.data.meshes.new(f'Section {i+1:02d}');mesh.from_pydata(verts,[],faces);mesh.update()
    ob=bpy.data.objects.new(f'Section {i+1:02d} / independent contour',mesh);bpy.context.collection.objects.link(ob)
    mesh.materials.append(mat)
    for p in mesh.polygons:p.use_smooth=True
    bevel=ob.modifiers.new('Machined soft edge','BEVEL');bevel.width=.025;bevel.segments=3
    ob.modifiers.new('Weighted surface normals','WEIGHTED_NORMAL')
def curve(name, coords, radius, mat):
    c=bpy.data.curves.new(name,'CURVE');c.dimensions='3D';c.resolution_u=16;c.bevel_depth=radius;c.bevel_resolution=4
    s=c.splines.new('POLY');s.points.add(len(coords)-1)
    for p,xyz in zip(s.points,coords):p.co=(*xyz,1)
    ob=bpy.data.objects.new(name,c);bpy.context.collection.objects.link(ob);c.materials.append(mat)
    return ob
for i in range(30):
    ring(i,30,edge if i in (0,15,29) else jade if i%6==2 else shadow if i%6==0 else porcelain)
# Flow-line threads connect the outer layers; one fine branching path reveals the inner channel.
for j, a in enumerate((1.0,2.4,3.85)):
    pts=[]
    for s in range(121):
        t=s/60-1; angle=a+.16*sin(t*2.9+j)
        x,y=profile(t,angle)
        pts.append((x*1.035,y*1.035,t*2.48+.15*sin(angle+2*t)*cos(t*pi/2)))
    curve(f'Continuous streamline {j+1}',pts,.019 if j else .029,edge)
for j in range(2):
    pts=[]
    for k in range(91):
        t=k/45-1; a=-.54+j*.48+1.12*sin(t*.9)
        x,y=profile(t,a,True)
        pts.append((x*.78,y*.78,t*2.49))
    curve(f'Inner flow thread {j+1}',pts,.035 if j==0 else .025,jade)
# A few delicate detached arcs on the top plane, like a studio exploded-view.
for i in range(4):
    coords=[]
    for j in range(91):
        a=.25+4.45*j/90
        x,y=profile(1,a);f=1.12+i*.075
        coords.append((x*f,y*f,2.57+i*.035))
    curve(f'Fine upper contour {i+1}',coords,.012,edge if i==0 else shadow)
scene=bpy.context.scene
def point_at(obj,target):obj.rotation_euler=(Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()
def area(name,loc,energy,size,color):
    d=bpy.data.lights.new(name,'AREA');d.energy=energy;d.shape='DISK';d.size=size;d.color=color
    o=bpy.data.objects.new(name,d);bpy.context.collection.objects.link(o);o.location=loc;point_at(o,(0,0,0))
area('Large warm softbox',(-4,-6,7),1550,5,(1,.92,.78))
area('Cool fill',(5,-3,2),800,5,(.78,.92,1))
area('Edge strip',(1,4,5),1650,4,(.86,1,.91))
cam_d=bpy.data.cameras.new('Atlas sculpture product still');cam=bpy.data.objects.new(cam_d.name,cam_d);bpy.context.collection.objects.link(cam)
cam.location=(8,-11,7);point_at(cam,(0,0,.05));cam_d.type='ORTHO';cam_d.ortho_scale=7.8
cam.rotation_euler.rotate_axis('Z',-.23)
scene.camera=cam
scene.world.color=(.36,.36,.36)
scene.render.engine='BLENDER_EEVEE';scene.render.film_transparent=True
scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA'
scene.render.resolution_x=1120;scene.render.resolution_y=1200;scene.render.resolution_percentage=100
scene.view_settings.view_transform='AgX'
scene.render.filepath=str(ROOT/'.runtime'/'login-sculpture.png')
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'art'/'login-sculpture.blend'))
bpy.ops.render.render(write_still=True)
print('Original atlas sculpture rendered successfully')
