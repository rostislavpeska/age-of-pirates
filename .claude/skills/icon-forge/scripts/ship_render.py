"""Render a ship in the fixed position of the vanilla AoE3 DE ship portraits (owner 2026-12-24). Runs inside Blender.

    blender -b SHIP.blend --python .claude/skills/icon-forge/scripts/ship_render.py -- OUT_DIR [--bow=-y] [--az 38]
        [--el 42] [--fill 1.0] [--frame-height 0.62] [--shift X,Y] [--hide FLAG] [--pc-group "PLAYER COLOUR"] [--action walk] [--frame N]

Vanilla position, read from 18 portraits: camera high above the ship (about 42 degrees), bow to the lower right, long
lens, light from the upper right, shadow on the water to the left. Tall masts may leave the picture; the hull may not.
Writes 1024 px RGBA files: ship.png (transparent background), shadow.png (black, alpha = shadow on the water) and, when
the file has the player-colour node (an RGB node in the group, or in a material under that name), ship_pc.png (player colour white) and pc_mask.png. The .blend is not saved.
"""
import argparse
import math
import os
import sys

import bpy
import mathutils
import numpy as np

p = argparse.ArgumentParser()
p.add_argument('out')
p.add_argument('--bow', default='-y', choices=['x', '-x', 'y', '-y'])
p.add_argument('--az', type=float, default=38, help='degrees between the bow and the camera')
p.add_argument('--el', type=float, default=42)
p.add_argument('--fill', type=float, default=1.0, help='zoom; 1 = the framed part fills 92%% of the picture')
p.add_argument('--frame-height', type=float, default=.62, help='share of the ship height (from the keel) that must fit')
p.add_argument('--shift', default='-0.03,0.01', help='move the ship in the picture, share of its width')
p.add_argument('--hide', default='FLAG', help='hide objects whose name contains this')
p.add_argument('--pc-group', default='PLAYER COLOUR')
p.add_argument('--action', help='play this clip on every armature first, e.g. walk = sails open')
p.add_argument('--frame', type=int)
p.add_argument('--size', type=int, default=1024)
a = p.parse_args(sys.argv[sys.argv.index('--') + 1:])
os.makedirs(a.out, exist_ok=True)
sc = bpy.context.scene
if a.action:
    act = bpy.data.actions[a.action]
    for o in sc.objects:
        if o.type == 'ARMATURE':
            o.animation_data_create()
            o.animation_data.action, o.animation_data.action_slot = act, act.slots[0]
    a.frame = int(act.frame_range[0]) if a.frame is None else a.frame
if a.frame is not None:
    sc.frame_set(a.frame)
for o in sc.objects:
    if o.type in ('LIGHT', 'CAMERA') or (a.hide and a.hide.lower() in o.name.lower()):
        o.hide_render = True
dg = bpy.context.evaluated_depsgraph_get()
pts = []
for o in sc.objects:
    if o.type != 'MESH' or o.hide_render:
        continue
    e = o.evaluated_get(dg)
    me = e.to_mesh()
    v = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', v)
    M = np.array(e.matrix_world)
    pts.append(v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3])
    e.to_mesh_clear()
P = np.concatenate(pts)
z0, z1 = P[:, 2].min(), P[:, 2].max()

bow = {'x': 0, 'y': 90, '-x': 180, '-y': 270}[a.bow]
az, el = math.radians(bow - a.az), math.radians(a.el)
d = mathutils.Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
q = d.to_track_quat('Z', 'Y')
R = np.array(q.to_matrix())
F = P[P[:, 2] <= z0 + (z1 - z0) * a.frame_height] @ R
lo, hi = F.min(0), F.max(0)
span = max(hi[0] - lo[0], hi[1] - lo[1]) / .92 / a.fill
sx, sy = (float(v) * span for v in a.shift.split(','))
c = R @ np.array([(lo[0] + hi[0]) / 2 - sx, (lo[1] + hi[1]) / 2 - sy, (lo[2] + hi[2]) / 2])
cam = bpy.data.cameras.new('ship portrait')
cam.lens, cam.sensor_width = 120, 36                       # long lens: almost parallel, as vanilla
dist = span * cam.lens / cam.sensor_width
cam.clip_end = dist * 4
co = bpy.data.objects.new('ship portrait', cam)
sc.collection.objects.link(co)
co.location, co.rotation_euler, sc.camera = mathutils.Vector(c) + d * dist, q.to_euler(), co

