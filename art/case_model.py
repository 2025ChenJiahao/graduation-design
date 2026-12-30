"""Convert an existing CTA-derived research mesh to a GLB; no inference or geometry fabrication."""
import bpy, sys, json
from pathlib import Path
source, destination = map(Path, sys.argv[sys.argv.index('--')+1:])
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

