"""Pictures of the INSTALLED files: open and furled, damaged (pieces pulled apart), and beside the donor for size.

    python ship_preview.py SHIP.json WORK MOD_ROOT BLENDER_EXE [view ...]     (Age of Pirates checkout) -> WORK/preview_<view>.png
views: walk idle broken size back. The clip keys come from WORK; models and textures from MOD_ROOT."""
import os, pickle, sys


def dump():
    sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), 'scripts/tools']; mod, blender, views = sys.argv[3], sys.argv[4], sys.argv[5:] or ['walk', 'idle', 'broken', 'size', 'back']
    import struct, subprocess
    import numpy as np
    from PIL import Image
    import ship_build as b, ship_verify as v
    import ddt_read as R
    from gr2_lint import read_raw
    A = f'{mod}/art/{b.CFG.get("art", "units/" + b.NAME)}'; tex = {}
    for m, p in b.CFG['pages'].items():
        for k in ('BaseColor', 'Normals') + (('Details',) if p.get('details', True) else ()):
            d = open((f'{mod}/art/' + p['shared'] if 'shared' in p else f'{A}/textures/{b.NAME}_{m}') + f'_{k}.ddt', 'rb').read(); o, n = struct.unpack('<II', d[16:24]); w = int(round((n * (1 if p.get('cutout') and k == 'BaseColor' else 2)) ** .5))
            raw = d[o:o + n]
            if p.get('cutout') and k == 'BaseColor':            # DXT5: decode alpha blocks here, colour blocks as DXT1
                q = np.frombuffer(raw, np.uint8).reshape(-1, 16); rgb = np.asarray(R.decode_dxt1(q[:, 8:].tobytes(), w, w))[..., :3].astype(np.uint8)
                a0, a1 = q[:, 0].astype(int), q[:, 1].astype(int); bits = sum(q[:, 2 + i].astype(np.uint64) << np.uint64(8 * i) for i in range(6)); idx = np.stack([(bits >> np.uint64(3 * i)) & np.uint64(7) for i in range(16)], 1).astype(int)
                T = np.stack([a0, a1] + [np.where(a0 > a1, ((7 - i) * a0 + i * a1) // 7, ((5 - i) * a0 + i * a1) // 5 if i < 5 else (0 if i == 5 else 255)) for i in range(1, 7)], 1)
                al = np.take_along_axis(T, idx, 1).reshape(w // 4, w // 4, 4, 4).transpose(0, 2, 1, 3).reshape(w, w); im = np.dstack([rgb, al.astype(np.uint8)])
            else: im = np.asarray(R.decode_dxt1(raw, w, w))[..., :3].astype(np.uint8)
            f = f'{b.WORK}/prev_{m}_{k}.png'; Image.fromarray(im).save(f); tex[m, k] = f
    KEYS = {c: v.keys(c) for c in b.FRAMES}

    def pose(path, clip, ex=0):
        B = b.skeleton(path); W = v.pose(B, KEYS[clip], len(b.FRAMES[clip]) // 3); names = [x['Name'] for x in B]; info = read_raw(path)['render']; off = {}
        for m in info if ex else ():
            for j, n in enumerate(m['bone_names']):
                if '_solid_' in n: off[n] = (m['pos'][m['bone'] == j].mean(0) - [0, 1, 0]) * [1.1, 1.3, .55] * ex
        def shift(i):
            while i >= 0:
                if names[i] in off: return off[names[i]]
                i = B[i]['ParentIndex'][0]
            return np.zeros(3)
        out = []
        for m in info:
            P = m['pos'].copy()
            for j, n in enumerate(m['bone_names']): s = m['bone'] == j if len(m['bone_names']) > 1 else slice(None); P[s] = P[s] @ W[n][:3, :3].T + W[n][:3, 3] + shift(names.index(n))
            out.append((m['mats'][0], P, m['uv'], m['tris']))
        return out
    I, X = f'{A}/{b.NAME}.gr2', f'{A}/{b.NAME}_damaged.gr2'
    donor = [(m['mats'][0], m['pos'], m['uv'], m['tris']) for m in read_raw(os.path.join(b.WORK, b.CFG['donor']['intact']))['render']]
    pickle.dump(dict(walk=pose(I, 'walk'), idle=pose(I, 'idle'), back=pose(I, 'walk'), broken=pose(X, 'walk', .55), donor=donor, tex=tex), open(b.WORK + '/preview.pkl', 'wb'))
    r = subprocess.run([blender, '-b', '--factory-startup', '-P', os.path.abspath(__file__), '--', b.WORK, *views], capture_output=True, text=True); assert r.returncode == 0 and 'Traceback' not in r.stdout + r.stderr, (r.stdout + r.stderr)[-1500:]
    print('pictures:', [f'{b.WORK}/preview_{x}.png' for x in views])


def shoot():
    import bpy, math, mathutils
    import numpy as np
    a = sys.argv[sys.argv.index('--') + 1:]; S = a[0]; D = pickle.load(open(S + '/preview.pkl', 'rb')); tex = D['tex']
    for which in a[1:]:
        bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; mats = {}
        for m in {k[0] for k in tex}:
            M = bpy.data.materials.new(m); M.use_nodes = True; nt = M.node_tree; b = nt.nodes['Principled BSDF']; b.inputs['Roughness'].default_value = .65
            def img(k, data=True):
                t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(tex[m, k]); t.image.colorspace_settings.name = 'Non-Color' if data else 'sRGB'; return t
            t = img('BaseColor', False); col = t.outputs[0]; nt.links.new(t.outputs[1], b.inputs['Alpha'])
            if (m, 'Details') in tex:
                q = nt.nodes.new('ShaderNodeSeparateColor'); x = nt.nodes.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = 'MULTIPLY'; x.inputs[7].default_value = (.02, .1, .75, 1)
                nt.links.new(img('Details').outputs[0], q.inputs[0]); nt.links.new(q.outputs[0], x.inputs[0]); nt.links.new(col, x.inputs[6]); col = x.outputs[2]
            nt.links.new(col, b.inputs['Base Color']); s, c, i, nm = (nt.nodes.new('ShaderNode' + k) for k in ('SeparateColor', 'CombineColor', 'Math', 'NormalMap')); i.operation = 'SUBTRACT'; i.inputs[0].default_value = 1
            for o, q in ((img('Normals').outputs[0], s.inputs[0]), (s.outputs[0], c.inputs[0]), (s.outputs[1], i.inputs[1]), (i.outputs[0], c.inputs[1]), (s.outputs[2], c.inputs[2]), (c.outputs[0], nm.inputs[1]), (nm.outputs[0], b.inputs['Normal'])): nt.links.new(o, q)
            mats[m] = M
        allp = np.concatenate([p for _, p, _, _ in D['walk']]); L = np.ptp(allp, axis=0); wide = max(L[0], np.ptp(np.concatenate([p for _, p, _, _ in D['donor']])[:, 0]))
        def add(meshes, dx=0):
            for mt, P, uv, T in meshes:
                me = bpy.data.meshes.new('x'); Q = np.stack([-P[:, 0], -P[:, 2], P[:, 1]], 1) + [dx, 0, 0]; F = T[:, [0, 2, 1]]; me.from_pydata(Q.tolist(), [], F.tolist())
                u = np.asarray(uv)[F.reshape(-1)].copy(); u[:, 1] = 1 - u[:, 1]; me.uv_layers.new().data.foreach_set('uv', u.reshape(-1)); o = bpy.data.objects.new('x', me); sc.collection.objects.link(o)
                if mt in mats and not dx: me.materials.append(mats[mt])
        add(D['walk' if which == 'size' else which])
        if which == 'size': add(D['donor'], wide * 1.4)
        sc.render.engine = 'BLENDER_EEVEE'; sc.render.resolution_x, sc.render.resolution_y = 1000, 720; sc.view_settings.view_transform = 'Standard'
        w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; n = w.node_tree.nodes['Background'].inputs; n[0].default_value = (.45, .58, .7, 1); n[1].default_value = .8
        l = bpy.data.lights.new('s', 'SUN'); l.energy = 3.2; lo = bpy.data.objects.new('s', l); lo.rotation_euler = (math.radians(48), 0, math.radians(50)); sc.collection.objects.link(lo)
        c = bpy.data.cameras.new('c'); c.lens = 55; co = bpy.data.objects.new('c', c); sc.collection.objects.link(co); sc.camera = co
        az, el, d = {'size': (-90, 40, 2.5), 'back': (55, 30, 1.9), 'broken': (-55, 38, 2.5)}.get(which, (-55, 32, 1.9)); d = float(d * L[2])
        t = mathutils.Vector((float(wide) * .7 if which == 'size' else 0, 0, float(L[1]) * .32)); a1, e = math.radians(az), math.radians(el)
        co.location = t + d * mathutils.Vector((math.cos(e) * math.cos(a1), math.cos(e) * math.sin(a1), math.sin(e))); co.rotation_euler = (t - co.location).to_track_quat('-Z', 'Y').to_euler(); sc.render.filepath = f'{S}/preview_{which}.png'; bpy.ops.render.render(write_still=True)


if __name__ == '__main__': shoot() if '--' in sys.argv else dump()
