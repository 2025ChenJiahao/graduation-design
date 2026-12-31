"""Three original studio objects for the authenticated workspace.
Decorative, non-diagnostic illustrations; each scene is saved as an editable .blend."""
import bpy, math
from mathutils import Vector
from pathlib import Path
from math import sin,cos,pi
ROOT=Path(__file__).resolve().parent.parent
def mat(name,color,metal=.0,rough=.36):
    m=bpy.data.materials.new(name); m.diffuse_color=(*color,1);m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*color,1)
    p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=rough
    return m
def box(name,loc,scale,material,bev=.08):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
    o=bpy.context.object;o.name=name;o.dimensions=scale;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    o.data.materials.append(material)
    b=o.modifiers.new('Machined radius','BEVEL');b.width=bev;b.segments=5
    o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
    return o
def line(name,pts,r,material):
    c=bpy.data.curves.new(name,'CURVE');c.dimensions='3D';c.bevel_depth=r;c.bevel_resolution=4
    s=c.splines.new('POLY');s.points.add(len(pts)-1)
    for p,v in zip(s.points,pts):p.co=(*v,1)
    o=bpy.data.objects.new(name,c);bpy.context.collection.objects.link(o);c.materials.append(material)
    return o
def aim(o,t=(0,0,0)):o.rotation_euler=(Vector(t)-o.location).to_track_quat('-Z','Y').to_euler()
def light(name,loc,power,size,color):
    d=bpy.data.lights.new(name,'AREA');d.energy=power;d.shape='DISK';d.size=size;d.color=color
    o=bpy.data.objects.new(name,d);bpy.context.collection.objects.link(o);o.location=loc;aim(o)
def circle(name,loc,r,th,material):
    bpy.ops.mesh.primitive_torus_add(major_segments=96,minor_segments=16,location=loc,major_radius=r,minor_radius=th)
    o=bpy.context.object;o.name=name;o.data.materials.append(material)
    for p in o.data.polygons:p.use_smooth=True
    return o
for design in ('archive','processing','report'):
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
    # Color-blocked collection: cobalt archive, deep mineral teal scanner, rust-red folio.
    porcelain=mat('Ivory enamel',(.78,.72,.60),.06,.27)
    gold=mat('Brushed amber brass',(.64,.30,.065),.65,.27)
    coral=mat('Coral enamel',(.56,.10,.055),.12,.30)
    if design=='archive':
        jade=mat('Ultramarine anodised alloy',(.023,.105,.32),.37,.26)
        mist=mat('Glazed cornflower ceramic',(.09,.28,.57),.13,.30)
        accent=mat('Pale blue ceramic',(.32,.52,.72),.08,.32)
    elif design=='processing':
        jade=mat('Petrol teal lacquer',(.012,.23,.22),.39,.27)
        mist=mat('Sea glass enamel',(.045,.44,.36),.14,.32)
        accent=mat('Bright ice blue ceramic',(.16,.40,.56),.16,.31)
    else:
        jade=mat('Wine red embossed ink',(.18,.025,.045),.22,.31)
        mist=mat('Terracotta glazed cover',(.48,.075,.045),.08,.31)
        accent=mat('Dusty salmon leaf',(.67,.25,.16),.08,.32)
    if design=='archive':
        # A physical index of CT planes, each with shallow engraved contours.
        for i in range(9):
            z=(i-4)*.23;x=(i-4)*.12
            box(f'Tomographic plate {i+1}',(x,0,z),(3.5,2.4,.13),(jade,mist,porcelain,accent,porcelain,mist,porcelain,accent,jade)[i],.065)
            for j in range(3):
                pts=[]
                for k in range(121):
                    a=2*pi*k/120;r=.47+j*.16
                    pts.append((x+.38+r*(1+.13*sin(3*a+i*.3))*cos(a),r*.78*sin(a),z+.077))
                line(f'Engraved contour {i}-{j}',pts,.014,(porcelain if i in (0,1,5,8) else jade) if j==1 else gold)
            box('Index tab',(x-1.42,-1.12,z+.062),(.24,.19,.035),coral if i%3==1 else gold,.012)
        for side in (-1,1):
            box('Edge storage rail',(side*2.02,0,-1.15),(.19,2.75,.18),jade,.04)
    elif design=='processing':
        # A layered instrument: 4 concentric alloy rings and a fine scan matrix.
        for i in range(5):
            z=(i-2)*.30
            circle(f'Isolation ring {i}',(0,0,z),1.43-.095*i,.075,(jade,accent,porcelain,mist,jade)[i])
            for j in range(12):
                a=j*pi/6
                box('Registration fiducial',(1.43*cos(a),1.43*sin(a),z),(.105,.105,.10),coral if j%6==0 else gold,.018)
        for i in range(-5,6):
            line('Sampling trace',[(i*.22,-1.12,0),(i*.22,1.12,0)],.012,mist)
            line('Sampling trace',[(-1.12,i*.22,0),(1.12,i*.22,0)],.012,mist)
        for i in range(6):
            pts=[((.32+.085*i)*cos(a*pi/60),(.32+.085*i)*sin(a*pi/60),.56+.16*sin(a*pi/30+i)) for a in range(121)]
            line('Signal loop',pts,.024,gold if i%2 else mist)
        box('Instrument plinth',(0,0,-.92),(3.5,3.5,.20),jade,.12)
    else:
        # A bound review folio with embossed diagrams and a brass closure.
        for i in range(7):
            box(f'Folio layer {i}',(i*.06,0,(i-3)*.105),(3.40,2.50,.075),(jade,porcelain,accent,porcelain,porcelain,accent,porcelain)[i],.032)
        top=.41
        box('Cover',(0.35,0,top),(3.42,2.52,.14),mist,.09)
        box('Title strip',(.36,-.76,top+.079),(2.45,.30,.024),porcelain,.011)
        for k in range(5):
            box('Embossed rule',(.13,.47-k*.15,top+.079),(1.82-.13*(k%3),.028,.018),porcelain,.008)
        for k in range(3):circle('Seal relief',(1.18,.55,top+.09),.17+.075*k,.019,gold)
        box('Binding clasp',(-1.14,0,top+.12),(.24,2.15,.12),gold,.045)
    scene=bpy.context.scene
    light('Warm softbox',(-5,-4,7),1600,5,(1,.93,.82));light('Cool side fill',(5,-3,3),850,4,(.8,.93,1));light('Rim light',(0,5,5),1400,4,(.9,1,.92))
    d=bpy.data.cameras.new('Product still');o=bpy.data.objects.new('Product still',d);bpy.context.collection.objects.link(o)
    o.location=(6,-8,6);aim(o);d.type='ORTHO';d.ortho_scale={'processing':6.25,'archive':6.65,'report':5.6}[design];scene.camera=o
    scene.world.color=(.35,.35,.35);scene.render.engine='BLENDER_EEVEE';scene.render.film_transparent=True
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA';scene.render.resolution_x=850;scene.render.resolution_y=650;scene.render.resolution_percentage=100;scene.view_settings.view_transform='AgX'
    scene.render.filepath=str(ROOT/'.runtime'/f'workspace-{design}.png')
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'art'/f'workspace-{design}.blend'))
    bpy.ops.render.render(write_still=True)
    print('Rendered',design)