right, up = mathutils.Vector(R[:, 0]), mathutils.Vector((0, 0, 1))
sun_dir = (right * .75 + up * 1.0 + mathutils.Vector((d.x, d.y, 0)).normalized() * .45).normalized()
for energy, colour, v, ang in ((4.2, (1, .95, .86), sun_dir, 3),
                               (1.1, (.62, .78, 1), (-right * .8 + up * .5 + d * .4).normalized(), 40)):
    L = bpy.data.lights.new('sun', 'SUN')
    L.energy, L.color, L.angle = energy, colour, math.radians(ang)
    lo_ = bpy.data.objects.new('sun', L)
    lo_.rotation_euler = v.to_track_quat('Z', 'Y').to_euler()
    sc.collection.objects.link(lo_)
    if ang > 10:
        L.use_shadow = False
w = bpy.data.worlds.new('w')
w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (.55, .66, .78, 1)
w.node_tree.nodes['Background'].inputs[1].default_value = .55
sc.world = w
sc.render.engine = 'CYCLES'
sc.cycles.samples, sc.cycles.use_denoising = 64, True
sc.render.film_transparent = True
sc.render.resolution_x = sc.render.resolution_y = a.size
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format, sc.render.image_settings.color_mode = 'PNG', 'RGBA'
sc.view_settings.view_transform = 'Standard'
sc.view_settings.look, sc.view_settings.exposure = 'None', 0


def shot(name):
    sc.render.filepath = os.path.join(os.path.abspath(a.out), name)
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(sc.render.filepath, check_existing=False)
    im.colorspace_settings.name = 'Non-Color'
    im.alpha_mode = 'CHANNEL_PACKED'
    v = np.empty(a.size * a.size * 4, np.float32)
    im.pixels.foreach_get(v)
    return v.reshape(a.size, a.size, 4)


def save(name, rgba):
    im = bpy.data.images.new(name, a.size, a.size, alpha=True)
    im.colorspace_settings.name = 'Non-Color'
    im.alpha_mode = 'CHANNEL_PACKED'
    im.pixels.foreach_set(rgba.astype(np.float32).ravel())
    im.filepath_raw, im.file_format = os.path.join(os.path.abspath(a.out), name), 'PNG'
    im.save()


shot('ship.png')
g = bpy.data.node_groups.get(a.pc_group)
rgb = [n for n in g.nodes if n.type == 'RGB'] if g else []
rgb += [n for m in bpy.data.materials if m.node_tree for n in m.node_tree.nodes if n.type == 'RGB' and n.name == a.pc_group]


def colour(v):
    for n in rgb:
        n.outputs[0].default_value = v


if rgb:
    colour((1, 1, 1, 1))
    white = shot('ship_pc.png')
    colour((0, 0, 0, 1))
    black = shot('_black.png')
    os.remove(os.path.join(a.out, '_black.png'))
    diff = (white - black)[..., :3].max(-1)
    m = np.clip((diff / np.maximum(white[..., :3].max(-1), .04) - .25) / .4, 0, 1) * white[..., 3]
    save('pc_mask.png', np.dstack([m, m, m, np.ones_like(m)]))
    print('player colour covers %.1f%% of the ship' % (100 * m.sum() / max(white[..., 3].sum(), 1)))
s = span * 4
me = bpy.data.meshes.new('water')
me.from_pydata([(c[0] + x * s, c[1] + y * s, z0) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [], [(0, 1, 2, 3)])
wo = bpy.data.objects.new('water', me)
wo.is_shadow_catcher = True
sc.collection.objects.link(wo)
for o in sc.objects:
    if o.type == 'MESH' and o is not wo:
        o.visible_camera = False
sh = shot('shadow.png')
save('shadow.png', np.dstack([np.zeros_like(sh[..., :3]), sh[..., 3]]))
print('ship_render done', a.out)
