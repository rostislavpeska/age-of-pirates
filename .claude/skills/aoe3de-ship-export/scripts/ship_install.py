"""Write the built ship into a mod: models, clips, textures, break-up set, materials, animfile.
python ship_install.py SHIP.json WORK MOD_ROOT      -> MOD_ROOT/art/units/<name>/
Data records (unit, upgrades, dock buttons, names, sounds) are the mod's own: see SKILL.md, "Records"."""
import json, os, shutil, sys

sys.path[:0] = ['scripts/havok']
from gr2_dump import refs
from gr2_read import Gr2

cfg, work, mod = json.load(open(sys.argv[1], encoding='utf-8')), sys.argv[2], sys.argv[3]
N, art = cfg['name'], cfg.get('art', 'units/' + cfg['name']); A = f'{mod}/art/{art}'; os.makedirs(A + '/textures', exist_ok=True); P = art.replace('/', '\\') + '\\'


def text(name, body): open(f'{A}/{name}', 'wb').write(body.replace('\r\n', '\n').replace('\n', '\r\n').encode('utf-8'))     # the engine ignores LF-only files


for f in ('', '_damaged', '_idle', '_walk'): shutil.copyfile(f'{work}/{N}{f}.gr2', f'{A}/{N}{f}.gr2')
shutil.copyfile(f'{work}/{cfg["donor"]["hkt"]}', f'{A}/{N}_damaged.hkt')
g = Gr2(f'{A}/{N}_damaged.gr2'); names = [b['Name'] for b in g.array(refs(g, g.root()['Skeletons'])[0][0]['Bones'])]; hits = [n for n in names if n.lower().startswith('boneimpact')]
for f in ('', '_damaged') if hits else ():                                      # where a cannon ball shows its hit: the donor's impact bones
    text(f'{N}{f}.dmg', f'<damagetemplate>\n  <model name="{P}{N}{f}">\n' + ''.join(f'    <impactpoint name="{h}" bone="{h}" impacttype="" />\n' for h in hits) + '  </model>\n</damagetemplate>\n')
maps = {m: ('BaseColor', 'Normals', 'Masks') + (('Details',) if p.get('details', True) else ()) for m, p in cfg['pages'].items()}
for m, ks in maps.items():
    for k in ks:
        if (s := cfg['pages'][m].get('shared')): assert os.path.exists(f'{mod}/art/{s}_{k}.ddt'), (s, k)
        else: shutil.copyfile(f'{work}/dds/{N}_{m}_{k}.ddt', f'{A}/textures/{N}_{m}_{k}.ddt')
page = lambda m: cfg['pages'][m]['shared'].replace('/', '\\') if 'shared' in cfg['pages'][m] else f'{P}textures\\{N}_{m}'


def material(stage):
    rows = [(m, m, p[stage]) for m, p in cfg['pages'].items()] + ([('matz', next(iter(maps)), 'destructible')] if stage == 'damaged' and 'matz' not in maps else [])
    return '<material>\n' + ''.join(f'  <submaterial name="{n}">\n    <materialdef name="{d}" />\n    <parameters>\n' + ''.join(f'      <texture name="{k}" override="{page(m)}_{k}" />\n' for k in maps[m]) + '    </parameters>\n  </submaterial>\n' for n, m, d in rows) + '</material>\n'


