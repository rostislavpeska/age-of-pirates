"""Any ship .blend -> ship.pkl: geometry (one bone per vertex), rest bones and every frame of the clips, in Blender space.

    blender -b SHIP.blend --factory-startup -P ship_export.py -- OUT.pkl [--skip TEXT ...] [--clips idle walk]

Reads only; the .blend is never saved. --skip leaves out objects whose name holds the text (sample flags). Needs: one
armature at the origin, every vertex on ONE bone, actions named like the clips. Audit (issue 3352): replaces the
glTF readers of the first ship, which knew one ship's node numbers."""
import pickle, sys
import bpy
import numpy as np

a = sys.argv[sys.argv.index('--') + 1:]
opt = {'--skip': ['flag'], '--clips': ['idle', 'walk']}
out_path, key = a[0], None
for x in a[1:]:
    if x in opt: key = x; opt[x] = []
    else: opt[key].append(x)
arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']; assert len(arms) == 1, [o.name for o in arms]
A = arms[0]; assert np.allclose(A.matrix_world, np.eye(4), atol=1e-5), 'apply the armature transform first'
out = dict(parts=[], bones={b.name: (b.parent.name if b.parent else None, np.array(b.matrix_local)) for b in A.data.bones}, anim={}, fps={}, source=bpy.data.filepath)
for o in sorted((o for o in bpy.data.objects if o.type == 'MESH'), key=lambda o: o.name):
    if any(s.lower() in o.name.lower() for s in opt['--skip']) or not any(m.type == 'ARMATURE' for m in o.modifiers):
        print('left out:', o.name); continue
    assert all(m.type == 'ARMATURE' for m in o.modifiers), (o.name, 'apply the other modifiers first')
    me = o.data; me.calc_loop_triangles(); W = np.array(o.matrix_world); R = np.linalg.inv(W[:3, :3]).T; gn = [g.name for g in o.vertex_groups]; own = []
    for v in me.vertices:
        w = [g for g in v.groups if g.weight > .01]; assert len(w) == 1, (o.name, v.index, 'needs exactly one bone'); own.append(gn[w[0].group])
    own = np.array(own); P = np.array([v.co[:] for v in me.vertices]) @ W[:3, :3].T + W[:3, 3]
    N = np.array([n.vector[:] for n in me.corner_normals]) @ R.T; N /= np.linalg.norm(N, axis=1, keepdims=True)
    L = np.array([l.vertex_index for l in me.loops]); U = np.array([d.uv[:] for d in me.uv_layers.active.data])
    T = np.array([t.loops[:] for t in me.loop_triangles]); mt = np.array([t.material_index for t in me.loop_triangles])
    if np.linalg.det(W[:3, :3]) < 0: T = T[:, [0, 2, 1]]
    for k, s in enumerate(o.material_slots):
        t = T[mt == k]
        if not len(t): continue
        u = t.reshape(-1); kk = np.c_[L[u], np.round(N[u], 4), np.round(U[u], 6)]; _, i, inv = np.unique(kk, axis=0, return_index=True, return_inverse=True); c = u[i]
        out['parts'].append((o.name, s.material.name, P[L[c]], N[c], U[c], own[L[c]], inv.reshape(-1, 3)))
sc = bpy.context.scene; fps = sc.render.fps / sc.render.fps_base; A.animation_data_create()
for n in opt['--clips']:
    act = bpy.data.actions[n]; A.animation_data.action = act
    if act.slots: A.animation_data.action_slot = act.slots[0]
    f0, f1 = act.frame_range; k = max(1, round(f1 - f0)); fr = []
    for f in np.linspace(f0, f1, k + 1): sc.frame_set(int(np.floor(f)), subframe=float(f - np.floor(f))); fr.append({p.name: np.array(p.matrix) for p in A.pose.bones})
    out['anim'][n] = fr; out['fps'][n] = fps * k / (f1 - f0); print(n, k + 1, 'frames,', round((f1 - f0) / fps, 2), 's')
pickle.dump(out, open(out_path, 'wb')); print('EXPORTED', len(out['parts']), 'parts', sum(len(p[6]) for p in out['parts']), 'triangles', sorted({p[1] for p in out['parts']}))
