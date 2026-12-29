import os,sys; HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.dirname(HERE); sys.path.insert(0,HERE); WORK=os.environ.get("FILM_WORK",os.path.join(HERE,"work"))+"/"; [os.makedirs(WORK+d,exist_ok=True) for d in("tex","tts","fr","out","still","test")]; os.chdir(WORK)
import bpy, math, random, numpy as np
from mathutils import Vector, Matrix, Quaternion, noise
sc=None
def reset(w=1280,h=544,spp=40):
    global sc
    bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
    r=sc.render; r.engine='CYCLES'; r.resolution_x=w; r.resolution_y=h; r.resolution_percentage=100; r.use_persistent_data=True
    r.image_settings.file_format='PNG'; r.fps=24
    c=sc.cycles; c.device='CPU'; c.samples=spp; c.use_adaptive_sampling=True; c.adaptive_threshold=.04; c.adaptive_min_samples=12
    c.use_denoising=True; c.denoiser='OPENIMAGEDENOISE'; c.denoising_input_passes='RGB_ALBEDO_NORMAL'; c.denoising_prefilter='FAST'
    c.max_bounces=6; c.diffuse_bounces=3; c.glossy_bounces=3; c.transmission_bounces=6; c.transparent_max_bounces=8; c.sample_clamp_indirect=4; c.caustics_reflective=False; c.caustics_refractive=False
    sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Medium High Contrast'
    sc.world=bpy.data.worlds.new('w'); return sc
def world(col=(.02,.03,.05),s=1.,sky=None):
    nt=sc.world.node_tree; sc.world.use_nodes=True; nt=sc.world.node_tree; bg=next(n for n in nt.nodes if n.type=='BACKGROUND')
    bg.inputs['Strength'].default_value=s; bg.inputs['Color'].default_value=(*col,1)
    if sky:
        tc=nt.nodes.new('ShaderNodeTexCoord'); sp=nt.nodes.new('ShaderNodeSeparateXYZ'); rp=nt.nodes.new('ShaderNodeValToRGB')
        nt.links.new(tc.outputs['Generated'],sp.inputs[0]); nt.links.new(sp.outputs['Z'],rp.inputs[0]); nt.links.new(rp.outputs[0],bg.inputs['Color']); ramp(rp,sky)
def ramp(n,st):
    cr=n.color_ramp
    while len(cr.elements)>1: cr.elements.remove(cr.elements[-1])
    cr.elements[0].position=st[0][0]; cr.elements[0].color=(*st[0][1],1)
    for p,c in st[1:]: e=cr.elements.new(p); e.color=(*c,1)
class M:
    """tiny node helper"""
    def __init__(s,name,**k):
        s.m=bpy.data.materials.new(name); s.m.use_nodes=True; s.t=s.m.node_tree; s.b=next(n for n in s.t.nodes if n.type=='BSDF_PRINCIPLED'); s.set(**k)
    def set(s,**k):
        for a,v in k.items():
            a={'col':'Base Color','rough':'Roughness','metal':'Metallic','coat':'Coat Weight','coatr':'Coat Roughness','sss':'Subsurface Weight','sssr':'Subsurface Radius','ssss':'Subsurface Scale','trans':'Transmission Weight','ior':'IOR','emi':'Emission Color','emis':'Emission Strength','alpha':'Alpha','spec':'Specular IOR Level','sheen':'Sheen Weight'}[a]
            if isinstance(v,tuple) and len(v)==3 and a!='Subsurface Radius': v=(*v,1)
            s.i(a).default_value=v
    def i(s,n):
        for x in s.b.inputs:
            if x.name==n: return x
    def n(s,t,**k):
        x=s.t.nodes.new('ShaderNode'+t)
        for a,v in k.items():
            if hasattr(x,a) and a not in('color',): setattr(x,a,v)
            else:
                for q in x.inputs:
                    if q.name.lower().replace(' ','_')==a.lower(): q.default_value=v; break
        return x
    def l(s,a,b): s.t.links.new(a,b)
    def tc(s,kind='Object',scale=(1,1,1),rot=(0,0,0)):
        a=s.n('TexCoord'); mp=s.n('Mapping'); mp.inputs['Scale'].default_value=scale; mp.inputs['Rotation'].default_value=rot; s.l(a.outputs[kind],mp.inputs[0]); return mp.outputs[0]
    def noise(s,v,sc=5,det=4,rough=.55,dist=0):
        x=s.n('TexNoise'); x.inputs['Scale'].default_value=sc; x.inputs['Detail'].default_value=det; x.inputs['Roughness'].default_value=rough; x.inputs['Distortion'].default_value=dist; s.l(v,x.inputs['Vector']); return x.outputs[0]
    def ramp(s,f,st): x=s.n('ValToRGB'); ramp(x,st); s.l(f,x.inputs[0]); return x.outputs[0]
    def mix(s,f,a,b,mode='MIX'):
        x=s.t.nodes.new('ShaderNodeMix'); x.data_type='RGBA'; x.blend_type=mode; I=[q for q in x.inputs if q.enabled]
        for q,v in zip(I,(f,a,b)):
            if hasattr(v,'node'): s.l(v,q)
            else: q.default_value=(*v,1) if isinstance(v,tuple) and len(v)==3 else v
        return next(o for o in x.outputs if o.enabled)
    def math(s,op,a,b=0.,clamp=False):
        x=s.t.nodes.new('ShaderNodeMath'); x.operation=op; x.use_clamp=clamp
        for q,v in zip(x.inputs,(a,b)):
            if hasattr(v,'node'): s.l(v,q)
            else: q.default_value=v
        return x.outputs[0]
    def bump(s,h,strength=.3,dist=.002,to='Normal'):
        x=s.n('Bump'); x.inputs['Strength'].default_value=strength; x.inputs['Distance'].default_value=dist; s.l(h,x.inputs['Height']); s.l(x.outputs[0],s.i(to)); return x
