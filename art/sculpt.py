"""Build the illustrated ArteryLab heart in a Blender factory-startup process."""
import bpy
import math
import random
from mathutils import Vector
from pathlib import Path

root = Path(__file__).resolve().parents[1]
scene = bpy.context.scene
print(scene.name, scene.camera, list(bpy.context.selected_objects))
if bpy.data.filepath:
    raise RuntimeError("Use --factory-startup with an empty session")
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()
random.seed(72)
pi = math.pi
sin, cos = math.sin, math.cos
layers = {}

def layer(name, rgba):
    material = bpy.data.materials.new(name)
    material.diffuse_color = rgba
    layers[name] = material

layer('Ventricle', (.055,.23,.32,1))
layer('Atrium', (.06,.36,.44,1))
layer('Artery', (1,.32,.08,1))
layer('Vein', (.19,.71,.81,1))
layer('Thread', (.32,.96,1,1))

def link(name, data, material):
    item = bpy.data.objects.new(name,data)
    scene.collection.objects.link(item)
    data.materials.append(layers[material])
    return item

def tubing(name, points, radius, material, caps=False):
    data = bpy.data.curves.new(name, 'CURVE')
    data.dimensions = '3D'
    data.resolution_u = 6 if material != 'Thread' else 3
    data.bevel_depth = radius
    data.bevel_resolution = 5 if radius > .15 else (3 if radius > .016 else 1)
    data.use_fill_caps = caps
    spline = data.splines.new('BEZIER')
    spline.bezier_points.add(len(points)-1)
    for knot, values in zip(spline.bezier_points, points):
        knot.co = values[:3]
        knot.radius = values[3] if len(values)>3 else 1
        knot.handle_left_type = knot.handle_right_type = 'AUTO'
    item = link(name,data,material)
    if not caps:
        shell = item.modifiers.new("Rim", "SOLIDIFY")
        shell.thickness = .022
        shell.offset = -1
    return item

def envelope(level, angle, lift=0):
    level = min(.999,max(.001,level))
    lat = level*pi
    width = sin(lat)**.82 * (1.24-.54*level)
    groove = angle - .11 - .30*sin(level*5)
    crest = .043*sin(3*angle-lat*1.2)+.02*cos(5*angle+lat)+.018*cos(10*angle+3*lat)
    fold = .064*math.exp(-((level-.343-.046*sin(angle))/.033)**2)
    width *= 1+crest-fold-.092*math.exp(-((groove-.08)/.14)**2)
    width += lift
    return (.53*level**2-.17*cos(lat)-.12 + width*sin(angle),
            -.06*sin(lat)-width*.895*cos(angle),
            1.19*cos(lat)-.25 - .24*sin(angle)*sin(lat)+.043*cos(3*angle)*sin(lat))

def body():
    coords,faces=[],[]
    rows,columns = 108,160
    for row in range(rows+1):
        for col in range(columns):
            coords.append(envelope(row/rows,col*2*pi/columns-pi))
            if row:
                pos = row*columns+col
                right = row*columns+(col+1)%columns
                faces.append((pos,right,right-columns,pos-columns))
    mesh = bpy.data.meshes.new("Myocardium")
    mesh.from_pydata(coords,[],faces)
    mesh.update()
    for polygon in mesh.polygons:
        polygon.use_smooth=True
    link('Myocardium',mesh,'Ventricle')

body()
tubing("Aortic arch",[(-.22,.03,.48,1.18),(-.28,-.15,.95),(-.19,-.08,1.36),(.14,.16,1.48),(.38,.38,1.23),(.33,.59,.15,.8)],.244,'Atrium')
tubing("Brachiocephalic",[(-.19,-.09,1.36),(-.39,-.08,1.58),(-.48,-.04,1.82,1.06)],.112,'Atrium')
tubing("Carotid",[(.024,.083,1.43),(.002,.048,1.68),(-.014,.09,1.90)],.085,'Atrium')
tubing("Subclavian",[(.192,.21,1.42),(.252,.204,1.67),(.35,.22,1.84)],.091,'Atrium')
tubing("Vena cava",[(-.52,.14,.08,1.16),(-.73,.15,.52),(-.72,.15,1.12),(-.75,.11,1.43)],.20,'Atrium')
tubing("Pulmonary trunk",[(-.21,-.47,.25,1.4),(-.09,-.47,.67,1.15),(.16,-.32,.95),(.55,-.24,1.03),(.99,-.09,1.08,.76)],.233,'Atrium')
tubing("RPA",[(.2,-.18,.94),(.08,.35,.97),(-1.09,.47,.91,.8)],.15,'Atrium')
tubing("LPV",[(.25,.34,.45),(.65,.05,.63),(.96,-.07,.72)],.13,'Atrium')
tubing("RPV",[(-.42,.12,.54),(-.77,-.09,.51),(-1.10,.00,.55,.82)],.14,'Atrium')
tubing("Auricle",[(-.53,-.03,.43,1.08),(-.69,-.14,.57,1.2),(-.56,-.48,.56,.9),(-.29,-.59,.46,.18)],.236,'Ventricle',True)
tubing("Left appendage",[(.52,.02,.31,1.23),(.51,-.33,.55),(.39,-.56,.52,.10)],.197,'Ventricle',True)

