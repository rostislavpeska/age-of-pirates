"""A building of the mod as OBJ + MTL + PNG textures, for the background render of building_render.py.

    python .claude/skills/icon-forge/scripts/building_obj.py MODEL.gr2 MODEL.material OUTDIR [TOOLS or a saved .flat file]

gr2_lint.py reads the model (needs the same gr2_to_raw tools; default: its own profile), ddt.py decodes the pictures. It also
reads the packed vertex block ("FD") that large converted buildings use: without it roofs and walls are missing. Every part
it leaves out and every picture that is not a file of this mod is printed. OUTDIR is a scratch folder, never the repo.
"""
import sys,re,os,tempfile,numpy as np
sys.path[:0]=['scripts/havok','.claude/skills/aoe3de-anim-viewer/scripts']; import gr2_lint as L, ddt
from PIL import Image
p,mat,out=sys.argv[1:4]; tools=sys.argv[4] if len(sys.argv)>4 else str(L.find_tools(L.load_profiles()) or sys.exit('gr2_to_raw tools not found: set GR2_LINT_TOOLS')); os.makedirs(out,exist_ok=True)
with tempfile.TemporaryDirectory() as w:
    d=dict(flat=tools) if tools.endswith('.flat') else L.dll_read(p,tools,w); print({k:str(v)[:120] for k,v in d.items() if k!='flat'}); info=L.load(p,d)
def fd(m):
    """packed vertex block, magic 0xFDABCD01: 64-byte head; then (when head[4]) 16 bytes and head[10] vertices in groups of four of 28 bytes (4x 4y 4z, packed normals, 4 pairs uv); then head[8] vertices of 32 bytes (xyz, 12 packed bytes, uv)"""
    B=m['comps']['FD'].astype('u1').reshape(-1).tobytes(); h=np.frombuffer(B[:64],'<u4'); assert h[0]==0xfdabcd01,hex(h[0]); o=80 if h[4] else 64; P,U=[],[]
    if h[10]: assert h[7]==h[10]*28; q=np.frombuffer(B[o:o+h[7]],'<f4').reshape(-1,28); P.append(np.stack([q[:,:4],q[:,4:8],q[:,8:12]],-1).reshape(-1,3)); U.append(q[:,20:28].reshape(-1,2)); o+=int(h[7])
    q=np.frombuffer(B[o:o+h[9]],'<f4').reshape(-1,8); P.append(q[:,:3]); U.append(q[:,6:]); assert o+h[9]==len(B) and h[8]==len(q); m['pos'],m['uv'],m['nrm'],m['nv']=np.concatenate(P).astype(float),np.concatenate(U).astype(float),None,int(h[3]); assert len(m['pos'])==h[3]>m['tris'].max(); print('packed part read:',m['name'],h[3])
t=open(mat,encoding='utf8').read(); M={}
for m in re.finditer(r'<submaterial name="([^"]+)">(.*?)</submaterial>',t,re.S): M[m.group(1).lower()]={a.lower():b for a,b in re.findall(r'<texture name="([^"]+)" override="([^"]*)"',m.group(2))}
o=open(out+'/m.obj','w'); o.write('mtllib m.mtl\n'); b=1; used=set()
for k,m in enumerate(info['render'] or info['meshes']):
    if m['uv'] is None and 'FD' in m['comps']: fd(m)
    if not len(m['tris']) or m['uv'] is None: print('left out (no picture coordinates):',m['name'],m['nv'],m['mats']); continue
    P,U,N=m['pos'],m['uv'],m['nrm']; o.write('o mesh%d\n'%k)
    for v in P: o.write('v %.5f %.5f %.5f\n'%(-v[0],-v[2],v[1]))        # display frame of gr2_lint: z up
    for v in U: o.write('vt %.5f %.5f\n'%(v[0],1-v[1]))
    for v in (N if N is not None else np.zeros((len(P),3))+(0,1,0)): o.write('vn %.4f %.4f %.4f\n'%(-v[0],-v[2],v[1]))
    for mi,f,c in m['groups']:
        n=(m['mats'][mi] if 0<=mi<len(m['mats']) else None) or 'none'; used.add(n); o.write('usemtl %s\n'%n.replace(' ','_'))
        for a in m['tris'][f:f+c]+b: o.write('f '+' '.join(('%d/%d/%d'%(i,i,i) if N is not None else '%d/%d'%(i,i)) for i in a[::-1])+'\n')
    b+=len(P); print(m['name'],m['nv'],'v',len(m['tris']),'t',m['mats'],'box',P.min(0).round(2),P.max(0).round(2))
o.close(); q=open(out+'/m.mtl','w')
for n in sorted(used):
    x=M.get(n.lower(),{}); q.write('newmtl %s\n'%n.replace(' ','_')); print(n,x)
    for role in ('basecolor','normals','masks'):
        s=x.get(role); f='art/'+(s or '').replace(chr(92),'/')+'.ddt'
        g=next((os.path.join(os.path.dirname(f),y) for y in (os.listdir(os.path.dirname(f)) if s and os.path.isdir(os.path.dirname(f)) else []) if y.lower()==os.path.basename(f).lower()),None)
        if not g: print('   no file in the mod:',role,s); continue
        z='%s_%s.png'%(n.replace(' ','_'),role); im=Image.fromarray(np.asarray(ddt.decode_rgba(open(g,'rb').read(),0))); im.save(out+'/'+z); print('  ',role,g,im.size,im.mode)
q.close()
