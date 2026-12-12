import bpy
from pathlib import Path
root=Path(__file__).resolve().parents[1]
scene=bpy.context.scene
state=bpy.data.objects['B2_State']
for pixels,name in [(False,'preview.png'),(True,'pixels.png')]:
    mod=state.modifiers[0]
    mod[mod.node_group.interface.items_tree['Pixel Preview'].identifier]=pixels
    state.update_tag()
    scene.render.filepath=str(root/'dist'/name)
    bpy.ops.render.render(write_still=True)
