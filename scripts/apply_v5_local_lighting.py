"""Campus v5: faint moonlight, practical lights as the main illumination.
Open the existing v5 .blend, then run this file in Blender's Text Editor.
Absolute settings make repeated execution safe. No geometry or GPU changes.
Not runtime-tested in Blender.
"""
import bpy
import json

EXPOSURE = 0.7
WORLD_STRENGTH = 0.15
MOON_POWER = 0.18
# Blender light energy. Keep local lighting dominant over broad fill lights.
POWER_BY_NAME = (
    ('Interior', 250.0),
    ('Street', 850.0),
    ('Garage', 260.0),
    ('Stair', 100.0),
    ('EXIT', 5.0),
    ('Fire_Cabinet', 10.0),
    ('Courtyard_Fill', 45.0),
    ('Middle_Return', 100.0),
    ('Middle_Entry', 100.0),
    ('Lower_Fill', 40.0),
    ('V3_Entry', 180.0),
)


def main():
    scene = bpy.context.scene
    if not (str(scene.get('campus_realistic_version', '')).startswith('5.')
            or any(o.name.startswith('V5_Middle_Return_Walkway') for o in scene.objects)):
        raise RuntimeError('請先開啟 v5 場景，再執行此腳本。')

    snapshot = {'exposure': scene.view_settings.exposure, 'lights': {}}
    for obj in scene.objects:
        if obj.type == 'LIGHT':
            snapshot['lights'][obj.name] = obj.data.energy
    world = scene.world
    if world and world.use_nodes and world.node_tree:
        snapshot['world_strengths'] = {
            n.name: n.inputs[1].default_value
            for n in world.node_tree.nodes if n.bl_idname == 'ShaderNodeBackground'
        }
    if 'campus_v5_before_local_lighting' not in scene:
        scene['campus_v5_before_local_lighting'] = json.dumps(snapshot)

    scene.view_settings.exposure = EXPOSURE
    if world and world.use_nodes and world.node_tree:
        if world.users > 1:
            world = world.copy()
            scene.world = world
        for node in world.node_tree.nodes:
            if node.bl_idname == 'ShaderNodeBackground' and not node.inputs[1].is_linked:
                node.inputs[1].default_value = WORLD_STRENGTH

    changed = []
    for obj in scene.objects:
        if obj.type != 'LIGHT':
            continue
        energy = None
        if obj.data.type == 'SUN' and 'Moon' in obj.name:
            energy = MOON_POWER
        elif obj.data.type != 'SUN':
            for token, power in POWER_BY_NAME:
                if token in obj.name:
                    energy = power
                    break
        if energy is None:
            continue
        if obj.data.users > 1:
            obj.data = obj.data.copy()
        obj.data.energy = energy
        changed.append(obj.name)

    scene['campus_v5_lighting_preset'] = 'practical_lights_main_v1'
    print('照明已改為：路燈與日光燈為主，月光為輔。更新燈光數：', len(changed))
    print('曝光 +0.7；環境光 0.15；月光 0.18。請預覽後按 Ctrl+S 儲存。')
    print('模型、攝影機、GPU、取樣、霧與各物件顯示狀態均未更動。')
    print('請勿接著執行舊版調暗或 setup 腳本，以免覆蓋本次設定。')


if __name__ == '__main__':
    main()