text(N + '.material', material('intact')); text(N + '_damaged.material', material('damaged'))
a = cfg['animfile']; bones = [f'bone_muzzle{s}{i:02d}' for s in 'lr' for i in range(1, a['muzzles'] + 1)] + ['bone_front_wake', 'bone_front_foam', 'bone_hitpointbar', 'bone_garrisonflag'] + [f['bone'] for f in a.get('flags', [])] + a.get('bones', [])
spelt = {n.lower(): n for n in names}; bones = [spelt[b.lower()] for b in bones]   # the donor's own spelling: the War Junk has bone_muzzleL01, bone_HITPOINTBAR
fx = lambda n, f: f'  <attachment>{n}<component>fx<assetreference type="popcornFx">\n        <file>{f}</file>\n      </assetreference>\n    </component>\n    <anim>None<component>fx</component>\n    </anim>\n  </attachment>\n'
flag = lambda i, f: f'  <attachment>Flag{i}<component>flag<assetreference type="ClothFlag">\n        <flag>\n          <blending>alphatest_color</blending>\n          <texture>{f["texture"]}</texture>\n          <width>{f["size"][0]:.2f}</width>\n          <height>{f["size"][1]:.2f}</height>\n        </flag>\n      </assetreference>\n    </component>\n    <anim>Idle<component>flag</component>\n    </anim>\n  </attachment>\n'
hang = lambda n, b='ATTACHPOINT', f='ATTACHPOINT': f'    <attach a="{n}" frombone="{f}" tobone="{b}" syncanims="0" />\n'
model = lambda f, pad: f'{pad}<assetreference type="GrannyModel">\n{pad}  <file>{P}{f}</file>\n{pad}</assetreference>\n'
ground = f'    <decal>\n      <effecttype>default</effecttype>\n      <selectedtexture>shadows_selections\\selection_oval_64x128</selectedtexture>\n      <width>{a["selection"][0]:.2f}</width>\n      <height>{a["selection"][1]:.2f}</height>\n      <xoffset>0.00</xoffset>\n      <zoffset>0.00</zoffset>\n    </decal>\n    <watersplash>\n      <texture>units\\naval\\colony_ship\\colony_ship_hullmask</texture>\n      <width>{a["splash"]:.2f}</width>\n      <height>{a["splash"]:.2f}</height>\n    </watersplash>\n'
flags = ''.join(hang(f'Flag{i}', f['bone']) for i, f in enumerate(a.get('flags', [])))
def anim(name, clip, foam, tag='', extra=''):
    return f'  <anim>{name}<assetreference type="GrannyAnim">\n      <file>{P}{N}_{clip}</file>\n{tag}    </assetreference>\n    <simskeleton>\n      <model>{P}{N}_damaged</model>\n    </simskeleton>\n    <component>LIVE</component>\n{flags}{extra}{hang(foam)}  </anim>\n'
x = '<animfile>\n' + ''.join(f'  <definebone>{b}</definebone>\n' for b in bones) + ''.join(fx(n, a[k]) for n, k in (('IdleWaterFoam', 'foam_idle'), ('MoveWaterFoam', 'foam_move'), ('DeathWaterFoam', 'foam_death'), ('Death_EXP', 'death'), ('Death_EXP_Wood', 'debris')))
x += ''.join(flag(i, f) for i, f in enumerate(a.get('flags', [])))
if a.get('fishing'): x += '  <attachment>Fishing_net<component>fishing_net<assetreference type="GrannyModel">\n        <file>units\\attachments\\fishing_net</file>\n      </assetreference>\n    </component>\n    <anim>Idle<assetreference type="GrannyAnim">\n        <file>units\\attachments\\fishing_net_caravel</file>\n      </assetreference>\n      <component>fishing_net</component>\n    </anim>\n  </attachment>\n'
x += '  <component>LIVE<logic type="Destruction">\n      <p1>\n' + model(N + '_damaged', '        ') + '      </p1>\n      <p99>\n' + model(N, '        ') + '      </p99>\n    </logic>\n' + ground + '  </component>\n  <component>DEAD\n' + model(N + '_damaged', '    ') + ground + '  </component>\n'
x += anim('Idle', 'idle', 'IdleWaterFoam') + anim('Walk', 'walk', 'MoveWaterFoam')
if a.get('fishing'): x += anim('GatherFish', 'idle', 'IdleWaterFoam', '      <tag type="SpecificSoundSet" checkvisible="1" set="SplashSmall">0.18</tag>\n', hang('Fishing_net', f='Sphere09'))
x += '  <anim>Death<component>DEAD</component>\n' + hang('DeathWaterFoam') + hang('Death_EXP') + hang('Death_EXP_Wood') + '  </anim>\n</animfile>\n'
text(N + '.xml', x); print('installed', A, sorted(os.listdir(A)), len(os.listdir(A + '/textures')), 'textures')
