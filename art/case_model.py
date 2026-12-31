"""Convert an existing CTA-derived research mesh to a GLB; no inference or geometry fabrication."""
import bpy, sys, json
from pathlib import Path
source, destination, *render_path = map(Path, sys.argv[sys.argv.index('--')+1:])
data=json.loads(source.read_text(encoding='utf-8'))
p=data['points']; f=data['faces']
verts=list(zip(p[::3],p[1::3],p[2::3]))
faces=list(zip(f[::3],f[1::3],f[2::3]))
if not verts or not faces: raise ValueError('Empty CTA surface')
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete()
mesh=bpy.data.meshes.new('CTA-derived research surface')
mesh.from_pydata(verts,[],faces);mesh.update();mesh.validate()
obj=bpy.data.objects.new('CTA research mesh (unvalidated)',mesh);bpy.context.collection.objects.link(obj)
# Input is in LPS millimeters; Blender scene unit scale converts only units, not topology.
obj.scale=(.001,.001,.001)
for i in mesh.polygons:i.use_smooth=True
m=bpy.data.materials.new('Research surface');m.use_nodes=True
shader=m.node_tree.nodes.get('Principled BSDF');shader.inputs['Base Color'].default_value=(.46,.65,.53,1);shader.inputs['Roughness'].default_value=.47
obj.data.materials.append(m)
bpy.ops.export_scene.gltf(filepath=str(destination),export_format='GLB',export_cameras=False,export_lights=False,export_texcoords=False)


# Export exact input triangles first. A separate physically lit poster is purely a presentation
# of the same mesh, with no added anatomy and no change in geometry or GLB transforms.
if render_path:
    from mathutils import Vector
    pts=[obj.matrix_world@Vector(co) for co in obj.bound_box]
    center=sum(pts,Vector())/len(pts)
    span=max((p-center).length for p in pts)*2
    span=max(span,.001)
    def aim(o):o.rotation_euler=(center-o.location).to_track_quat('-Z','Y').to_euler()
    def area(name,direction,power,size,color):
        d=bpy.data.lights.new(name,'AREA');d.energy=power*span*span;d.shape='DISK';d.size=size*span;d.color=color
        o=bpy.data.objects.new(name,d);bpy.context.collection.objects.link(o)
        o.location=center+Vector(direction)*span;aim(o)
    cam_d=bpy.data.cameras.new('Research still');cam=bpy.data.objects.new(cam_d.name,cam_d);bpy.context.collection.objects.link(cam)
    cam.location=center+Vector((1.2,-2.4,1.1))*span;aim(cam);cam_d.type='ORTHO';cam_d.ortho_scale=span*1.23
    cam_d.clip_start=span*.005;cam_d.clip_end=span*30
    area('Diffuse white key',(-1.8,-2.0,2.5),290,2.2,(1,.97,.92))
    area('Neutral fill',(2,-1.4,.8),145,2.0,(.94,.98,1))
    area('Side rim',(0,2.2,2),240,1.7,(.96,1,.98))
    scene=bpy.context.scene;scene.camera=cam;scene.world.color=(.26,.26,.26)
    scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=24;scene.cycles.use_denoising=True
    scene.render.resolution_x=640;scene.render.resolution_y=640;scene.render.resolution_percentage=100
    scene.render.film_transparent=True;scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA'
    scene.view_settings.view_transform='AgX';scene.render.filepath=str(render_path[0])
    bpy.ops.render.render(write_still=True)
