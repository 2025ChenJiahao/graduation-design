"""Export a lighter cinematic teaching model; keep authored atlas and patient geometry unchanged."""
from pathlib import Path
import bpy
ROOT=Path(__file__).resolve().parents[1]
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'art/atlas-studio-heart.blend'))
ratios={'Wall':.40,'Fibres':.26,'Left':.55,'Right':.55}
for obj in bpy.context.scene.objects:
    if obj.type!='MESH': continue
    key=obj.name.split('_')[0]
    if key in ratios:
        m=obj.modifiers.new('Realtime tour geometry','DECIMATE')
        m.ratio=ratios[key]
bpy.ops.export_scene.gltf(filepath=str(ROOT/'web/public/exhibit/atlas-motion-heart.glb'),export_format='GLB',export_apply=True,export_texcoords=False,export_animations=False,export_cameras=False,export_lights=False)
