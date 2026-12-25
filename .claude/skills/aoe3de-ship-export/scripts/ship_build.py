"""ship.pkl + a vanilla donor ship -> intact model, damaged model and clips for Age of Empires III DE.

    python .claude/skills/aoe3de-ship-export/scripts/ship_build.py SHIP.json WORK        (from the Age of Pirates checkout)

SHIP.json: see ../references/config.md. WORK/ship.pkl comes from ship_export.py; WORK/ receives the results.
The donor gives the skeleton, the gun muzzles and the Havok break-up; every triangle is ours. All new bones have an
identity rest rotation, so a clip key is the plain movement and one clip pair fits both models."""
import json, os, pickle, re, struct, subprocess, sys, zlib
import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

sys.path[:0] = ['scripts/havok']
import multimaterial_gr2 as MM
from gr2_dump import refs
from gr2_lint import read_raw
from gr2_read import Gr2

CFG, WORK = json.load(open(sys.argv[1], encoding='utf-8')), sys.argv[2]
NAME, SCALE, LIFT, DONOR = CFG['name'], CFG['scale'], CFG['lift'], CFG['donor']
D = pickle.load(open(f'{WORK}/ship.pkl', 'rb')); B = D['bones']; ROOT = next(b for b, (p, _) in B.items() if p is None)
C = np.array([[-1, 0, 0], [0, 0, 1], [0, -1, 0]], float)        # Blender (bow -y, up z) -> engine (bow +z, up y); a mirror, so triangles turn round
E = lambda p: np.asarray(p, float) @ C.T * SCALE + [0, LIFT, 0]
ename = lambda n: 'bone_' + re.sub(r'^bone_', '', n.lower())
src = {ename(n): n for n in B}
head = lambda n: E(B[src[n.lower()]][1][:3, 3])
FRAMES = D['anim']; SAMPLE = [F for fr in FRAMES.values() for F in fr[::5]]
move4 = lambda F, b: F[b] @ np.linalg.inv(B[b][1])


def components(P, F):
    k = np.unique(np.round(P, 4), axis=0, return_inverse=True)[1].reshape(-1); par = np.arange(k.max() + 1)
    def f(a):
        while par[a] != a: par[a] = par[par[a]]; a = par[a]
        return a
    for t in k[F]: a = f(t[0]); par[f(t[1])] = a; par[f(t[2])] = a
    return np.array([f(x) for x in k[F[:, 0]]])


def one_bone_per_face(name, P, N, uv, bn, F):
    """A game mesh piece hangs on one bone. A face between two bones goes to the bone that moves all its corners right
    (cloth rows: no error); if none does, its whole rope becomes a stretch bone: a diagonal scale from its fixed end."""
    mixed = (bn[F] != bn[F[:, :1]]).any(1)
    if not mixed.any(): return P, N, uv, bn, F
    bn = bn.astype(object); lab = components(P, F); ropes = set(); new = {}
    X = {b: np.stack([move4(S, b) for S in SAMPLE]) for b in set(bn)}
    at = lambda b, p: X[b][:, :3, :3] @ p + X[b][:, :3, 3]
    for i in np.flatnonzero(mixed):
        err = {b: max(np.abs(at(b, P[v]) - at(bn[v], P[v])).max() for v in F[i]) for b in sorted(set(bn[F[i]]))}; b = min(err, key=err.get)
        if err[b] < 2e-3: new[i] = b
        else: ropes.add(lab[i])
    for l in ropes:
        faces = np.flatnonzero(lab == l); vs = np.unique(F[faces]); ends = sorted(set(bn[vs]), key=lambda b: b != ROOT); assert len(ends) == 2, (name, ends)
        r = f'{ename(name)}_{len(ROPES):02d}'; ROPES[r] = (ends[0], ends[1], P[vs][bn[vs] == ends[0]].mean(0), P[vs][bn[vs] == ends[1]].mean(0))
        for i in faces: new[i] = r
    keep = np.ones(len(F), bool); keep[list(new)] = False; idx = sorted(new); f = F[idx].reshape(-1); base = len(P)
    P, N, uv, bn = np.r_[P, P[f]], np.r_[N, N[f]], np.r_[uv, uv[f]], np.r_[bn, np.repeat(np.array([new[i] for i in idx], object), 3)]
    return P, N, uv, bn, np.r_[F[keep], np.arange(len(f)).reshape(-1, 3) + base]


