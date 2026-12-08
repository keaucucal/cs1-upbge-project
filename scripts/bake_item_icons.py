"""Bake transparent studio RGBA icons from the 3D pickup meshes into game_ui/icons/."""
import math
from pathlib import Path
import bmesh
import bpy
from mathutils import Euler, Vector

ROOT = Path(__file__).resolve().parents[1]
ICONS_DIR = ROOT / 'game_ui' / 'icons'

ICON_ROTATIONS_DEG = {
    'key': (35.0, -20.0, 45.0),
    'crowbar': (25.0, -35.0, 50.0),
    'fuse': (30.0, -25.0, 40.0),
    'usb': (35.0, -28.0, 42.0),
    'cash': (38.0, -24.0, 32.0),
}


def bake_all():
    ICONS_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene

    # Hide all existing objects from render so only one isolated studio item is rendered at a time
    for obj in scene.objects:
        obj.hide_render = True

    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = 128
    scene.render.resolution_y = 128
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.eevee.taa_render_samples = 16
    if scene.world and scene.world.use_nodes:
        bg = next((n for n in scene.world.node_tree.nodes if n.type == 'BACKGROUND'), None)
        if bg is not None:
            bg.inputs[0].default_value = (0.35, 0.38, 0.42, 1.0)
            bg.inputs[1].default_value = 0.8

    cam_data = bpy.data.cameras.new('IconStudioCam')
    cam_data.type = 'ORTHO'
    cam_data.ortho_scale = 1.35
    cam = bpy.data.objects.new('IconStudioCam', cam_data)
    scene.collection.objects.link(cam)
    cam.location = (0.0, -2.5, 0.0)
    cam.rotation_euler = (math.pi / 2, 0.0, 0.0)
    scene.camera = cam

    key_light_data = bpy.data.lights.new('IconKeyLight', type='AREA')
    key_light_data.energy = 120.0
    key_light_data.size = 2.0
    key_light = bpy.data.objects.new('IconKeyLight', key_light_data)
    scene.collection.objects.link(key_light)
    key_light.location = (1.6, -2.2, 1.8)
    key_light.rotation_euler = (Vector((0, 0, 0)) - key_light.location).to_track_quat('-Z', 'Y').to_euler()

    rim_light_data = bpy.data.lights.new('IconRimLight', type='AREA')
    rim_light_data.energy = 65.0
    rim_light_data.color = (0.78, 0.88, 1.0)
    rim_light_data.size = 2.2
    rim_light = bpy.data.objects.new('IconRimLight', rim_light_data)
    scene.collection.objects.link(rim_light)
    rim_light.location = (-1.6, -1.8, -1.2)
    rim_light.rotation_euler = (Vector((0, 0, 0)) - rim_light.location).to_track_quat('-Z', 'Y').to_euler()

    pickups = {}
    for obj in scene.objects:
        if obj.type == 'MESH' and 'escape_pickup' in obj.game.properties and 'escape_hitbox' not in obj.game.properties:
            item_id = obj.game.properties['escape_pickup'].value
            pickups.setdefault(item_id, []).append(obj)

    for item_id, parts in pickups.items():
        bm = bmesh.new()
        mats = []
        mat_idx = {}
        temp_meshes = []
        for src in parts:
            if not src.data or len(src.data.polygons) == 0:
                continue
            me_copy = src.data.copy()
            temp_meshes.append(me_copy)
            me_copy.transform(src.matrix_world)
            for poly in me_copy.polygons:
                idx = poly.material_index
                mat = me_copy.materials[idx] if idx < len(me_copy.materials) else None
                if mat not in mat_idx:
                    mat_idx[mat] = len(mats)
                    mats.append(mat)
                poly.material_index = mat_idx[mat]
            bm.from_mesh(me_copy)
        if temp_meshes:
            bpy.data.batch_remove(temp_meshes)

        coords = [v.co for v in bm.verts]
        center = Vector((
            (min(c.x for c in coords) + max(c.x for c in coords)) * 0.5,
            (min(c.y for c in coords) + max(c.y for c in coords)) * 0.5,
            (min(c.z for c in coords) + max(c.z for c in coords)) * 0.5,
        ))
        for v in bm.verts:
            v.co -= center

        rot = Euler(tuple(math.radians(a) for a in ICON_ROTATIONS_DEG.get(item_id, (30.0, -25.0, 45.0)))).to_matrix().to_4x4()
        bmesh.ops.transform(bm, matrix=rot, verts=bm.verts)

        coords = [v.co for v in bm.verts]
        span = max(
            max(c.x for c in coords) - min(c.x for c in coords),
            max(c.y for c in coords) - min(c.y for c in coords),
            max(c.z for c in coords) - min(c.z for c in coords),
            1e-4,
        )
        scale_factor = 1.05 / span
        for v in bm.verts:
            v.co *= scale_factor

        # Re-center in camera X/Z plane after rotation
        coords = [v.co for v in bm.verts]
        recenter = Vector((
            (min(c.x for c in coords) + max(c.x for c in coords)) * 0.5,
            (min(c.y for c in coords) + max(c.y for c in coords)) * 0.5,
            (min(c.z for c in coords) + max(c.z for c in coords)) * 0.5,
        ))
        for v in bm.verts:
            v.co -= recenter

        mesh = bpy.data.meshes.new(f'IconMesh_{item_id}')
        bm.normal_update()
        bm.to_mesh(mesh)
        bm.free()
        for mat in mats:
            mesh.materials.append(mat)
        icon_obj = bpy.data.objects.new(f'IconObj_{item_id}', mesh)
        scene.collection.objects.link(icon_obj)
        icon_obj.hide_render = False

        out_path = ICONS_DIR / f'{item_id}.png'
        scene.render.filepath = str(out_path)
        bpy.ops.render.render(write_still=True)
        print('BAKED_ICON', item_id, str(out_path), flush=True)

        bpy.data.objects.remove(icon_obj, do_unlink=True)
        bpy.data.meshes.remove(mesh)


if __name__ == '__main__':
    bake_all()
