import bpy
def play():
    area=next(a for a in bpy.context.screen.areas if a.type=='VIEW_3D')
    shading = area.spaces.active.shading
    shading.type = "RENDERED"
    shading.use_scene_lights = shading.use_scene_world = True
    shading.use_scene_lights_render = shading.use_scene_world_render = True
    print("LIGHTS", bpy.context.scene.render.engine, shading.type, flush=True)
    region=next(r for r in area.regions if r.type=='WINDOW')
    with bpy.context.temp_override(area=area,region=region):
        bpy.ops.view3d.game_start()
    bpy.ops.wm.quit_blender()
bpy.app.timers.register(play,first_interval=1)
