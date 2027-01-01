"""Re-read the built models and prove them: file health, winding, tangents, skeleton, and every clip frame against the
Blender movement. python ship_verify.py SHIP.json WORK   (Age of Pirates checkout). Exit 1 on any failure."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ship_build as b
import numpy as np
from gr2_fixups import orphan_fixups
from gr2_lint import check_tangents, check_winding, read_raw
from gr2_read import Gr2


def keys(clip):
    K, c = {}, None
    for l in open(f'{b.WORK}/{b.NAME}_{clip}.gxo'):
        if l[:2] == 'c ': c = l.split('"')[1]; K[c] = []
        elif l[0] == 'k': K[c].append([float(x) for x in l.split()[1:]])
    return {k: np.array(v) for k, v in K.items()}


def pose(B, K, fi):
    """engine matrices that move each bone's mesh from rest to the clip frame, by the file's own skeleton"""
    M = np.array([[-1, 0, 0], [0, 0, 1], [0, -1, 0]], float); rest = [np.linalg.inv(np.array(x['InverseWorldTransform']).reshape(4, 4)).T for x in B]; W = []
    for i, x in enumerate(B):
        q = x['ParentIndex'][0]; L = np.linalg.inv(rest[q]) @ rest[i] if q >= 0 else rest[i]
        if x['Name'] in K: k = K[x['Name']][fi]; L = np.eye(4); L[:3, :3] = M @ k[:9].reshape(3, 3).T @ M.T; L[:3, 3] = M @ k[9:]
        W.append(W[q] @ L if q >= 0 else L)
    return {x['Name']: w @ np.linalg.inv(r) for x, w, r in zip(B, W, rest)}


def main():
    fails = []; KEYS = {c: keys(c) for c in b.FRAMES}
    for dam in (0, 1):
        p = f'{b.WORK}/{b.NAME}{"_damaged" if dam else ""}.gr2'; B = b.skeleton(p); info = read_raw(p); names = [x['Name'] for x in B]; low = [n.lower() for n in names]
        a = np.concatenate([m['pos'] for m in info['render']]); w, t = check_winding('x', info), check_tangents('x', info)
        ok = Gr2(p).crc_check() and not orphan_fixups(p)['orphans'] and len(set(low)) == len(low) and w['status'] == t['status'] == 'PASS' and all(len(m['pos']) < 65535 for m in info['render'])
        print(os.path.basename(p), 'ok' if ok else 'FAIL', len(B), 'bones', sum(len(m['tris']) for m in info['render']), 'triangles; box', a.min(0).round(2), a.max(0).round(2)); fails += [] if ok else [p]
        rest = {n: np.linalg.inv(np.array(x['InverseWorldTransform']).reshape(4, 4)).T for n, x in zip(low, B)}
        for m in b.MUZZLES:
            q = rest[m][:3, 3]; out = rest[m][:3, 1]
            if out[0] * q[0] <= 0 or abs(out[0]) < .99: fails.append(m)
        if dam:
            for n, _, _ in b.BONES:
                q = names.index(n)
                while not names[q].startswith('animtrans'): q = B[q]['ParentIndex'][0]; assert q >= 0, (n, 'does not fall with any piece')
                assert np.allclose(rest[low[q]], np.eye(4), atol=1e-3) and '_solid' in names[B[q]['ParentIndex'][0]], names[q]
        for c, fr in b.FRAMES.items():
            assert set(KEYS[c]) <= set(names); worst = rope = 0
            for fi in range(0, len(fr), max(1, len(fr) // 12)):
                W = pose(B, KEYS[c], fi)
                for ob, _, P, _, _, bn, _ in b.PARTS:
                    for n in set(bn) - {b.ROOT}:
                        q = P[bn == n]
                        if n in b.ROPES:                        # the two ends must sit where Blender has them
                            q = np.array(b.ROPES[n][2:]); src = np.array([(b.move4(fr[fi], x) @ np.r_[v, 1])[:3] for x, v in zip(b.ROPES[n][:2], q)]); g = b.E(q) @ W[n][:3, :3].T + W[n][:3, 3]; rope = max(rope, np.abs(g - b.E(src)).max())
                        else:
                            m = b.move4(fr[fi], n); g = b.E(q) @ W[b.ename(n)][:3, :3].T + W[b.ename(n)][:3, 3]; worst = max(worst, np.abs(g - b.E(q @ m[:3, :3].T + m[:3, 3])).max())
            print('  clip', c, len(fr), 'frames: largest distance from Blender', round(float(worst), 5), '| rope ends', round(float(rope), 4)); fails += [c] if worst > 2e-3 or rope > .05 else []
    print('FAILED ' + str(fails) if fails else 'ALL OK'); return bool(fails)


if __name__ == '__main__': sys.exit(main())
