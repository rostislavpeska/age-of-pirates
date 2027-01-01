"""Render a building for its portrait: own textures, one warm sun, soft blue sky light, transparent background.

    blender -b --factory-startup --python .claude/skills/icon-forge/scripts/building_render.py -- OBJDIR OUTPREFIX 2000 48 a=28,10,62,-54,40

OBJDIR comes from building_obj.py; the last arguments are views: name=azimuth,elevation,lens,sun azimuth,sun elevation.
Environment: SUN (3.5) and SKY (.62) light strength, CUT=0 when the picture's fourth channel is not a cut-out, NRM=0 no relief,
NS relief strength (.8), BOX=x0,x1,y0,y1 frames only that part.
"""
import sys,os,math,bpy,numpy as np; from mathutils import Vector
a=sys.argv[sys.argv.index('--')+1:]; D,out,size,smp=a[0],a[1],int(a[2]),int(a[3]); bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.wm.obj_import(filepath=D+'/m.obj',forward_axis='Y',up_axis='Z',use_split_groups=False)
for m in bpy.data.materials:
    n=m.name.split('.')[0]; m.use_nodes=True; T=m.node_tree; b=T.nodes['Principled BSDF']; b.inputs['Roughness'].default_value=.8; b.inputs['Specular IOR Level'].default_value=.25
    f=D+'/%s_basecolor.png'%n
    if os.path.isfile(f):
        x=T.nodes.new('ShaderNodeTexImage'); x.image=bpy.data.images.load(f); T.links.new(x.outputs[0],b.inputs['Base Color'])
        if os.environ.get('CUT','1')=='1': T.links.new(x.outputs[1],b.inputs['Alpha'])
    f=D+'/%s_normals.png'%n
    if os.path.isfile(f) and os.environ.get('NRM','1')=='1':
        im=bpy.data.images.load(f); im.colorspace_settings.name='Non-Color'; x=T.nodes.new('ShaderNodeTexImage'); x.image=im; s=T.nodes.new('ShaderNodeSeparateColor'); c=T.nodes.new('ShaderNodeCombineColor'); T.links.new(x.outputs[0],s.inputs[0]); T.links.new(s.outputs[0],c.inputs[0]); T.links.new(s.outputs[1],c.inputs[1]); c.inputs[2].default_value=1; k=T.nodes.new('ShaderNodeNormalMap'); k.inputs[0].default_value=float(os.environ.get('NS','.8')); T.links.new(c.outputs[0],k.inputs[1]); T.links.new(k.outputs[0],b.inputs['Normal'])
O=[o for o in bpy.data.objects if o.type=='MESH']; P=np.array([o.matrix_world@v.co for o in O for v in o.data.vertices]); print('box',P.min(0),P.max(0)); lim=os.environ.get('BOX')
if lim: x0,x1,y0,y1=map(float,lim.split(',')); P=P[(P[:,0]>x0)&(P[:,0]<x1)&(P[:,1]>y0)&(P[:,1]<y1)]
S=bpy.context.scene; S.render.engine='CYCLES'; S.cycles.samples=smp; S.cycles.use_denoising=True; S.render.film_transparent=True; S.render.resolution_x=S.render.resolution_y=size; S.view_settings.view_transform='Standard'
try:
    c=bpy.context.preferences.addons['cycles'].preferences; c.compute_device_type='OPTIX'; c.get_devices(); [setattr(d,'use',True) for d in c.devices]; S.cycles.device='GPU'
except Exception as e: print('cpu',e)
w=bpy.data.worlds.new('w'); S.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.62,.72,.95,1); w.node_tree.nodes['Background'].inputs[1].default_value=float(os.environ.get('SKY','.62'))
L=bpy.data.lights.new('s','SUN'); L.energy=float(os.environ.get('SUN','3.5')); L.angle=.06; L.color=(1,.90,.74); lo=bpy.data.objects.new('s',L); S.collection.objects.link(lo); C=bpy.data.cameras.new('c'); co=bpy.data.objects.new('c',C); S.collection.objects.link(co); S.camera=co
d=lambda az,el: Vector((math.sin(math.radians(az))*math.cos(math.radians(el)),-math.cos(math.radians(az))*math.cos(math.radians(el)),math.sin(math.radians(el))))
mid=Vector(((P.min(0)+P.max(0))/2).tolist()); R=float(np.linalg.norm(P.max(0)-P.min(0)))/2
for q in a[4:]:
    n,v=q.split('='); az,el,lens,sa,se=map(float,v.split(',')); lo.rotation_euler=(-d(az+sa,se)).to_track_quat('-Z','Y').to_euler(); C.lens=lens; C.sensor_width=36; f=d(az,el); co.location=mid+f*(R/math.tan(math.atan(18/lens))*1.05+R); co.rotation_euler=(-f).to_track_quat('-Z','Y').to_euler(); C.clip_end=5000; S.render.filepath=out+n+'.png'; bpy.ops.render.render(write_still=True)
