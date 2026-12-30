"""Blender --background --factory-startup --python art/exhibit.py
Optional arguments after -- are scene names. Educational geometry, arbitrary units.
"""
import bpy
import bmesh
import sys
import random
from pathlib import Path
from math import sin, cos, pi, exp
from mathutils import Vector

ART = Path(__file__).resolve().parent
OUT = ART.parent / 'web/public/exhibit'
OUT.mkdir(exist_ok=True)
if bpy.data.filepath:
    raise RuntimeError('Run in a new Blender session')
bpy.context.preferences.filepaths.save_version = 0
palette = {
    'Wall': (.35,.077,.051), 'Auricle': (.43,.095,.066), 'Aorta': (.55,.165,.09),
    'Venous': (.076,.178,.183), 'Pulmonary': (.116,.23,.22),
    'Left': (.86,.274,.083), 'Right': (.72,.144,.06), 'Fibres': (.52,.17,.10),
    'Outer': (.31,.05,.036), 'Media': (.68,.19,.115), 'Intima': (.93,.47,.26),
    'Core': (.93,.46,.06), 'Cap': (.97,.71,.39), 'Mineral': (.9,.855,.72),
    'Contour': (.4,.94,.74), 'Plane': (.08,.18,.165), 'Surface': (.77,.235,.11)
}

def mesh(name, xyz, faces, material, smooth=True):
    geo = bpy.data.meshes.new(name)
    geo.from_pydata(xyz, [], faces)
    geo.update()
    bm = bmesh.new()
    bm.from_mesh(geo)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(geo)
    bm.free()
    obj = bpy.data.objects.new(name, geo)
    collection.objects.link(obj)
    geo.materials.append(mats[material])
    for poly in geo.polygons:
        poly.use_smooth = smooth
    return obj


def apply(obj, mod):
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)


def loft(path, radii, n=14):
    # Transport the last radial vector between samples to avoid twisting at inflections.
    xyz, faces = [], []
    axis = Vector((1,0,0))
    for i, p in enumerate(path):
        tangent = (path[min(i+1,len(path)-1)] - path[max(0,i-1)]).normalized()
        if abs(tangent.dot(axis)) > .999:
            axis = tangent.orthogonal()
        axis = (axis - tangent*tangent.dot(axis)).normalized()
        side = tangent.cross(axis)
        for j in range(n):
            theta = 2*pi*j/n
            xyz.append(p + (axis*cos(theta)+side*sin(theta))*radii[i])
            if i:
                a, b = i*n+j, i*n+(j+1)%n
                faces.append((a-n,b-n,b,a))
    faces.extend([list(reversed(range(n))),list(range(len(xyz)-n,len(xyz)))])
    return xyz, faces


def union(name, paths, mat, voxel=0):
    vertices, polys = [], []
    for line, radii in paths:
        xyz, faces = loft(line, radii, 12 if voxel else 8)
        polys.extend([tuple(k+len(vertices) for k in face) for face in faces])
        vertices.extend(xyz)
    obj = mesh(name, vertices, polys, mat)
    if voxel:
        # Fuse daughter ostia, fair the saddles, preserve more geometry at bifurcations.
        mod = obj.modifiers.new('Junctions','REMESH')
        mod.mode = 'VOXEL'
        mod.voxel_size = voxel
        mod.use_smooth_shade = True
        apply(obj,mod)
        mod = obj.modifiers.new('Fair bifurcations','SMOOTH')
        mod.iterations,mod.factor = 5,.75
        apply(obj,mod)
        mod = obj.modifiers.new('Curvature budget','DECIMATE')
        mod.ratio = .19
        apply(obj,mod)
    return obj