ROPES, PARTS = {}, []
for ob, mat, P, N, uv, bn, F in D['parts']:
    m = next(g for t, g in CFG['materials'].items() if t.lower() in mat.lower()); PARTS.append((ob, m, *one_bone_per_face(ob, P, N, uv, bn, F)))
used = {b for p in PARTS for b in set(p[5])}
def chain(b):
    return [] if b not in B or b == ROOT else chain(B[b][0]) + [b]


_need = {x for u in used | {e for r in ROPES.values() for e in r[:2]} for x in chain(u)}; CHAIN = [n for n in B if n in _need]
# (engine name, parent engine name or None, position); a rope = scale bone + child bone that carries the mesh
BONES = [(ename(n), ename(B[n][0]) if B[n][0] != ROOT else None, E(B[n][1][:3, 3])) for n in CHAIN]
for r, (a, _, pa, _) in ROPES.items(): BONES += [(r + '_scale', None, E(pa)), (r, r + '_scale', E(pa))]
MUZZLES = [ename(n) for n in B if 'muzzle' in n.lower()]


def group_of(bone):                                             # which break-up piece a bone chain falls with: first matching rule
    for text, zmin, target in CFG['damaged']['attach']:
        z = next(p for n, _, p in BONES if n == bone)[2]
        if text in bone and z >= zmin: return target
    raise KeyError(f'no damaged.attach rule for {bone}')


def skeleton(path):
    g = Gr2(path); return g.array(refs(g, g.root()['Skeletons'])[0][0]['Bones'])


def table(dam, donor_bones):
    M = np.array([[-1, 0, 0], [0, 0, 1], [0, -1, 0]], float); rows, idx = [('ROOT', 0, np.zeros(3))], {}
    def add(n, p, t): rows.append((n, p, t)); idx[n] = len(rows)
    if dam:
        for a, piece in CFG['damaged'].get('animtrans', {}).items():           # new ones; an animtrans the donor has is only named
            add(piece, 1, np.zeros(3)) if piece not in idx else None; add(a, idx[piece], np.zeros(3))
        for _, _, a in CFG['damaged']['attach']:
            if a not in idx: assert a in donor_bones, a; add(a, 1, np.zeros(3))
    have = {b.lower() for b in donor_bones}
    for m in MUZZLES:
        if m not in have: add(m, 1, head(m))
    for n, p, t in BONES: assert n.lower() not in have, (n, 'name is taken by the donor'); add(n, idx[p] if p else idx[group_of(n)] if dam else 1, t)
    out = f'{WORK}/bones_{int(dam)}.gxo'
    open(out, 'w').write('\n'.join(f'b "{n}" {p} ' + ' '.join(f'{v:.9g}' for v in [*np.eye(3).reshape(-1), *(M.T @ t)]) for n, p, t in rows) + '\n'); return out


OUT = lambda s: np.array([[0, s, 0], [-s, 0, 0], [0, 0, 1.]])   # muzzle: +Y points out of the side, s = +1 for +x


