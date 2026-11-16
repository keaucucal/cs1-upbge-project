"""Slightly darker lighting for an already opened Campus v5 scene.
Blender Text Editor: Open this file, then Run Script.
No model import, geometry edits, renderer/device/sample changes, or auto-save.
Run repeatedly safely: absolute upper limits prevent cumulative dimming.
"""
import bpy
import json

# Requested softer night lighting. Preserve any existing darker values.
EXPOSURE_LIMIT = 0.3
WORLD_STRENGTH_LIMIT = 0.4
MOON_ENERGY_LIMIT = 0.6


def main():
    scene = bpy.context.scene
    is_v5 = str(scene.get('campus_realistic_version', '')).startswith('5.')
    is_v5 = is_v5 or any(o.name.startswith('V5_Middle_Return_Walkway') for o in scene.objects)
    if not is_v5:
        raise RuntimeError('請先開啟你的 v5 場景，再執行這支調暗腳本。')

    world = scene.world
    backgrounds = []
    if world and world.use_nodes and world.node_tree:
        backgrounds = [n for n in world.node_tree.nodes if n.bl_idname == 'ShaderNodeBackground']
    moons = [o for o in scene.objects if o.type == 'LIGHT'
             and o.data.type == 'SUN' and 'Moon' in o.name]
    snapshot = {
        'exposure': scene.view_settings.exposure,
        'world_strengths': {n.name: n.inputs[1].default_value for n in backgrounds},
        'moon_energies': {o.name: o.data.energy for o in moons},
    }
    if 'campus_v5_before_dimming' not in scene:
        scene['campus_v5_before_dimming'] = json.dumps(snapshot)

    scene.view_settings.exposure = min(scene.view_settings.exposure, EXPOSURE_LIMIT)
    if backgrounds:
        if world.users > 1:
            world = world.copy()
            scene.world = world
            backgrounds = [n for n in world.node_tree.nodes if n.bl_idname == 'ShaderNodeBackground']
        for node in backgrounds:
            strength = node.inputs[1]
            if not strength.is_linked:
                strength.default_value = min(strength.default_value, WORLD_STRENGTH_LIMIT)
    for obj in moons:
        if obj.data.users > 1:
            obj.data = obj.data.copy()
        obj.data.energy = min(obj.data.energy, MOON_ENERGY_LIMIT)

    scene['campus_v5_dimmer_applied'] = True
    print('v5 調暗完成：曝光上限 +0.3、環境光上限 0.4、月光上限 0.6。')
    print('已保留原本更暗的數值；GPU、取樣、室內燈功率、幾何與攝影機均未更動。')
    print('請重新預覽或按 F12，滿意後按 Ctrl+S 儲存你的 .blend。')


if __name__ == '__main__':
    main()
