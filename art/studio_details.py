"""Original non-diagnostic studio objects for ArteryLab. Each model is editable,
lit and rendered with physically based materials before WebP/PNG conversion."""
import bpy, math
from math import sin, cos, pi
from mathutils import Vector
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def material(name, color, metal=0, rough=.32, coat=.15, grain=.04):
    m=bpy.data.materials.new(name); m.use_nodes=True;m.diffuse_color=(*color,1)
    n=m.node_tree.nodes;p=n.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*color,1)
    p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=rough;p.inputs['Coat Weight'].default_value=coat
    if grain:
        tex=n.new('ShaderNodeTexNoise');tex.inputs['Scale'].default_value=95;tex.inputs['Detail'].default_value=2
        b=n.new('ShaderNodeBump');b.inputs['Strength'].default_value=grain;b.inputs['Distance'].default_value=.022
        m.node_tree.links.new(tex.outputs['Fac'],b.inputs['Height']);m.node_tree.links.new(b.outputs['Normal'],p.inputs['Normal'])
    return m
def finish(o,name,m):
    o.name=name;o.data.materials.append(m);return o
def bevel(o,r):
    b=o.modifiers.new('Machined edge radius','BEVEL');b.width=r;b.segments=4
    o.modifiers.new('Weighted normals','WEIGHTED_NORMAL');return o
def box(name,loc,dim,mat,r=.06,rot=0):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.dimensions=dim
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.rotation_euler.z=rot
    return bevel(finish(o,name,mat),r)
def tube(name,pts,r,mat,closed=False):
    c=bpy.data.curves.new(name,'CURVE');c.dimensions='3D';c.bevel_depth=r;c.bevel_resolution=4;c.use_fill_caps=True
    s=c.splines.new('POLY');s.points.add(len(pts)-1);s.use_cyclic_u=closed
    for p,x in zip(s.points,pts):p.co=(*x,1)
    o=bpy.data.objects.new(name,c);bpy.context.collection.objects.link(o);return finish(o,name,mat)
def torus(name,loc,r,th,mat,rot=(0,0,0)):
    bpy.ops.mesh.primitive_torus_add(major_segments=96,minor_segments=16,location=loc,major_radius=r,minor_radius=th,rotation=rot)
    o=finish(bpy.context.object,name,mat)
    for p in o.data.polygons:p.use_smooth=True
    return o
def disc(name,loc,r,depth,mat,rot=(0,0,0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=96,radius=r,depth=depth,location=loc,rotation=rot)
    o=finish(bpy.context.object,name,mat)
    for p in o.data.polygons:p.use_smooth=True
    return bevel(o,.025)
def dot(name,loc,r,mat):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,radius=r,location=loc)
    o=finish(bpy.context.object,name,mat)
    for p in o.data.polygons:p.use_smooth=True
    return o
def shield(name,points,th,mat):
    # flat badge shape extruded along y; bevel preserves all silhouette edges.
    n=len(points);verts=[(x,y,z) for y in (-th/2,th/2) for x,z in points]
    faces=[tuple(range(n-1,-1,-1)),tuple(range(n,n*2))]
    for i in range(n):j=(i+1)%n;faces.append((i,j,j+n,i+n))
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(verts,[],faces);mesh.update()
    o=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(o)
    return bevel(finish(o,name,mat),.06)
def aim(o,t=(0,0,0)):o.rotation_euler=(Vector(t)-o.location).to_track_quat('-Z','Y').to_euler()
def light(name,xyz,power,size,c,t):
    d=bpy.data.lights.new(name,'AREA');d.energy=power;d.shape='DISK';d.size=size;d.color=c
    o=bpy.data.objects.new(name,d);bpy.context.collection.objects.link(o);o.location=xyz;aim(o,t)