def place(path, dam):
    """Move the donor's muzzles, flags, foam and hit point bar onto our ship; reparent what falls with another piece."""
    want = {m: (OUT(np.sign(head(m)[0])), head(m)) for m in MUZZLES}
    want.update({k.lower(): (None, head(ename(v)) if isinstance(v, str) else np.array(v, float)) for k, v in CFG['place'].items()})
    g = Gr2(path); d = bytearray(g.data); sk = refs(g, g.root()['Skeletons'])[0][0]; _, n, bp, _ = sk['Bones']; bo = g.array(sk['Bones']); base = g.sections[bp[0]]['data_off'] + bp[1]
    W = [np.linalg.inv(np.array(b['InverseWorldTransform']).reshape(4, 4)).T for b in bo]; names = [b['Name'] for b in bo]; done = set()
    for i, b in enumerate(bo):
        k = b['Name'].lower()
        if k not in want: continue
        R, t = want[k]; q = b['ParentIndex'][0]
        if dam and k in CFG['damaged'].get('reparent', {}): q = names.index(CFG['damaged']['reparent'][k]); assert q < i, k; struct.pack_into('<i', d, base + 164 * i + 8, q)
        w = np.eye(4); w[:3, :3] = W[i][:3, :3] if R is None else R; w[:3, 3] = t; l = np.linalg.inv(W[q]) @ w
        struct.pack_into('<I3f4f9f', d, base + 164 * i + 12, 3, *l[:3, 3], *Rotation.from_matrix(l[:3, :3]).as_quat(), 1, 0, 0, 0, 1, 0, 0, 0, 1)
        struct.pack_into('<16f', d, base + 164 * i + 80, *np.linalg.inv(w).T.reshape(-1)); done.add(k)
    struct.pack_into('<I', d, 40, zlib.crc32(bytes(d[g.sec_table:])) & 0xffffffff); open(path, 'wb').write(d)
    assert Gr2(path).crc_check() and done == set(want), ('not in the donor', set(want) - done)


def tool(*a):
    r = subprocess.run([sys.executable, *a], capture_output=True, text=True); assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-1500:]; return r.stdout


RETANGENT = MM.retangent
def fade(f):                                                    # tangent w: 127 on a whole model, 64 on a destructible one
    def go(*a): t = RETANGENT(*a).copy(); t[:, 3] = (t[:, 3].astype(np.int64) & 128 | f).astype(np.uint8).view(np.int8); return t
    return go


def piece_rules(ob, ctr):                                       # engine axes: +x right, +z bow
    for r in CFG['damaged']['pieces']:
        if r['object'] in ob.lower() and r.get('x_min', -1e9) <= ctr[0] <= r.get('x_max', 1e9) and r.get('z_min', -1e9) <= ctr[2] <= r.get('z_max', 1e9): return r['piece']