def branch(name, track, radius, material, count, depth=0):
    route = []
    for idx,(level,angle) in enumerate(track):
        taper = 1-.93*(idx/(len(track)-1))**1.7
        route.append((*envelope(level,angle,radius*.63*taper+.008),taper))
    tubing(name,route,radius,material,True)
    for index in range(count):
        offset = round((index+1)*(len(track)-2)/(count+1))
        level,angle = track[offset]
        sign = (-1 if index%2 else 1)
        spread = sign*random.uniform(.28,.84)
        step = random.uniform(.072,.18) if depth else random.uniform(.16,.32)
        if name.startswith("Ring"):
            spread = random.uniform(-.37,.18)
            step = random.uniform(.24,.46)
        child = []
        for pos in range(10):
            fraction=pos/9
            lat = level+fraction*min(.966-level,step)
            polar=angle+spread*(.55*fraction+.45*sin(fraction*1.8))+.04*sin(fraction*8)
            child.append((lat,polar))
        branch('Ramification',child,radius*random.uniform(.34,.6),material,2 if depth==0 else 0,depth+1)

branch('Anterior',[(.21+.73*part/34,.18+.30*sin((.21+.73*part/34)*5)+.034*sin(part*.53)) for part in range(35)],.045,'Artery',9)
branch('Ring L',[(.287+.055*part/30+.04*sin(part*.25),.47+2.45*part/30) for part in range(31)],.042,'Artery',7)
branch('Ring R',[(.23+.17*part/30-.022*sin(part*.28),-.25-2.9*part/30) for part in range(31)],.044,'Artery',9)
branch('Companion',[(.28+.57*part/26,.061+.3*sin((.28+.57*part/26)*5)) for part in range(27)],.018,'Vein',6)
for index in range(18):
    angle = (index+.5)*2*pi/18-pi
    track = [(.286+.55*part/24, angle+.3*sin(part*.17+index)+.04*cos(part*.64)) for part in range(25)]
    branch('Venules',track,.009,'Thread',4,1)
for index in range(42):
    angle = index*pi/21-pi
    tubing('Fibres',[(*envelope(.095+.88*part/29,angle+.83*part/29,.003),.7) for part in range(30)],.002,'Thread',True)

camera = bpy.data.cameras.new('Study')
view = bpy.data.objects.new('Study', camera)
scene.collection.objects.link(view)
scene.camera = view
view.location = (1.5,-8,1.96)
view.rotation_euler = (Vector((0,0,.20))-view.location).to_track_quat('-Z','Y').to_euler()
camera.lens = 46
scene.render.resolution_x=1080
scene.render.resolution_y=1080
scene.render.resolution_percentage=100
scene.render.engine='BLENDER_WORKBENCH'
scene.display.shading.color_type='MATERIAL'
scene.display.shading.show_cavity=True
scene.display.shading.cavity_type='BOTH'
scene.render.filepath=str(root/'.runtime'/'blender-camera.png')
scene.render.film_transparent=True
scene.render.image_settings.file_format='PNG'
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(root/'art'/'heart.blend'),compress=True)
for material in layers.values():
    bpy.ops.object.select_all(action='DESELECT')
    group = [item for item in scene.objects if item.active_material == material]
    for item in group:
        item.select_set(True)
    bpy.context.view_layer.objects.active=group[0]
    bpy.ops.object.convert(target='MESH')
    bpy.ops.object.join()
    bpy.context.object.name=material.name
    bpy.ops.object.shade_smooth()
out=root/'web'/'public'
out.mkdir(exist_ok=True)
bpy.ops.export_scene.gltf(filepath=str(out/'artery.glb'),export_format='GLB',export_cameras=False,export_texcoords=False,export_animations=False)
bpy.ops.render.render(write_still=True)