for design in ('intake','optics','reconstruction','access','engine','audit','monitor'):
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
    ivory=material('Satin ivory enamel',(.78,.73,.65),.08,.32,.25)
    blue=material('Cobalt anodized alloy',(.025,.105,.32),.32,.26,.25)
    teal=material('Petrol ceramics',(.014,.20,.21),.24,.29,.32)
    aqua=material('Sea glass porcelain',(.055,.39,.40),.11,.28,.20)
    copper=material('Brushed warm brass',(.72,.36,.085),.63,.24,.16)
    coral=material('Burnished terracotta',(.50,.09,.055),.12,.34,.26)
    charcoal=material('Graphite',(.025,.045,.052),.20,.38,.10)
    silver=material('Ceramic steel',(.42,.54,.60),.55,.25,.14)
    if design=='intake':
        box('Import dock',(0,0,-.78),(3.65,2.5,.38),teal,.14)
        box('Recessed media rail',(0,-.06,-.57),(3.02,1.95,.13),charcoal,.07)
        for i in range(4):
            x=(i-1.5)*.67
            box('Data cartridge '+str(i),(x,.2,.05+i*.18),(.55,1.45,1.16+i*.09),[blue,ivory,aqua,coral][i],.09)
            box('Copper contact',(x,-.55,.10+i*.18),(.38,.055,.12),copper,.02)
            for j in range(3):
                box('Index engraving',(x,-.56,.31+i*.18+j*.10),(.28,.023,.02),charcoal if i==1 else ivory,.008)
        box('Status light rail',(0,-1.26,-.72),(1.66,.04,.07),silver,.025)
        for x in (-.58,-.30,0,.30,.58):dot('Dock indicator',(x,-1.29,-.72),.042,aqua if x<=0 else copper)
    elif design=='optics':
        box('Optical examination tile',(0,0,-.64),(3.70,2.75,.19),blue,.13)
        box('Inset ceramic plane',(0,0,-.51),(3.36,2.40,.12),ivory,.08)
        for j in range(4):
            pts=[((.44+j*.19)*(1+.12*cos(a*3))*cos(a),(.44+j*.19)*.78*sin(a),-.43) for a in [2*pi*k/128 for k in range(128)]]
            tube('Abstract contour',pts,.016,blue if j%2 else aqua,True)
        disc('Optic surface',(.36,.15,-.18),1.04,.13,silver)
        torus('Cobalt outer bezel',(.36,.15,-.06),1.04,.105,blue)
        torus('Brass inset',(.36,.15,.015),.92,.035,copper)
        for i in range(16):
            a=i*pi/8
            tube('Focus tick',[(.36+.81*cos(a),.15+.81*sin(a),.01),(.36+.9*cos(a),.15+.9*sin(a),.01)],.012,charcoal)
        box('Focus crosshair horizontal',(.36,.15,.034),(1.28,.025,.018),teal,.009)
        box('Focus crosshair vertical',(.36,.15,.034),(.025,1.28,.018),teal,.009)
        box('Optic grip',(-1.04,-.86,-.12),(1.20,.38,.27),teal,.10,rot=.65)
        box('Grip metal tip',(-1.47,-1.18,-.12),(.29,.41,.26),copper,.07,rot=.65)
    elif design=='reconstruction':
        box('Geometry plinth',(0,0,-1.17),(3.6,2.72,.22),charcoal,.13)
        for i in range(3):torus('Precision anchor',(0,0,-.98),.69+i*.22,.022,copper if i==2 else aqua)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3,radius=1.13,location=(0,0,.20))
        wire=bpy.context.object
        for v in wire.data.vertices:
            x,y,z=v.co;f=1+.12*sin(4*x+3*z)+.09*cos(5*y-2*z);v.co=(x*f*1.13,y*f*.80,z*f)
        solid=wire.copy();solid.data=wire.data.copy();bpy.context.collection.objects.link(solid)
        finish(wire,'Triangulated open surface',aqua)
        mod=wire.modifiers.new('Open topology','WIREFRAME');mod.thickness=.021;mod.use_even_offset=True
        # Interior sculpt is deliberately schematic, not a patient mesh.
        solid.scale=(.76,.76,.76);finish(solid,'Schematic reconstructed solid',teal)
        for p in solid.data.polygons:p.use_smooth=False
        for k,v in enumerate(wire.data.vertices):
            if k%11==0:dot('Registration point',wire.location+v.co,.044,copper if k%3 else coral)
        for i in range(3):
            a=i*2*pi/3
            tube('Support post',[(1.18*cos(a),1.18*sin(a),-.99),(.93*cos(a),.93*sin(a),-.50)],.036,silver)
    elif design=='access':
        box('Credential pedestal',(0,0,-.90),(3.65,2.38,.24),charcoal,.13)
        outline=[(-1.08,1.14),(0,1.49),(1.08,1.14),(1.02,.16),(.70,-.38),(0,-.72),(-.70,-.38),(-1.02,.16)]
        ob=shield('Shield enamel',outline,.25,teal);ob.location.y=-.20
        tube('Metal shield edge',[(x,-.35,z) for x,z in outline],.045,copper,True)
        box('Lock case',(0,-.40,.38),(.67,.15,.60),ivory,.08)
        tube('Lock shackle',[(-.22,-.40,.68),(-.22,-.40,.88),(-.15,-.40,1.01),(.15,-.40,1.01),(.22,-.40,.88),(.22,-.40,.68)],.065,copper)
        disc('Keyway',(0,-.49,.41),.085,.035,charcoal,rot=(pi/2,0,0))
        box('Keyway slot',(0,-.51,.30),(.07,.026,.16),charcoal,.025)
        for x in (-1.42,1.42):
            box('Credential token',(x,.40,-.18),(.44,.67,.94),blue,.075)
            box('Credential inset',(x,.035,-.04),(.31,.035,.35),silver,.04)
    elif design=='engine':
        box('Inference board',(0,0,-.64),(3.7,2.9,.22),teal,.11)
        for i in range(8):
            x=(i-3.5)*.31
            for side in (-1,1):
                tube('Signal trace',[(x,side*.67,-.50),(x,side*(.93+.075*(i%3)),-.50),(x+.16,side*1.23,-.50)],.024,copper)
                dot('Via',(x+.16,side*1.23,-.48),.041,copper)
        for i in range(8):
            y=(i-3.5)*.24
            for side in (-1,1):box('Chip lead',(side*1.03,y,-.39),(.32,.105,.08),copper,.025)
        box('Ceramic system package',(0,0,-.29),(1.99,1.89,.42),charcoal,.11)
        box('Machined heat spreader',(0,0,-.035),(1.70,1.58,.20),silver,.08)
        for i in range(7):
            box('Heat sink fin',((i-3)*.21,0,.20),(.12,1.54,.30),blue,.025)
        for x in (-1.52,1.52):
            for y in (-1.04,.98):
                box('Surface module',(x,y,-.40),(.36,.45,.20),coral if y<0 else ivory,.05)
                for dy in (-.12,.12):box('Module contact',(x,y+dy,-.265),(.23,.065,.025),copper,.012)
    elif design=='audit':
        for i in range(4):
            box('Immutable ledger leaf',(0.075*i,.02,(i-3)*.16),(3.16,2.41,.12),[blue,ivory,ivory,coral][i],.035)
        for j in range(5):
            yy=.66-j*.31
            box('Record rule',(-.49,yy,.075),(1.15,.043,.024),ivory,.009)
            box('Timestamp block',(.27,yy,.075),(.24,.13,.023),copper,.016)
        disc('Time wheel',(1.12,.25,.19),.73,.18,blue)
        torus('Time bezel',(1.12,.25,.30),.68,.047,copper)
        for i in range(12):
            a=i*pi/6
            tube('Clock marker',[(1.12+.49*cos(a),.25+.49*sin(a),.306),(1.12+.59*cos(a),.25+.59*sin(a),.306)],.022,ivory)
        tube('Clock hands',[(1.12,.25+.38,.33),(1.12,.25,.33),(1.43,.12,.33)],.036,copper)
        dot('Clock center',(1.12,.25,.338),.063,ivory)
        box('Binding hardware',(-1.17,0,.13),(.22,2.10,.18),copper,.04)
    else:
        box('Monitor base',(0,0,-.88),(3.62,2.28,.25),charcoal,.12)
        box('Instrument housing',(0,.15,.18),(3.33,.72,2.03),teal,.15)
        box('Recessed display',(0,-.24,.25),(3.00,.095,1.74),charcoal,.11)
        for x in range(-6,7):tube('Vertical display grid',[(x*.205,-.294,-.42),(x*.205,-.294,.91)],.008,teal)
        for z in range(-2,5):tube('Horizontal display grid',[(-1.30,-.295,z*.19),(1.30,-.295,z*.19)],.008,teal)
        pts=[(-1.30,-.34,.23),(-.93,-.34,.23),(-.76,-.34,.40),(-.62,-.34,.22),(-.42,-.34,.21),(-.23,-.34,.83),(-.05,-.34,-.30),(.13,-.34,.33),(.44,-.34,.24),(.56,-.34,.38),(.78,-.34,.22),(1.30,-.34,.22)]
        tube('Abstract event trace',pts,.027,aqua)
        for i in range(3):
            disc('Status dial',(-.60+i*.60,-.24,-.65),.12,.12,[ivory,copper,coral][i],rot=(pi/2,0,0))
    scene=bpy.context.scene
    target=(0,0,.15 if design in ('access','monitor') else -.03)
    light('Large warm key',(-4,-5,6),1450,4.2,(1,.92,.82),target)
    light('Cool wide fill',(5,-3,3),650,4.0,(.82,.94,1),target)
    light('Product edge strip',(1,4,5),1600,3.0,(.95,1,.95),target)
    cam_d=bpy.data.cameras.new('Editorial product camera');cam=bpy.data.objects.new(cam_d.name,cam_d);bpy.context.collection.objects.link(cam)
    cam.location=(5.2,-9.2,5.8 if design not in ('access','monitor') else 3.9);aim(cam,target);cam_d.type='ORTHO';cam_d.ortho_scale=5.75 if design not in ('access','monitor') else 5.6
    scene.camera=cam;scene.world.color=(.28,.28,.28)
    scene.render.engine='BLENDER_EEVEE';scene.render.film_transparent=True
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA'
    scene.render.resolution_x=900;scene.render.resolution_y=700;scene.render.resolution_percentage=100
    scene.view_settings.view_transform='AgX'
    scene.render.filepath=str(ROOT/'.runtime'/f'studio-{design}.png')
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'art'/f'studio-{design}.blend'))
    bpy.ops.render.render(write_still=True)
    print('Rendered studio',design)