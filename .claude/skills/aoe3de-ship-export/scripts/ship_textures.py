"""Texture pages -> DDT, one page at a time (0.4 GB each). python ship_textures.py SHIP.json WORK [page ...]   (Age of Pirates checkout)
Normal maps: green flipped when "normals": "opengl" (Blender; the game reads DirectX). A BaseColor with real holes
in its alpha becomes DXT5, everything else DXT1."""
import json, os, subprocess, sys
import numpy as np
from PIL import Image

cfg, work = json.load(open(sys.argv[1], encoding='utf-8')), sys.argv[2]; os.makedirs(work + '/dds', exist_ok=True)
for mat, page in cfg['pages'].items():
    if 'shared' in page or sys.argv[3:] and mat not in sys.argv[3:]: continue   # a shared page is already in the mod
    for k in ('BaseColor', 'Normals', 'Masks') + (('Details',) if page.get('details', True) else ()):
        a = np.asarray(Image.open(cfg['textures'].format(page=page['file'], map=k))).copy(); assert a.shape[0] == a.shape[1] and a.dtype == np.uint8, (mat, k, a.shape)
        cut = k == 'BaseColor' and a.shape[2] == 4 and (a[..., 3] < 128).mean() > 1e-4; assert cut == (k == 'BaseColor' and bool(page.get('cutout'))), (mat, 'cutout setting and alpha disagree')
        if k == 'Normals' and cfg['normals'] == 'opengl': a[..., 1] = 255 - a[..., 1]
        if k == 'Details': assert a[..., 1:3].max() == 0, 'player colour is the red channel only'
        p = f'{work}/dds/{mat}_{k}.png'; Image.fromarray(a if cut else a[..., :3]).save(p)
        r = subprocess.run([sys.executable, 'scripts/havok/ddt_dxt1.py', p, f'{work}/dds/{cfg["name"]}_{mat}_{k}.ddt'] + (['--dxt5'] if cut else []), capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr; os.remove(p); print(mat, k, 'DXT5' if cut else 'DXT1', a.shape[0], flush=True)