def mesh(name,v,f,mat=None,smooth=True,uv=None,mi=None):
    me=bpy.data.meshes.new(name); me.from_pydata([tuple(x) for x in v],[],f); 
    if uv is not None:
        l=me.uv_layers.new(name='uv'); idx=np.empty(len(me.loops),int); me.loops.foreach_get('vertex_index',idx); l.data.foreach_set('uv',np.asarray(uv)[idx].ravel())
    for m in (mat if isinstance(mat,(list,tuple)) else [mat]):
        if m: me.materials.append(m.m if isinstance(m,M) else m)
    if mi is not None: me.polygons.foreach_set('material_index',mi)
    if smooth: me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
    me.update(); return me
def obj(me,loc=(0,0,0),rot=(0,0,0),scale=1,name=None,parent=None):
    o=bpy.data.objects.new(name or (me.name if me else 'e'),me); sc.collection.objects.link(o); o.location=loc; o.rotation_euler=rot; o.scale=(scale,)*3 if not hasattr(scale,'__len__') else scale
    if parent: o.parent=parent
    return o
def grid_faces(a,b,wrap=True,off=0,flip=False):
    F=[]
    for i in range(a-1):
        for j in range(b if wrap else b-1):
            k=(j+1)%b; q=(off+i*b+j,off+i*b+k,off+(i+1)*b+k,off+(i+1)*b+j); F.append(q[::-1] if flip else q)
    return F
def tube(pts,r,mat,n=12,name='tube',cap=True):
    P=[Vector(p) for p in pts]; R=r if hasattr(r,'__len__') else [r]*len(P); V=[]; up=None
    for i,p in enumerate(P):
        d=(P[min(i+1,len(P)-1)]-P[max(i-1,0)]).normalized()
        if up is None: up=d.orthogonal().normalized()
        up=(up-d*up.dot(d)).normalized(); s=d.cross(up)
        for j in range(n): a=2*math.pi*j/n; V.append(p+(up*math.cos(a)+s*math.sin(a))*R[i])
    F=grid_faces(len(P),n)
    if cap: F+= [tuple(range(n))[::-1],tuple(range((len(P)-1)*n,len(P)*n))]
    me=mesh(name,V,F,mat); return me
def box(sx,sy,sz,mat,bev=.004,name='box',seg=2):
    import bmesh
    b=bmesh.new(); bmesh.ops.create_cube(b,size=1); bmesh.ops.scale(b,vec=(sx,sy,sz),verts=b.verts)
    if bev: bmesh.ops.bevel(b,geom=b.edges[:],offset=bev,segments=seg,profile=.6,affect='EDGES')
    me=bpy.data.meshes.new(name); b.to_mesh(me); b.free(); me.materials.append(mat.m if isinstance(mat,M) else mat); me.polygons.foreach_set('use_smooth',[True]*len(me.polygons)); return me