def build(dam):
    a, b = (f'{WORK}/donor{int(dam)}_{x}.gr2' for x in 'ab'); donor = os.path.join(WORK, DONOR['damaged' if dam else 'intact'])
    if DONOR.get('rename'): tool('scripts/havok/gr2_rename.py', donor, a, *DONOR['rename']); donor = a
    root = skeleton(donor)[0]['Name']; assert root == CFG.setdefault('_root', root), 'intact and damaged donor need the same root bone name'
    tool('scripts/havok/gr2_addbones.py', donor, table(dam, [x['Name'] for x in skeleton(donor)]), b, '--inplace', '--map', 'mirror'); place(b, dam)
    parts, count, dm = [], {}, CFG['damaged']
    if dam:                                                     # a hull triangle joins the nearest piece of the donor's hull, both boxes scaled onto each other
        V = [(m['pos'][m['bone'] == k], n) for m in read_raw(b)['render'] for k, n in enumerate(m['bone_names']) if '_solid_' in n and not n.startswith(tuple(dm['not_hull']))]
        pts = np.concatenate([p for p, _ in V]); own = np.concatenate([[n] * len(p) for p, n in V]); tree = cKDTree(pts); lo, hi = pts.min(0), pts.max(0); hi[1] = min(hi[1], dm['donor_hull_top'])
        q = E(dm['hull_box']); lo2, hi2 = q.min(0), q.max(0); norm = lambda x: (np.clip(x, lo2, hi2) - lo2) / (hi2 - lo2) * (hi - lo) + lo
    for ob, mat, P, N, uv, bn, F in PARTS:
        P, N, F = E(P), N @ C.T, F[:, [0, 2, 1]]; face = np.array([n if n in ROPES else ROOT if n == ROOT else ename(n) for n in bn[F[:, 0]]], object); st = face == ROOT
        face[st] = DONOR['hull_bone']
        if dam and st.any():
            c = P[F].mean(1); lab = components(P, F)
            for l in np.unique(lab[st]):
                s = (lab == l) & st; ctr = c[s].mean(0); ext = np.ptp(P[F[s]].reshape(-1, 3), axis=0).max(); r = piece_rules(ob, ctr)
                face[s] = r if r else own[tree.query(norm(ctr[None]))[1][0]] if ext < dm.get('small', 2.6) else own[tree.query(norm(c[s]))[1]]
        for n in sorted(set(face)):
            f = F[face == n]; u, inv = np.unique(f, return_inverse=True); f = inv.reshape(-1, 3); vs = [dict(p=P[i], n=N[i], uv=uv[i]) for i in u]; fc = f.tolist()
            back = .002 if ob in CFG.get('two_sided', ()) else .05 if dam and ob.lower() in dm.get('inside', ()) else 0          # single sheets get a back, broken shells an inside
            if back: k = len(vs); vs += [dict(p=P[i] - N[i] * back, n=-N[i], uv=uv[i]) for i in u]; fc += (f[:, [0, 2, 1]] + k).tolist()
            parts.append(dict(material=mat, bone=n, vertices=vs, faces=fc)); count[n] = count.get(n, 0) + len(fc)
    out = f'{WORK}/{NAME}{"_damaged" if dam else ""}.gr2'; MM.retangent = fade(64 if dam else 127)
    if os.path.exists(out): os.remove(out)
    rep = MM.replace(b, parts, out, {k: dict(runtime_name=k, resource_class='own') for k in sorted(set(CFG['materials'].values()))}, damaged=dam)
    print(os.path.basename(out), sum(m['triangles'] for m in rep['meshes']), 'triangles', len(rep['meshes']), 'meshes')
    if dam: print('  triangles per piece', {str(k): v for k, v in sorted(count.items(), key=lambda x: -x[1]) if '_solid_' in k})


def world(clip):
    """per frame: engine world matrix of every bone we added"""
    out = []
    for F in FRAMES[clip]:
        W = {}
        for n in CHAIN: w = np.eye(4); w[:3, :3] = C @ move4(F, n)[:3, :3] @ C.T; w[:3, 3] = E(F[n][:3, 3]); W[ename(n)] = w
        for r, (a, b, pa, pb) in ROPES.items():
            qa, qb = (E((move4(F, x) @ np.r_[p, 1])[:3]) for x, p in ((a, pa), (b, pb))); d0, d1 = E(pb) - E(pa), qb - qa; big = np.abs(d0) > .04 * np.linalg.norm(d0)
            w = np.eye(4); w[:3, :3] = np.diag(np.where(big, d1 / np.where(big, d0, 1), 1)); w[:3, 3] = qa; W[r + '_scale'] = W[r] = w
        out.append(W)
    return out


def clip(name):
    fr = world(name); M = np.array([[-1, 0, 0], [0, 0, 1], [0, -1, 0]], float); L = [f'a {len(fr)} {D["fps"][name]:g}', f'cg "{CFG["_root"]}"']
    for n, p, _ in BONES:
        L.append(f'c "{n}"')
        for W in fr: l = np.linalg.inv(W[p]) @ W[n] if p else W[n]; L.append('k ' + ' '.join(f'{v:.9g}' for v in [*(M.T @ l[:3, :3] @ M).T.reshape(-1), *(M.T @ l[:3, 3])]))
    out = f'{WORK}/{NAME}_{name}.gxo'; open(out, 'w', newline='\n').write('\n'.join(L) + '\n'); return out


if __name__ == '__main__':
    print(len(BONES), 'added bones,', len(ROPES), 'stretching ropes'); build(False); build(True)
    print(tool('scripts/havok/converter.py', '--format', 'gr2', *[clip(c) for c in FRAMES])[-400:])