def heart(tree=False):
    names = dict.fromkeys(['Aortic arch','Brachiocephalic','Carotid','Subclavian'],'Aorta')
    names.update({'Myocardium':'Wall','Auricle':'Auricle','Left appendage':'Auricle',
                  'Vena cava':'Venous','LPV':'Venous','RPV':'Venous',
                  'Pulmonary trunk':'Pulmonary','RPA':'Pulmonary'})
    with bpy.data.libraries.load(str(ART/'heart-editorial.blend')) as (_, dest):
        dest.objects = list(names)
    body = next(x for x in dest.objects if x.name=='Myocardium')
    verts = [v.co.copy() for v in body.data.vertices]
    assert len(verts)==109*160
    def sample(t,a,offset=0):
        row,col = max(.001,min(.999,t))*108, ((a+pi)/(2*pi)%1)*160
        i,j = int(row),int(col)
        def at(r):
            return verts[r*160+j].lerp(verts[r*160+(j+1)%160],col-j)
        v = at(i).lerp(at(i+1),row-i)
        return v+Vector((sin(a),-cos(a),cos(t*pi)))*offset
    for obj in dest.objects:
        mat = names[obj.name]
        if tree and mat != 'Aorta':
            continue
        collection.objects.link(obj)
        obj.name = mat+'_'+obj.name.replace(' ','')
        obj.data.materials.clear()
        obj.data.materials.append(mats[mat])
        if obj.type == 'CURVE':
            obj.data.resolution_u = 10
            obj.data.bevel_resolution = 4
            edge = obj.modifiers.new('Soft lip','BEVEL')
            edge.width,edge.segments,edge.angle_limit = .008,3,.65
        else:
            # Seal polar holes and add oblique myocardial striation relief.
            bm = bmesh.new()
            bm.from_mesh(obj.data)
            bmesh.ops.holes_fill(bm,edges=[e for e in bm.edges if e.is_boundary])
            bm.to_mesh(obj.data)
            bm.free()
            for k,v in enumerate(obj.data.vertices):
                t,a = (k//160)/108, (k%160)*pi/80-pi
                v.co = sample(t,a,.004*sin(53*a-44*t+1.1*sin(6*a))*sin(pi*t))
            sub = obj.modifiers.new('Silhouette','SUBSURF')
            sub.levels=sub.render_levels=1
            fine=obj.modifiers.new('Export budget','DECIMATE')
            fine.ratio=.43

    for left in (True,False):
        mat = 'Left' if left else 'Right'
        paths = []
        def lad(t):
            h=.232+.697*t
            return h,.18+.30*sin(5*h)+.021*sin(21*t)
        def groove(t):
            return (.232+.106*t+.021*sin(t*8),lad(0)[1]+2.54*t) if left else (.235+.175*t-.025*sin(9*t),-.24-2.78*t)
        start = sample(*groove(0),.034)
        base = Vector((-.16 if left else -.4,-.28,.814))
        paths.append(([base,base.lerp(start,.47)+Vector((0,-.08,.071)),start],[.062,.059,.053]))
        for route,count in ([(lad,7),(groove,5)] if left else [(groove,7)]):
            line, radii = [], []
            for j in range(91):
                r = .045*(1-.78*(j/90)**1.45)
                line.append(sample(*route(j/90),r*.62))
                radii.append(r)
            paths.append((line,radii))
            for k in range(count):
                j=8+int(k*65/count)
                lat,angle=route(j/90)
                spread = (.54 if k%2==0 else -.51) if route==lad else (.32 if left else -.33)
                step = min(.938-lat,random.uniform(.17,.31) if route==lad else random.uniform(.32,.54))
                def off(t):
                    return lat+step*t,angle+spread*(t+.18*sin(t*3))+.028*sin(10*t)
                child=[line[j]]+[sample(*off(u/32),.017-.011*u/32) for u in range(1,33)]
                paths.append((child,[radii[j]*.61*(1-u/46) for u in range(33)]))
                for fork in [11,19]:
                    h,a=off(fork/32)
                    twig=[child[fork]]+[sample(h+.29*step*u/14,a+(.23 if fork==11 else -.21)*u/14,.009) for u in range(1,15)]
                    paths.append((twig,[.012-.006*u/14 for u in range(15)]))
        union(mat+'_coronary',paths,mat,.008 if tree else .009)
    if not tree:
        fibres=[]
        for j in range(60):
            ts=[.12+.75*i/56 for i in range(57)]
            a=j*pi/30
            fibres.append(([sample(t,a+t*.85+.12*sin(5*t),.002) for t in ts],
                           [.0024*sin(t*pi) for t in ts]))
        union('Fibres_epicardial',fibres,'Fibres')
        paths=[]
        for j in range(12):
            ts=[.30+.51*i/40 for i in range(41)]
            paths.append(([sample(t,j*pi/6+.29*sin(5*t+j),.008) for t in ts],[.017*(1-.91*i/40) for i in range(41)]))
        union('Venous_returns',paths,'Venous')

def plaque():
    # Curved longitudinal cut. Eccentric lesion extends inward from the intima.
    for name,start,end,inner,outer in [('Outer',-1.75,1.68,.77,.88),('Media',-1.76,1.78,.63,.77),
        ('Intima',-1.77,1.88,.59,.63),('Core',-1.38,1.38,0,.59),('Cap',-1.4,1.4,0,0)]:
        xyz,faces=[],[]
        n,m=64,46
        for face in range(2):
            for i in range(n+1):
                x=start+(end-start)*i/n
                for j in range(m+1):
                    a=-2.25+4.2*j/m
                    r=outer if face else inner
                    height=.365*exp(-((x-.12)/.68)**2-((a+2.22)/.71)**2)*(1+.095*sin(x*10+3*a))
                    if name=='Core':
                        r=.59 if face else .582-height
                    if name=='Cap':
                        r=.582-height-(0 if face else .033)
                    r*=1+.018*sin(a*4+x*3)-.03*x
                    xyz.append((x,r*cos(a)+.065*x*x,r*sin(a)+.11*sin(1.4*x)))
                    b=len(xyz)-1
                    if i and j:
                        faces.append((b-m-2,b-m-1,b,b-1))
                    if face:
                        d=(m+1)*(n+1)
                        if i and j in (0,m):
                            faces.append((b,b-m-1,b-m-1-d,b-d))
                        if j and i in (0,n):
                            faces.append((b,b-1,b-1-d,b-d))
        obj=mesh(name,xyz,faces,name)
        for f in obj.data.polygons:
            if len({v//((m+1)*(n+1)) for v in f.vertices})>1:
                f.use_smooth=False
        edge=obj.modifiers.new('Cut edge','BEVEL')
        edge.width,edge.segments,edge.angle_limit=.004,1,.6
    for i in range(9):
        x=random.uniform(-.41,.57)
        z=random.uniform(.39,.506)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2,radius=.068,location=(x,-z*.632,-z*.775+.11*sin(x*1.4)))
        obj=bpy.context.object
        obj.name=f'Mineral_{i}'
        obj.scale=(random.uniform(.65,1.65),.48,.75)
        for v in obj.data.vertices:
            v.co*=random.uniform(.81,1.14)
        obj.data.materials.append(mats['Mineral'])


def stack():
    def profile(t):
        return Vector((.32*sin(3.7*t),.18*cos(5*t),2.78*t)), .37+.084*cos(6*t)-.09*t
    rows=[profile(i/100-.5) for i in range(101)]
    xyz,faces=[],[]
    for i,(p,r) in enumerate(rows):
        for j in range(48):
            a=pi*j/24
            xyz.append(p+Vector((r*cos(a),r*sin(a),0)))
            if i:
                b=i*48+j
                c=i*48+(j+1)%48
                faces.append((b-48,c-48,c,b))
    mesh('Surface',xyz,faces,'Surface')
    for i in range(9):
        center,r=profile((i-4)/8.8)
        z=center.z
        plane=mesh(f'Plane_{i}',[(x,y,z) for x,y in [(-1.1,-1),(1.1,-1),(1.1,1),(-1.1,1)]],[(0,1,2,3)],'Plane',False)
        plane.modifiers.new('Section','SOLIDIFY').thickness=.009
        ring=[center+Vector((r*cos(a*pi/48),r*sin(a*pi/48),0)) for a in range(97)]
        union(f'Contour_{i}',[(ring,[.022]*97)],'Contour')


def build(name):
    global collection,mats
    bpy.ops.wm.read_factory_settings(use_empty=True)
    random.seed(53)
    scene=bpy.context.scene
    collection=bpy.data.collections.new('ArteryLab | '+name)
    scene.collection.children.link(collection)
    mats={}
    for label,rgb in palette.items():
        mat=bpy.data.materials.new(label)
        mat.use_nodes=True
        mat.diffuse_color=(*rgb,.17 if label=='Plane' else 1)
        bs=mat.node_tree.nodes.get('Principled BSDF')
        bs.inputs['Base Color'].default_value=(*rgb,1)
        bs.inputs['Alpha'].default_value=mat.diffuse_color[3]
        bs.inputs['Roughness'].default_value=.36 if label in ('Left','Right','Cap') else .5
        if label=='Plane':
            mat.surface_render_method='BLENDED'
        else:
            noise=mat.node_tree.nodes.new('ShaderNodeTexNoise')
            noise.inputs['Scale'].default_value=82
            bump=mat.node_tree.nodes.new('ShaderNodeBump')
            bump.inputs['Strength'].default_value=.19
            bump.inputs['Distance'].default_value=.022
            mat.node_tree.links.new(noise.outputs['Fac'],bump.inputs['Height'])
            mat.node_tree.links.new(bump.outputs['Normal'],bs.inputs['Normal'])
            noise.location=(-620,-220)
            bump.location=(-330,-200)
        mats[label]=mat
    {'heart':heart,'coronary':lambda:heart(True),'plaque':plaque,'slices':stack}[name]()
    center=Vector((0,0,.2 if name in ('heart','coronary') else 0))
    def place(obj,loc):
        obj.location=loc
        obj.rotation_euler=(center-obj.location).to_track_quat('-Z','Y').to_euler()
    for loc,power,color in [((-3,-4,6),680,(1,.84,.69)),((3,2,3),810,(.88,1,.95)),((4,-4,0),185,(1,.73,.59))]:
        bpy.ops.object.light_add(type='AREA')
        light=bpy.context.object
        light.data.energy=power
        light.data.size=4
        light.data.color=color
        place(light,loc)
    bpy.ops.object.camera_add()
    scene.camera=bpy.context.object
    place(scene.camera,{'heart':(-2,-8,1.8),'coronary':(2,-8,2),'plaque':(4,-7,5),'slices':(4,-7,4)}[name])
    scene.camera.data.type='ORTHO'
    scene.camera.data.ortho_scale=4.22 if name=='plaque' else 3.99
    scene.render.engine='CYCLES'
    scene.cycles.samples=6
    scene.cycles.use_denoising=True
    scene.render.film_transparent=True
    scene.render.resolution_x=scene.render.resolution_y=768
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='WEBP'
    scene.render.image_settings.quality=92
    scene.render.filepath=str(OUT/(name+'.webp'))
    bpy.ops.wm.save_as_mainfile(filepath=str(ART/('exhibit-'+name+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(name+'.glb')),export_format='GLB',export_apply=True,
        export_texcoords=False,export_animations=False,export_cameras=False,export_lights=False)
    bpy.ops.render.render(write_still=True)

for model in (sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['heart','coronary','plaque','slices']):
    build(model)