def lathe(prof,mat,n=48,name='lathe',fn=None):
    V=[]
    for r,z in prof:
        for j in range(n+1):
            a=2*math.pi*(j%n)/n; p=Vector((r*math.cos(a),r*math.sin(a),z)); V.append(fn(p,a,z) if fn else p)
    return mesh(name,V,grid_faces(len(prof),n+1,False),mat,uv=[(j/n,i/len(prof)) for i in range(len(prof)) for j in range(n+1)])
def aim(o,t): o.rotation_euler=(Vector(t)-o.location).to_track_quat('-Z','Y').to_euler()
def light(kind,loc,to,e,col=(1,1,1),size=1.,**k):
    d=bpy.data.lights.new(kind,kind); d.energy=e; d.color=col
    if kind=='AREA': d.size=size
    elif kind=='SPOT': d.spot_size=k.get('ang',.8); d.spot_blend=.8; d.shadow_soft_size=size
    elif kind=='SUN': d.angle=size
    else: d.shadow_soft_size=size
    o=obj(d,loc); aim(o,to); return o
def cam(lens=50,fstop=2.8):
    d=bpy.data.cameras.new('c'); d.lens=lens; d.dof.use_dof=True; d.dof.aperture_fstop=fstop; d.dof.aperture_blades=7; d.clip_start=.005; o=obj(d); sc.camera=o; return o
def look(c,p,t,focus=None,roll=0):
    c.location=p; c.rotation_mode='QUATERNION'; c.rotation_quaternion=(Vector(t)-Vector(p)).to_track_quat('-Z','Y')@Quaternion((0,0,1),roll); c.data.dof.focus_distance=(Vector(focus or t)-Vector(p)).length
def ss(x,a=0,b=1): x=max(0,min(1,(x-a)/(b-a))); return x*x*(3-2*x)
def lerp(a,b,t): return Vector(a).lerp(Vector(b),t)
# ---------- materials
TX=WORK+'tex/'
def img(q,name,vec,data=False):
    x=q.n('TexImage'); x.image=bpy.data.images.load(TX+name+'.png',check_existing=True); x.image.colorspace_settings.name='Non-Color' if data else 'sRGB'; q.l(vec,x.inputs[0]); return x.outputs[0]
def triplanar(q,name,vec,data=False):
    a=img(q,name,vec,data); n=a.node; n.projection='BOX'; n.projection_blend=.25; return a
def mats(hero=False):
    m={}; sx=dict(sss=.4,sssr=(1.,.62,.42),ssss=.010) if hero else {}
    q=M('cap',rough=.40,spec=.45,**sx); uv=q.tc('UV'); q.l(img(q,'cap',uv),q.i('Base Color')); q.bump(img(q,'caph',uv,True),.35,.0011); m['cap']=q
    q=M('gill',rough=.6,**sx); uv=q.tc('UV'); q.l(img(q,'gill',uv),q.i('Base Color')); q.bump(img(q,'gillh',uv,True),.8,.003); m['gill']=q
    q=M('stem',col=(.80,.71,.58),rough=.55,**sx); q.bump(img(q,'caph',q.tc('UV',(1,.3,1)),True),.3,.001); m['stem']=q
    def bag(name,myc):
        q=M(name,rough=.55,coat=.8,coatr=.10); uv=q.tc('UV',(1,1,1)); th=q.n('Value'); th.name='myc'; th.outputs[0].default_value=myc
        f=q.math('MULTIPLY',q.math('SUBTRACT',q.math('ADD',img(q,'mask',uv,True),th.outputs[0]),1.),5.,True); q.l(q.mix(f,img(q,'straw',uv),img(q,'myc',uv)),q.i('Base Color')); q.bump(img(q,'bagh',uv,True),.45,.003); q.bump(img(q,'wrink',q.tc('UV',(2,1,1)),True),.7,.006,'Coat Normal'); return q
    m['bag']=bag('bag',.78); m['bag0']=bag('bag0',.25)
    m['steel']=M('steel',col=(.50,.52,.53),metal=1.,rough=.36); m['white']=M('white',col=(.78,.79,.77),rough=.32,coat=.2); m['black']=M('black',col=(.018,.02,.022),rough=.35); m['rubber']=M('rubber',col=(.03,.03,.03),rough=.7)
    q=bpy.data.materials.new('water'); q.use_nodes=True; t=q.node_tree; o=next(n for n in t.nodes if n.type=='OUTPUT_MATERIAL'); a=t.nodes.new('ShaderNodeBsdfTransparent'); g=t.nodes.new('ShaderNodeBsdfGlossy'); g.inputs['Roughness'].default_value=.02; x=t.nodes.new('ShaderNodeMixShader'); f=t.nodes.new('ShaderNodeFresnel'); f.inputs[0].default_value=1.6; a.inputs[0].default_value=(.93,.95,.95,1); t.links.new(f.outputs[0],x.inputs[0]); t.links.new(a.outputs[0],x.inputs[1]); t.links.new(g.outputs[0],x.inputs[2]); t.links.new(x.outputs[0],o.inputs[0]); m['water']=q
    def tri(name,sc,bs=.3,bd=.004,r=.85,rimg=None):
        q=M(name,rough=r); v=q.tc('Object',(sc,)*3); q.l(triplanar(q,name,v),q.i('Base Color')); 
        if rimg: q.l(triplanar(q,rimg,v,True),q.i('Roughness'))
        else: q.bump(triplanar(q,name+'h',v,True),bs,bd)
        return q
    m['wall']=tri('wall',.6); m['floor']=tri('floor',.5,rimg='floorr'); m['brick']=tri('brick',.5,.9,.012); b_=m['brick']; b_.l(b_.mix(1.,b_.i('Base Color').links[0].from_socket,(1.9,1.75,1.6),'MULTIPLY'),b_.i('Base Color')); m['earth']=tri('earth',.7,1.,.05)
    m['leaf']=M('leaf',col=(.10,.26,.05),rough=.42,**(dict(sss=.2,sssr=(.5,1,.2),ssss=.004) if hero else {})); m['wood']=M('wood',col=(.24,.13,.06),rough=.6); m['cloth']=M('cloth',col=(.55,.10,.07),rough=.9,sheen=.5); m['cloth2']=M('cloth2',col=(.80,.74,.62),rough=.9,sheen=.4)
    return m
def glow(col,e,name='glow'):
    q=M(name,col=(0,0,0),rough=.4,emi=col,emis=e); return q
# ---------- organisms
def cap_mesh(m,R,seed,stem_vec):
    """cap frame: origin = where stem meets cap; +x outward, z up. stem goes down along stem_vec to the base point."""
    rnd=random.Random(seed); nt,nr=72,18; a,b,c,d=[rnd.uniform(0,6.28) for _ in range(4)]; k=rnd.choice([3,4,5]); V=[];U=[]
    curl=rnd.uniform(.8,1.2); 
    def P(ro,th,under):
        D=R*(.86+.52*math.cos(th)+.055*math.sin(2*th+a)+.045*math.sin(5*th+b)+.02*math.sin(11*th+c)); rr=D*ro
        cc=.30+.70*(.5+.5*math.cos(th)); z=R*(.34*ro**.9-.56*curl*cc*ro**2.7)+R*.10*ro**3*math.sin(k*th+c)+R*.05*ro**4*math.sin(9*th+d)
        if under: z-=R*(.17*(1-ro)**1.3+.016+.03*(1-ro**6))
        return Vector((rr*math.cos(th),rr*math.sin(th),z))
    for un in(0,1):
        for i in range(nr):
            ro=(i/(nr-1))**.85
            for j in range(nt): th=2*math.pi*j/nt; V.append(P(max(ro,.01),th,un)); U.append((j/nt,ro))
    F=grid_faces(nr,nt)+grid_faces(nr,nt,off=nr*nt,flip=True); mi=[0]*((nr-1)*nt)+[1]*((nr-1)*nt)
    e0=(nr-1)*nt; e1=nr*nt+(nr-1)*nt
    for j in range(nt): q=(j+1)%nt; F.append((e0+j,e0+q,e1+q,e1+j)); mi.append(0)
    # stem
    sv=Vector(stem_vec); n=16; ns=9; off=len(V); up=Vector((0,0,1))
    for i in range(ns):
        t=i/(ns-1); p=sv*(1-t)+Vector((0,0,-R*.19)); p=p+Vector((-R*.18,0,0))*math.sin(t*math.pi)*.6; dd=(-sv).normalized(); o1=dd.orthogonal().normalized(); o2=dd.cross(o1); r=R*(.135+.05*(1-t)+.04*t**4)
        for j in range(n): an=2*math.pi*j/n; V.append(p+(o1*math.cos(an)+o2*math.sin(an))*r); U.append((j/n,t))
    g=grid_faces(ns,n,off=off); F+=g; mi+=[2]*len(g)
    base=sv+Vector((0,0,-R*.19)); V=[v-base for v in V]
    return mesh('cap%d'%seed,V,F,[m['cap'],m['gill'],m['stem']],uv=U,mi=mi)
def cluster(m,seed,N=11,size=.045,parent=None,loc=(0,0,0),yaw=0):
    """oyster cluster growing out along +x from loc. Returns list of (object, delay)."""
    rnd=random.Random(seed); e=obj(None,loc,(0,0,yaw),parent=parent); out=[]
    for i in range(N):
        u=i/(N-1); el=-.35+1.55*u+rnd.uniform(-.1,.1); az=rnd.uniform(-1,1)*(1.05-.4*u)+(.55 if i%2 else -.55)*(1-u*.5); R=size*(1.12-.62*u)*rnd.uniform(.8,1.15); L=size*(1.42-.25*u)*rnd.uniform(.9,1.15)
        dirv=Vector((math.cos(el)*math.cos(az),math.cos(el)*math.sin(az),math.sin(el)*.85)); yw=math.atan2(dirv.y,dirv.x); rz=Matrix.Rotation(-yw,3,'Z'); loc_d=rz@dirv*L
        me=cap_mesh(m,R,seed*100+i,-loc_d); o=obj(me,(0,0,0),(rnd.uniform(-.12,.12),rnd.uniform(-.10,.22)-.12*u,yw),parent=e); out.append((o,rnd.uniform(0,.35)+.25*u))
    return e,out
def bag_mesh(m,seed=0,r=.105,h=.34):
    prof=[]; 
    for i in range(70):
        t=i/69; z=h*t*1.24
        if t<.05: q=r*(.05+.95*math.sin(t/.05*math.pi/2)) if t<.05 else r*(.55+.45*math.sin(t/.05*math.pi/2))
        elif t<.74: q=r*(1+.035*math.sin(t*9+seed))
        elif t<.88: u=(t-.74)/.14; q=r*(1-.70*(u*u*(3-2*u)))
        else: q=r*(.30+.10*(t-.88)/.12)
        prof.append((q,z))
    sd=Vector((seed*3.1,1.7,.3))
    def fn(p,a,z):
        t=z/(h*1.24); n=noise.noise(Vector((p.x*16,p.y*16,z*7))+sd)*.0065+noise.noise(Vector((p.x*45,p.y*45,z*16))+sd)*.0022; f=ss(t,.62,.86); n+=f*.007*math.sin(a*13+seed+3*noise.noise(Vector((a,z*9,seed)))); d=Vector((p.x,p.y,0)).normalized(); return p+d*n
    return lathe(prof,m['bag'],110,'bag',fn)
def drops(m,ob_list,n,seed=1,rmin=.0006,rmax=.0022):
    """water beads on cap tops"""
    rnd=random.Random(seed); bpy.context.view_layer.update(); import bmesh
    b=bmesh.new(); bmesh.ops.create_icosphere(b,subdivisions=3,radius=1); me=bpy.data.meshes.new('drop'); b.to_mesh(me); b.free(); me.materials.append(m['water']); me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
    for _ in range(n):
        o=rnd.choice(ob_list); f=o.data.polygons[rnd.randrange(3*72,17*72)]; r=rnd.uniform(rmin,rmax)*rnd.random()**.5+.0003; d=obj(me,f.center+f.normal*r*.35,parent=o); d.rotation_mode='QUATERNION'; d.rotation_quaternion=f.normal.to_track_quat('Z','Y'); d.scale=(r,r,r*.72)
def shot(path): sc.render.filepath=path; bpy.ops.render.render(write_still=True)
