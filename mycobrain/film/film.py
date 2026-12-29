import os,sys; HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.dirname(HERE); sys.path.insert(0,HERE); WORK=os.environ.get("FILM_WORK",os.path.join(HERE,"work"))+"/"; [os.makedirs(WORK+d,exist_ok=True) for d in("tex","tts","fr","out","still","test")]; os.chdir(WORK)
import sys,time,json; from kit import *; import kit
R3=WORK; FPS=8
RATE=dict(A=8,B=8,C=8,D=8,E=12,F=8,G=24,H=8,I=8,J=8,K=8)
VO=json.load(open(R3+'tts/dur.json')); DUR={k:round((v+p)*FPS)/FPS for (k,v),p in zip(VO.items(),[1.5,.5,.8,.8,.7,.9,.7,.8,.6,.7,2.6])}
SHOTS={}
def shotdef(f): SHOTS[f.__name__]=f; return f
def join(obs,name):
    bpy.context.view_layer.update(); V=[];F=[];U=[];MI=[];off=0; mats_=obs[0].data.materials[:]
    for o in obs:
        me=o.data; mw=o.matrix_world; V+=[mw@v.co for v in me.vertices]; uv=[None]*len(me.vertices)
        for l,q in zip(me.loops,me.uv_layers[0].data): uv[l.vertex_index]=tuple(q.uv)
        U+=uv; F+=[tuple(off+i for i in p.vertices) for p in me.polygons]; MI+=[p.material_index for p in me.polygons]; off+=len(me.vertices)
    for o in obs: bpy.data.objects.remove(o)
    return mesh(name,V,F,mats_,uv=U,mi=MI)
def clusters(m,n=4,N=9,size=.042):
    out=[]
    for i in range(n): e,cs=cluster(m,20+i,N,size); out.append(join([o for o,_ in cs],'cl%d'%i))
    return out
def led(loc,L=1.2,rot=0,e=14,col=(.80,1,.93)):
    obj(box(.05,L,.03,MT['white'],.006),loc,(0,0,rot)); obj(box(.036,L-.04,.012,glow(col,e,'led'),.004),Vector(loc)-Vector((0,0,.02)),(0,0,rot))
def rack(m,x,y0,y1,z=(.25,.80,1.35,1.90),d=.42,bags=None,cls=None,rnd=None,face=1,only=None):
    for yy in np.arange(y0,y1+.01,1.45):
        for dx in(-d/2,d/2): obj(box(.035,.035,2.45,m['steel'],.004),(x+dx,yy,1.225))
    L=y1-y0
    for zz in z:
        for dx in(-d/2,d/2): obj(box(.03,L,.04,m['steel'],.004),(x+dx,(y0+y1)/2,zz-.02))
        for k in np.linspace(-d/2+.05,d/2-.05,5): obj(box(.012,L,.012,m['steel'],0),(x+k,(y0+y1)/2,zz-.007))
        y=y0+.16
        while y<y1-.1:
            if only is None or only(y,zz):
                o=obj(rnd.choice(bags),(x+rnd.uniform(-.02,.02),y,zz),(0,0,rnd.uniform(0,6.28)),rnd.uniform(.92,1.04))
                for q in range(rnd.choice((1,2,2))):
                    a=(0 if face>0 else math.pi)+rnd.uniform(-.9,.9); obj(rnd.choice(cls),(o.location.x+.095*math.cos(a),y+.095*math.sin(a),zz+rnd.uniform(.09,.24)),(0,0,a),rnd.uniform(.75,1.15))
            y+=rnd.uniform(.255,.30)
def fan(m,loc,rz=0,R=.30,blade=None):
    e=obj(None,loc,(0,0,rz)); r=R
    obj(box(.14,2.35*r,2.35*r,m['black'],.01),(-.10,0,0),parent=e); obj(box(.02,2.2*r,2.2*r,M('hole',col=(.004,.005,.006),rough=.9),0),(-.025,0,0),parent=e)
    obj(tube([(0,math.cos(a)*r*1.04,math.sin(a)*r*1.04) for a in np.linspace(0,2*math.pi,49)],.022,m['steel'],10,cap=False),parent=e)
    h=obj(None,(0,0,0),parent=e); bm=blade or M('blade',col=(.62,.65,.66),metal=1,rough=.3)
    obj(lathe([(.001,.05),(.03,.05),(.055,.03),(.06,-.03),(.001,-.03)],m['black'],24),(0,0,0),(0,math.pi/2,0),parent=h)
    for i in range(5):
        V=[];n1,n2=9,7
        for a in range(n1):
            ro=.05+(r*.93-.05)*a/(n1-1); wd=.05+.13*(a/(n1-1))**.7*r/.3
            for b in range(n2):
                q=(b/(n2-1)-.5); an=q*wd/ro*1.0 if ro>.09 else q*.9; V.append((-q*.07-.01+.02*q*q,ro*math.cos(an),ro*math.sin(an)))
        me=mesh('bl',V,grid_faces(n1,n2,False),bm); o=obj(me,(0,0,0),(2*math.pi*i/5,0,0),parent=h); s=o.modifiers.new('s','SOLIDIFY'); s.thickness=.004
    for q in(.35,.68,1.0): obj(tube([(.055,math.cos(a)*r*q,math.sin(a)*r*q) for a in np.linspace(0,2*math.pi,41)],.0035,m['steel'],6,cap=False),parent=e)
    for a in np.linspace(0,math.pi,7)[:-1]: obj(tube([(.055,-math.cos(a)*r,-math.sin(a)*r),(.055,math.cos(a)*r,math.sin(a)*r)],.0035,m['steel'],6),parent=e)
    return e,h
def spin(h,D,rate,fps,ang=None):
    n=int(D*fps)+3
    for k in range(-1,n):
        h.rotation_euler=((ang(k/fps/D) if ang else k*rate),0,0); h.keyframe_insert('rotation_euler',index=0,frame=k)
    for fc in h.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
        for q in fc.keyframe_points: q.interpolation='LINEAR'
    kit.sc.render.use_motion_blur=True; kit.sc.render.motion_blur_shutter=1. if not ang else .5
def probe(m,loc,s=1.,ledc=(.1,1,.55)):
    e=obj(None,loc,scale=s)
    for i in range(6): obj(lathe([(.012,.010),(.034,.004),(.036,.0),(.034,-.002),(.012,.004)],m['white'],40),(0,0,-.014*i),parent=e)
    obj(lathe([(.001,.034),(.018,.032),(.024,.02),(.024,.008),(.001,.008)],m['white'],40),parent=e); obj(lathe([(.001,0),(.014,0),(.014,-.085),(.010,-.095),(.001,-.095)],m['black'],24),parent=e)
    g=glow(ledc,30,'pled'); obj(lathe([(.001,.003),(.0025,.002),(.003,0),(.003,-.002)],g,12),(.0235,0,.017),(0,1.57,0),parent=e); obj(tube([(0,0,.03),(.002,0,.2),(-.01,.01,.6),(0,0,1.6)],.0035,m['rubber'],8),parent=e); return e,g
def screen_img(path,vals,alarm=False):
    from PIL import Image,ImageDraw,ImageFont
    im=Image.new('RGB',(900,560),(3,13,12)); d=ImageDraw.Draw(im); F=lambda s,b=1:ImageFont.truetype('/usr/share/fonts/truetype/liberation/LiberationSans-%s.ttf'%('Bold' if b else 'Regular'),s)
    d.text((44,30),'MycoBrain',font=F(46),fill=(225,255,245)); d.text((640,34),vals[0],font=F(42),fill=(110,240,190))
    if alarm: d.rounded_rectangle((36,120,864,300),24,fill=(190,38,20)); d.text((70,150),'Fan not moving air',font=F(66),fill=(255,240,230)); d.text((70,232),'Check power and belt',font=F(40,0),fill=(255,215,200))
    else:
        for i,(l,v,c) in enumerate(zip(('Temp','Humidity','CO2'),vals[1:4],((255,176,90),(90,190,255),(110,240,190)))): x=44+i*285; d.text((x,120),l,font=F(34,0),fill=(150,190,180)); d.text((x,160),v,font=F(74),fill=c)
    for i,(l,v,c) in enumerate(zip(('Fans','Mist','Cooler'),vals[4:],((90,190,255),(110,240,190),(255,176,90)))): y=340+i*68; d.text((44,y),l,font=F(38,0),fill=(200,230,222)); d.rounded_rectangle((230,y+8,850,y+38),14,fill=(16,44,40)); d.rounded_rectangle((230,y+8,230+620*v/100,y+38),14,fill=c)
    im.save(path)
def controller(m,loc,rz=0,s=1.,vals=('22:10','23.4','88%','854',24,49,30),alarm=False,e=2.2):
    E=obj(None,loc,(0,0,rz),s); obj(box(.09,.34,.44,m['white'],.022,seg=4),parent=E); obj(box(.01,.285,.20,m['black'],.006),(.043,0,.075),parent=E)
    p=R3+'tex/scr%d.png'%(1 if alarm else 0); screen_img(p,vals,alarm); q=M('scr',col=(0,0,0),rough=.12,coat=.5); im=q.n('TexImage'); im.image=bpy.data.images.load(p,check_existing=False); q.l(q.tc('UV'),im.inputs[0]); q.l(im.outputs[0],q.i('Emission Color')); q.set(emis=e)
    obj(mesh('scr',[(.0488,-.13,-.008),(.0488,.13,-.008),(.0488,.13,.158),(.0488,-.13,.158)],[(0,1,2,3)],q,False,uv=[(0,0),(1,0),(1,1),(0,1)]),parent=E)
    for i in range(4): obj(lathe([(.001,.004),(.004,.003),(.005,0)],glow((.1,1,.5),12,'l%d'%i),12),(.045,-.11+.035*i,-.10),(0,1.57,0),parent=E)
    obj(lathe([(.001,.035),(.024,.033),(.028,.024),(.026,.018),(.014,.016),(.014,0)],M('stop',col=(.62,.02,.015),rough=.3,coat=.4),32),(.045,.09,-.12),(0,1.57,0),parent=E); obj(lathe([(.001,.004),(.036,.004),(.038,0)],M('yel',col=(.8,.55,.03),rough=.4),32),(.045,.09,-.12),(0,1.57,0),parent=E)
    for y in(-.08,-.03,.03): obj(tube([(0,y,-.215),(0,y,-.27),(-.02,y*1.1,-.5),(-.03,y*1.1,-.9)],.008,m['rubber'],8),parent=E)
    return E
def leafcard(m,L,W,bend=.4,n=9,wav=.0,seed=0,mat=None,cup=.12):
    V=[];r=random.Random(seed);ph=r.uniform(0,6)
    for i in range(n):
        t=i/(n-1); w=W*math.sin(math.pi*min(1,t**.75*.97+.02))**.8
        for j in range(5): q=(j-2)/2; V.append((q*w,L*(t-bend*.35*t*t),L*(bend*(t-t*t*1.5))+cup*W*q*q+wav*math.sin(9*t+ph+q*5)*abs(q)))
    return mesh('leaf',V,grid_faces(n,5,False),mat or m['leaf'])
def setup(world_c=(.02,.03,.05),ws=.5,hero=False,spp=16):
    global MT; kit.sc=reset(1152,490,spp); globals()['sc']=kit.sc; world(world_c,ws); MT=mats(hero); return MT
def room(m,L=7.,W=3.0,H=2.75):
    obj(box(W,L,.1,m['floor'],0),(0,L/2-1,-.05)); 
    for x in(-W/2-.05,W/2+.05): obj(box(.1,L,H,m['wall'],0),(x,L/2-1,H/2))
    obj(box(W,.1,H,m['wall'],0),(0,L-1.05,H/2)); obj(box(W,L,.1,m['wall'],0),(0,L/2-1,H+.05))
def bagset(m): return [bag_mesh(m,i,.105,.33) for i in range(4)]
# ------------------------------------------------------------------ shots; each returns upd(u) with u in 0..1
def hut(m,loc,rz=0,s=1.,detail=True,winc=(1,.62,.28),e=9):
    E=obj(None,loc,(0,0,rz),s); w,d,h=4.2,3.2,2.5
    obj(box(w,.16,h,m['brick'],0),(0,d/2,h/2),parent=E); obj(box(.16,d,h,m['brick'],0),(-w/2,0,h/2),parent=E); obj(box(.16,d,h,m['brick'],0),(w/2,0,h/2),parent=E)
    for x,wd in((-1.55,1.1),(.62,1.5),(1.93,.35)): obj(box(wd,.16,h,m['brick'],0),(x,-d/2,h/2),parent=E)
    obj(box(.9,.16,.45,m['brick'],0),(-.57,-d/2,h-.22),parent=E); obj(box(.42,.16,.8,m['brick'],0),(1.55,-d/2,.4),parent=E); obj(box(.42,.16,.55,m['brick'],0),(1.55,-d/2,h-.27),parent=E)
    g=glow(winc,e,'win'); obj(box(.42,.02,1.15,g,0),(1.55,-d/2+.02,1.37),parent=E); obj(box(.86,.02,2.02,g,0),(-.57,-d/2+.9,1.02),parent=E)
    for y,ry in((-1.05,.36),(1.05,-.36)):
        o=obj(box(w+.9,2.45,.07,m['thatch'],.02),(0,y,h+.32),(ry,0,0),parent=E)
    for sx in(-1,1): obj(mesh('gab',[(sx*w/2,-d/2,h),(sx*w/2,d/2,h),(sx*w/2,0,h+.62)],[(0,1,2)],m['brick'],False),parent=E)
    if detail:
        for zz in(1.0,1.75): obj(box(.44,.05,.03,m['wood'],0),(1.55,-d/2-.05,zz),parent=E)
        obj(box(.05,.05,1.15,m['wood'],0),(1.55,-d/2-.05,1.37),parent=E)
        for x in(-1.04,-.10): obj(box(.07,.2,2.08,m['wood'],0),(x,-d/2,1.04),parent=E)
        obj(box(.86,.05,2.0,m['wood'],.01),(-1.40,-d/2-.42,1.0),(0,0,-1.25),parent=E)
    return E
def thatch(m):
    q=M('thatch',rough=.95); v=q.tc('Object',(.9,.35,.9)); q.l(q.mix(.55,triplanar(q,'straw',v),(.16,.10,.05)),q.i('Base Color')); q.bump(triplanar(q,'bagh',v,True),1.,.03); m['thatch']=q
def tree(m,loc,h=5,seed=0,n=420):
    r=random.Random(seed); obj(tube([(0,0,0),(.1,.05,h*.3),(-.05,.1,h*.62)],[.16,.12,.06],m['wood'],8),loc); V=[];F=[]
    for i in range(n):
        a,b=r.uniform(0,6.28),r.uniform(-.8,1.4); rr=h*.30*r.random()**.4; p=Vector((math.cos(a)*math.cos(b)*rr,math.sin(a)*math.cos(b)*rr,h*.72+math.sin(b)*rr*.8)); u=Vector((r.gauss(0,1),r.gauss(0,1),r.gauss(0,.5))).normalized(); w=u.orthogonal().normalized(); s=r.uniform(.10,.22); k=len(V); V+=[p-u*s,p+w*s*.45,p+u*s,p-w*s*.45]; F.append((k,k+1,k+2,k+3))
    obj(mesh('tree',V,F,m['leaf'],False),loc)
def banana(m,loc,s=1,seed=0):
    r=random.Random(seed); obj(tube([(0,0,0),(0,0,1.5)],[.11,.07],m['leaf'],10),loc,scale=s)
    for i in range(8): o=obj(leafcard(m,r.uniform(1.5,2.1),.24,.9,12,.03,i),Vector(loc)+Vector((0,0,1.4*s)),(r.uniform(.15,.7),0,6.28*i/8+r.uniform(-.3,.3)),s)
@shotdef
def A():
    m=setup(spp=16); world(s=1.25,sky=[(0,(.62,.30,.16)),(.07,(.52,.27,.22)),(.20,(.16,.16,.30)),(.6,(.03,.05,.15))]); thatch(m)
    hut(m,(0,0,0),.12,winc=(1,.50,.16),e=2.6); V=[];n=90
    for i in range(n):
        for j in range(n): x,y=(i/(n-1)-.5)*46,(j/(n-1))*46-10; V.append((x,y,noise.noise(Vector((x*.35,y*.35,0)))*.16+noise.noise(Vector((x*2,y*2,3)))*.03-.03))
    obj(mesh('g',V,grid_faces(n,n,False),m['earth']))
    for i,(x,y,h) in enumerate([(-5.5,4,6.5),(-8,7,7.5),(5.8,5.5,7),(9.5,9,8),(1,9,7),(-13,12,8),(14,14,9),(4.5,15,8)]): tree(m,(x,y,0),h,i,520)
    banana(m,(3.3,-1.2,0),1.05,1); banana(m,(3.9,.2,0),1.2,2); banana(m,(-3.1,-.6,0),.95,3)
    V=[];F=[];r=random.Random(5)
    for i in range(5200):
        x,y=r.uniform(-11,11),r.uniform(-9.5,8)
        if abs(x+.55-(y+1.6)*.12)<.75 and y<0 or(abs(x)<2.4 and -1.8<y<1.9): continue
        a,h=r.uniform(0,6.28),r.uniform(.08,.30); k=len(V); q=Vector((math.cos(a),math.sin(a),0))*.012; b=Vector((r.gauss(0,.07),r.gauss(0,.07),h)); p=Vector((x,y,-.03)); V+=[p-q,p+q,p+b]; F.append((k,k+1,k+2))
    obj(mesh('grass',V,F,m['leaf'],False)); banana(m,(-4.7,1.4,0),1.25,5)
    light('SUN',(6,-4,8),(0,0,0),2.6,(.45,.62,1),.02); light('AREA',(-.8,-1.35,1.6),(-1.4,-6,0),130,(1,.55,.22),.8); light('AREA',(1.8,-1.75,1.5),(2.6,-6,0),45,(1,.55,.22),.5)
    c=cam(32,3.2); return lambda u: look(c,lerp((-3.6,-12.2,1.05),(-1.9,-8.6,1.35),ss(u,-.15,1.15)),(-.1+.1*u,0,1.95),(-.5,-1.5,1))
def interior(m,L=6.2,cls=None,**k):
    room(m,L+1,3.0); rnd=random.Random(3); bg=bagset(m); cl=cls or clusters(m,4,8)
    rack(m,-1.02,-.6,L-.3,bags=bg,cls=cl,rnd=rnd,face=1); rack(m,1.02,-.6,L-.3,bags=bg,cls=cl,rnd=rnd,face=-1)
    for y in np.arange(.4,L,1.7): led((0,y,2.66),1.25,0,k.get('led',10)); light('AREA',(0,y,2.6),(0,y,0),k.get('e',26),k.get('col',(.82,1,.93)),.5)
    obj(tube([(0,-1,2.45),(0,L,2.45)],.013,M('pipe',col=(.05,.25,.55),rough=.3),10)); 
    for y in np.arange(.2,L,.8): obj(lathe([(.001,-.05),(.012,-.045),(.016,-.02),(.012,0)],m['steel'],12),(0,y,2.44))
    return bg,cl
@shotdef
def B():
    m=setup((.10,.12,.10),.7,spp=12); interior(m,e=40); e,h=fan(m,(0,6.05,1.9),-math.pi/2,.34); light('AREA',(.3,-1.3,1.2),(0,3,.9),34,(1,.66,.36),.9); probe(m,(.25,2.6,1.62),1.25)
    c=cam(30,2.); 
    spin(h,DUR['B'],1.17,RATE['B'])
    def f(u): look(c,lerp((.18,-.75,1.18),(-.05,1.15,1.42),ss(u,-.2,1.2)),lerp((-.12,3.2,1.22),(.1,4.6,1.45),u),lerp((-.8,1.0,1.2),(-.7,2.9,1.4),u))
    return f
def growset(hero=True,N=14):
    m=setup((.03,.05,.055),.55,hero,18); b=obj(bag_mesh(m,1),rot=(0,0,2.6)); e,cs=cluster(m,3,N,.047,loc=(.092,0,.145)); obj(bag_mesh(m,2),(-.06,.31,0)); obj(bag_mesh(m,4),(-.10,-.33,0)); cl=clusters(m,2,9); obj(cl[0],(.045,.31,.17)); obj(cl[1],(0,-.33,.13)); obj(box(.9,2.2,.02,m['steel']),(0,0,-.012))
    light('AREA',(.55,-.60,.72),(.12,0,.17),13,(1,.82,.60),.22); light('AREA',(-.35,.55,.62),(.12,0,.19),17,(.42,.85,1),.2); light('AREA',(.8,.5,.12),(.12,0,.17),1.8,(.55,.95,.85),.6); return m,b,cs
@shotdef
def C():
    m,b,cs=growset(); drops(m,[o for o,_ in cs],230,rmin=.0009,rmax=.0026); c=cam(66,2.4)
    def f(u):
        g=ss(u,-.02,.80)
        for o,d in cs: q=ss(g,d*.62,.52+d*.62); s=.10+.90*q; o.scale=(s,s,s*(.86+.14*q))
        look(c,lerp((.60,-.30,.23),(.55,-.10,.31),ss(u,-.1,1.1)),lerp((.13,0,.165),(.145,0,.180),u),lerp((.135,-.01,.16),(.175,-.02,.185),g))
    return f
@shotdef
def D():
    m=setup((.02,.035,.04),.5,spp=16); bg=bagset(m); cl=clusters(m,4,10); r=random.Random(2)
    rack(m,-.05,-1.4,1.5,z=(.62,1.17),bags=bg,cls=cl,rnd=r); p,g=probe(m,(.36,-.02,1.40),1.35)
    light('AREA',(.9,-.8,1.95),(.3,0,1.35),20,(1,.84,.64),.35); light('AREA',(.1,.9,1.9),(.35,0,1.35),20,(.4,.85,1),.35); light('AREA',(1.2,.6,1.1),(.3,0,1.3),3,(.6,1,.85),.6); c=cam(62,2.); q=g.i('Emission Strength')
    def f(u): q.default_value=4+90*max(0,math.sin(u*math.pi*7))**6; look(c,lerp((1.02,-.42,1.40),(.92,-.12,1.45),ss(u,-.2,1.2)),(.31,.03,1.385),(.36,-.02,1.40))
    return f
@shotdef
def E():
    m=setup((.012,.022,.026),.5,spp=16); obj(box(.1,4,3,m['wall'],0),(-.05,0,1.4)); controller(m,(.045,-.36,1.42),0,1.); Z=json.load(open(ROOT+'/results/trace.json'))['day']['brain']; net=json.load(open(ROOT+'/weights/controller.json'))
    return NET(m,Z,net)
def NET(m,Z,net):
    from net import layers; W,acts=layers(net,Z); N=[a.shape[1] for a in acts]; pos=[]
    for l,n in enumerate(N):
        col=5 if n>30 else (3 if n>3 else 1); rows=math.ceil(n/col); y=-.04+.205*l; pos.append([(.30+((i%col)-(col-1)/2)*.050,y+((i%col)-(col-1)/2)*.012,1.43+((i//col)-(rows-1)/2)*(.030 if n>30 else (.036 if n>3 else .10))*(-1)) for i in range(n)])
    q=bpy.data.materials.new('node'); q.use_nodes=True; t=q.node_tree; t.nodes.clear(); o=t.nodes.new('ShaderNodeOutputMaterial'); e=t.nodes.new('ShaderNodeEmission'); i=t.nodes.new('ShaderNodeObjectInfo'); t.links.new(i.outputs['Color'],e.inputs[0]); t.links.new(i.outputs['Alpha'],e.inputs[1]); tr=t.nodes.new('ShaderNodeBsdfTransparent'); mx=t.nodes.new('ShaderNodeMixShader'); mm=t.nodes.new('ShaderNodeMath'); mm.operation='MULTIPLY'; mm.use_clamp=True; mm.inputs[1].default_value=9.; t.links.new(i.outputs['Alpha'],mm.inputs[0]); t.links.new(mm.outputs[0],mx.inputs[0]); t.links.new(tr.outputs[0],mx.inputs[1]); t.links.new(e.outputs[0],mx.inputs[2]); t.links.new(mx.outputs[0],o.inputs[0])
    import bmesh; b=bmesh.new(); bmesh.ops.create_icosphere(b,subdivisions=2,radius=1); me=bpy.data.meshes.new('n'); b.to_mesh(me); b.free(); me.materials.append(q); me.polygons.foreach_set('use_smooth',[True]*len(me.polygons)); nodes=[[obj(me,p,scale=(.0075 if n>3 else .022)) for p in P] for P,n in zip(pos,N)]
    links=[]
    for l,w in enumerate(W):
        a=np.abs(w); th=np.sort(a.ravel())[-(120 if l<2 else 60)]; V=[]
        for j,i in zip(*np.where(a>=th)):
            p,r=Vector(pos[l][i]),Vector(pos[l+1][j]); me=tube([p.lerp(r,k/8)+Vector((.03*math.sin(math.pi*k/8)*math.sin(i*3+j),0,0)) for k in range(9)],(.0004+.0007*a[j,i]/a.max()),q,5,cap=False); V.append((obj(me),i,w[j,i]))
        links.append(V)
    light('AREA',(1.2,-1.2,2.2),(0,-.3,1.4),13,(1,.86,.70),.5); light('AREA',(.9,1.5,1.9),(0,.2,1.4),9,(.35,.8,1),.6); c=cam(44,2.8)
    G,Or=Vector((.05,1.,.48)),Vector((1.,.30,.04))
    def f(u):
        k=min(len(acts[0])-1,int(40+u*200)); ph=(u*5)%1
        for l,(A,ns) in enumerate(zip(acts,nodes)):
            for v,o in zip(A[k],ns): v=float(np.clip(v,-1,1)); cl=G if v>0 else Or; z=ss(u,.02+.05*l,.12+.05*l); o.color=(*cl,z*(.35+(2.2 if len(ns)>3 else 3.2)*abs(v)))
        for l,V in enumerate(links):
            z=ss(u,.06+.06*l,.2+.06*l); pu=math.exp(-((ph*3.6-.3-l)**2)*3.5)
            for o,i,w in V: a=abs(float(np.clip(acts[l][k][i],-1,1))); o.color=(*(G if w>0 else Or),z*(.10+.45*a+2.0*a*pu))
        look(c,lerp((1.75,-.60,1.50),(1.62,.16,1.46),ss(u,-.1,1.1)),lerp((0,-.06,1.42),(.05,.13,1.42),u),lerp((.1,-.36,1.45),(.3,.2,1.43),ss(u,.05,.35)))
    return f
def cooler(m,loc,rz=0):
    E=obj(None,loc,(0,0,rz)); obj(box(.24,.95,.31,m['white'],.03,seg=4),parent=E); obj(box(.02,.86,.05,m['black'],.004),(.115,0,-.10),parent=E); obj(box(.012,.88,.055,m['white'],.004),(.135,0,-.125),(0,.7,0),parent=E)
    for i in range(4): obj(box(.004,.86,.004,m['black'],0),(.121,0,.02+.03*i),parent=E)
@shotdef
def F():
    m=setup((.08,.11,.11),.7,spp=12); interior(m,5.4,led=9,e=30); c=cam(34,2.4); e,h=fan(m,(-.42,5.20,1.86),-math.pi/2,.33); e2,h2=fan(m,(.42,5.20,1.86),-math.pi/2,.33); cooler(m,(0,5.17,2.42),-math.pi/2)
    light('SPOT',(0,4.7,2.5),(0,1,1.0),150,(.55,.85,1),.25,ang=1.2)
    spin(h,DUR['F'],1.17,RATE['F']); spin(h2,DUR['F'],-1.17,RATE['F'])
    def f(u): look(c,lerp((.0,.9,1.52),(0,2.35,1.80),ss(u,-.2,1.2)),(0,5.2,1.88),(0,4.7,1.88))
    return f
@shotdef
def G():
    m=setup((.010,.016,.03),.5,spp=16); obj(box(.1,5,3.2,m['wall'],0),(-.05,0,1.5)); e,h=fan(m,(.12,0,1.9),0,.32); r=random.Random(4); bg=bagset(m); cl=clusters(m,3,9)
    rack(m,.62,-1.9,-.62,z=(1.15,1.70),bags=bg,cls=cl,rnd=r,face=1); okc=controller(m,(.045,.92,1.86),0,1.,vals=('22:55','23.6','89%','910',100,41,22),e=2.2); alc=controller(m,(.045,.92,1.86),0,1.,vals=('23:00','','','',100,41,22),alarm=True,e=2.6)
    k=light('AREA',(1.3,-1.1,2.6),(0,0,1.8),16,(.45,.68,1),.5); red=light('POINT',(.42,.62,2.32),(0,0,1.8),0,(1,.07,.03),.05); red2=light('AREA',(.9,1.5,1.9),(0,0,1.9),0,(1,.10,.04),.4); bc=glow((1,.05,.02),0,'beacon'); obj(lathe([(.001,.09),(.03,.085),(.042,.06),(.044,0)],bc,28),(.05,.60,2.30)); obj(lathe([(.05,.0),(.052,-.03),(.001,-.03)],m['black'],28),(.05,.60,2.30)); c=cam(42,2.4)
    def ang(u): x=max(0,min(1,(u+.04)/.46)); return 34*(x-x*x+x**3/3)
    spin(h,DUR['G'],0,RATE['G'],ang)
    def f(u):
        on=u>=.52
        for E_,h_ in((okc,on),(alc,not on)):
            for o_ in E_.children: o_.hide_render=h_
        al=ss(u,.50,.56)*(.55+.45*math.sin((u-.5)*42)); red.data.energy=26*al; red2.data.energy=34*al; bc.i('Emission Strength').default_value=26*al+.02
        look(c,lerp((1.75,-.45,1.80),(1.95,.55,1.90),ss(u,.1,1.1)),lerp((0,.0,1.90),(0,.42,1.93),ss(u,.25,.95)),lerp((.12,0,1.9),(.1,.75,1.9),ss(u,.5,.9)))
    return f
def phone_img(p):
    from PIL import Image,ImageDraw,ImageFont
    im=Image.new('RGB',(568,1192)); d=ImageDraw.Draw(im)
    for y in range(1192): t=y/1192; d.line((0,y,568,y),fill=(int(60-40*t),int(16+6*t),int(12+22*t)))
    F=lambda s,b=1:ImageFont.truetype('/usr/share/fonts/truetype/liberation/LiberationSans-%s.ttf'%('Bold' if b else 'Regular'),s)
    d.text((284,150),'23:00',font=F(150),fill=(255,238,226),anchor='mm'); d.text((284,260),'MycoTech',font=F(46,0),fill=(255,205,180),anchor='mm')
    d.rounded_rectangle((34,380,534,800),44,fill=(214,52,24)); d.text((74,420),'Fan has',font=F(84),fill='white'); d.text((74,510),'stopped',font=F(84),fill='white'); d.text((74,632),'Oyster room',font=F(50,0),fill=(255,226,212)); d.text((74,700),'Check power',font=F(50,0),fill=(255,226,212))
    d.rounded_rectangle((34,840,534,960),44,fill=(255,238,226)); d.text((284,900),'Open',font=F(58),fill=(150,30,12),anchor='mm'); im.save(p)
@shotdef
def H():
    m=setup((.012,.02,.05),.7,spp=18); obj(box(6,6,.1,m['earth'],0),(0,0,-.05)); obj(box(6,.12,3,m['wall'],0),(0,1.25,1.5)); 
    for sy in(-.45,.45): obj(tube([(-1.0,sy,.44),(1.0,sy,.44)],.03,m['wood'],12))
    for sx in(-1.0,1.0): obj(tube([(sx,-.45,.44),(sx,.45,.44)],.03,m['wood'],12)); [obj(lathe([(.03,0),(.045,.1),(.03,.2),(.045,.35),(.035,.52),(.001,.53)],m['wood'],16),(sx,sy,0)) for sy in(-.45,.45)]
    q=M('rope',col=(.55,.45,.30),rough=.9); [obj(tube([(x,-.45,.45),(x+.12,.45,.45)],.011,q,6)) for x in np.arange(-.98,.88,.045)]
    V=[];n1,n2=120,60
    for i in range(n1):
        x=-.52+1.50*i/(n1-1)
        for j in range(n2):
            y=-.47+.94*j/(n2-1); b=.21*math.exp(-((y-.02)/.20)**2)*(1.05*math.exp(-((x+.34)/.26)**2)+.92*math.exp(-((x-.08)/.24)**2)+.60*math.exp(-((x-.52)/.30)**2)+.42*math.exp(-((x-.86)/.12)**2)); z=.485+min(b,.29)+.016*noise.noise(Vector((x*7+y*5,y*9,1)))+.012*math.sin(34*(x*.5+y)+4*noise.noise(Vector((x*3,y*3,5))))*ss(b,.01,.12); z-=.12*ss(abs(y),.40,.47); V.append((x,y,z))
    bl=obj(mesh('blanket',V,grid_faces(n1,n2,False),m['cloth'])); k=m['cloth']; w=k.n('TexWave'); w.inputs['Scale'].default_value=5; k.l(k.tc('Object',(1,.0,0)),w.inputs[0]); k.l(k.ramp(w.outputs[1],[(0,(.38,.045,.035)),(.72,(.42,.06,.04)),(.80,(.80,.55,.20)),(.88,(.42,.06,.04))]),k.i('Base Color')); k.bump(img(k,'myc',k.tc('Object',(6,6,6)),True),.3,.003)
    pil=[]; 
    for i in range(24):
        for j in range(32): a,b=(i/23-.5)*math.pi,j/32*2*math.pi; cx,cy=math.copysign(abs(math.cos(b))**.55,math.cos(b)),math.copysign(abs(math.sin(b))**.55,math.sin(b)); pil.append((-.76+.20*math.cos(a)**.6*cx,.0+.31*math.cos(a)**.6*cy,.535+.075*math.sin(a)-(.028*math.exp(-((cx*.2)**2+(cy*.31)**2)*40) if a>0 else 0)))
    obj(mesh('pillow',pil,grid_faces(24,32),m['cloth2']))
    skin=M('skin',col=(.34,.17,.09),rough=.5,sss=.2,sssr=(1,.35,.2),ssss=.01); hair=M('hair',col=(.012,.010,.009),rough=.75,spec=.2); hair.bump(img(hair,'caph',hair.tc('Object',(9,3,9)),True),.9,.006)
    H_=obj(None,(-.74,.0,.665),(0,-.12,.0)); 
    def ell(rx,ry,rz,mat,loc,rot=(0,0,0)): o=obj(lathe([(max(.001,math.cos(a)),math.sin(a)) for a in np.linspace(-1.57,1.57,24)],mat,36),loc,rot,(rx,ry,rz),parent=H_); return o
    ell(.108,.088,.082,skin,(0,0,0)); ell(.112,.094,.088,hair,(-.012,-.022,.012)); ell(.020,.010,.030,skin,(.030,-.082,.012),(0,.3,0)); ell(.075,.055,.052,skin,(.12,0,-.035),(0,.3,0))
    st=obj(None,(-.93,-.86,0)); obj(lathe([(.001,.46),(.19,.46),(.2,.445),(.19,.43),(.001,.43)],m['wood'],40),parent=st); [obj(tube([(.13*math.cos(a),.13*math.sin(a),.44),(.17*math.cos(a),.17*math.sin(a),0)],.014,m['wood'],8),parent=st) for a in(.5,2.6,4.7)]
    ph=obj(None,(-.93,-.88,.548)); ph.rotation_euler=(1.27,0,-.22); obj(box(.078,.160,.009,m['black'],.004,seg=3),parent=ph); s=glow((1,.30,.10),0,'ph'); phone_img(R3+'tex/phone.png'); im=s.n('TexImage'); im.image=bpy.data.images.load(R3+'tex/phone.png'); s.l(s.tc('UV'),im.inputs[0]); s.l(im.outputs[0],s.i('Emission Color')); s.set(rough=.1); obj(mesh('ps',[(-.0355,-.0745,.0052),(.0355,-.0745,.0052),(.0355,.0745,.0052),(-.0355,.0745,.0052)],[(0,1,2,3)],s,False,uv=[(0,0),(1,0),(1,1),(0,1)]),parent=ph); obj(box(.10,.03,.05,m['wood'],.004),(-.93,-.852,.485),(0,0,-.22))
    obj(lathe([(.001,0),(.030,0),(.036,.045),(.038,.095),(.035,.095),(.033,.05),(.001,.04)],m['steel'],40),(-1.06,-.80,.46))
    pl=light('AREA',(-.90,-.97,.60),(-1.0,-2,.5),0,(1,.42,.18),.08); light('POINT',(1.9,-.2,1.2),(0,0,0),20,(1,.55,.22),.12); light('AREA',(.4,-1.6,2.6),(-.2,0,.5),40,(.36,.55,1),.6); light('AREA',(-2.0,.4,1.7),(-.6,0,.7),14,(.45,.62,1),.4); c=cam(40,2.2)
    def f(u):
        a=ss(u,.42,.50)*(.72+.28*math.sin(u*40)); s.i('Emission Strength').default_value=1.7*a+.004; pl.data.energy=5*a; bl.scale=(1,1,1+.012*math.sin(u*6.28*1.2))
        look(c,lerp((-1.34,-1.78,.70),(-1.20,-1.42,.635),ss(u,-.1,1.1)),lerp((-.66,-.30,.60),(-.84,-.86,.590),ss(u,-.1,1.0)),lerp((-.60,-.10,.62),(-.93,-.885,.55),ss(u,.18,.52)))
    return f
@shotdef
def I():
    m=setup((.62,.44,.28),.42,True,14); obj(box(2.4,1.6,.06,m['wood'],.008),(0,0,-.03)); w=m['wood']; w.set(rough=.8,spec=.12); w.l(w.mix(.85,img(w,'caph',w.tc('Object',(.55,4,1)),False),(.16,.075,.03),'MULTIPLY'),w.i('Base Color')); w.bump(img(w,'caph',w.tc('Object',(.55,4,1)),True),.3,.003)
    q=M('cane',col=(.30,.155,.05),rough=.5); 
    for i in range(15):
        z=.012+.0135*i; r=.165+.055*math.sin(i/14*1.35); P=[(math.cos(a)*(r+.0045*math.cos(a*22+(i%2)*math.pi)),math.sin(a)*(r+.0045*math.cos(a*22+(i%2)*math.pi)),z) for a in np.linspace(0,2*math.pi,221)]; obj(tube(P,.0072,q,6,cap=False))
    for a in np.linspace(0,2*math.pi,23)[:-1]: obj(tube([(math.cos(a)*(.165+.055*math.sin(k/6*1.35)),math.sin(a)*(.165+.055*math.sin(k/6*1.35)),.004+.20*k/6) for k in range(7)],.0055,q,6))
    obj(tube([(math.cos(a)*.222,math.sin(a)*.222,.208+.004*math.sin(a*30)) for a in np.linspace(0,2*math.pi,121)],.0115,q,8,cap=False)); cl=clusters(m,5,11,.050); r=random.Random(9)
    for i in range(20): a=i*2.4; d=.105*math.sqrt((i+.3)/20); obj(cl[i%5],(math.cos(a)*d,math.sin(a)*d,.135+.075*(1-(d/.12)**2)),(r.uniform(-.25,.25),r.uniform(-.75,-.35),a),r.uniform(.92,1.12))
    obj(cl[1],(.36,-.12,.012),(0,-.3,.4),1.1); obj(cl[3],(-.34,-.20,.012),(0,-.3,2.6),1.05); bg=bagset(m); rc=random.Random(1)
    for y in(1.6,): rack2=[obj(rc.choice(bg),(x,1.7,zz),(0,0,rc.uniform(0,6)),1.) for x in np.arange(-1.5,1.5,.29) for zz in(-.2,.35)]
    for zz in(-.21,.34): obj(box(3.2,.4,.03,m['steel']),(0,1.7,zz-.01))
    light('SUN',(-2.2,2.4,2.0),(0,0,.1),6.5,(1,.70,.40),.03); light('AREA',(.9,-1.1,1.0),(0,0,.15),9,(.80,.90,1),.9); c=cam(56,2.4)
    return lambda u: look(c,lerp((.62,-.98,.52),(.30,-1.02,.42),ss(u,-.1,1.1)),(-.10+.02*u,.02,.155),(0,-.10,.21))
def lettuce(L,W,seed,mat):
    r=random.Random(seed); a,b=r.uniform(0,6),r.uniform(0,6); n1,n2=22,17; V=[]
    for i in range(n1):
        t=i/(n1-1); w=W*(.16+.84*ss(t,.02,.62))*(1-max(0,(t-.62)/.38)**2.6)**.5+.0015
        for j in range(n2):
            q=(j-(n2-1)/2)/((n2-1)/2); e=max(abs(q)**2.5,t**7); ru=.0105*e*(math.sin(26*t+a+4*q)+.6*math.sin(47*t*q+b+9*q)); V.append((q*w*(1-.12*q*q),L*(t-.10*t*t)+.5*ru,.45*W*q*q*(1-.5*t)+L*(.10*t-.30*t**3)+ru+.0016*math.sin(18*q)*math.sin(20*t)))
    return mesh('let',V,grid_faces(n1,n2,False),mat)
@shotdef
def J():
    m=setup((.03,.05,.05),.6,True,16); soil=m['earth']; r=random.Random(6)
    def tray(y): obj(box(.36,.62,.10,m['white'],.012),(0,y,-.06)); V=[(x,yy+y,.0+.012*noise.noise(Vector((x*40,(yy+y)*40,0)))+.004*r.random()) for x in np.linspace(-.165,.165,40) for yy in np.linspace(-.295,.295,60)]; obj(mesh('soil',V,grid_faces(40,60,False),soil))
    for y in(-1.38,-.70,0,.70,1.38): tray(y)
    lm=M('let',rough=.38,coat=.15,sss=.25,sssr=(.6,1,.25),ssss=.006); v=lm.tc('Object'); lm.l(lm.mix(.35,(.20,.46,.06),lm.ramp(lm.noise(v,30,4),[(.3,(.10,.30,.03)),(.7,(.45,.72,.18))])),lm.i('Base Color')); LV=[lettuce(.105,.050,s,lm) for s in range(5)]
    for yc in(-1.38,-.70):
        for a in(-.085,.085):
            for b in(-.20,0,.20):
                for k in range(17): t=k/16; obj(LV[k%5],(a+r.uniform(-.004,.004),yc+b,.004),(.42+.95*t,0,k*2.4+r.uniform(-.2,.2)),(1.12-.52*t)*r.uniform(.9,1.1))
    pm=M('petal',rough=.42,sss=.35,sssr=(.6,.3,1),ssss=.006); u_=pm.tc('UV'); 
    V=[];n=14
    def petal(L,W):
        V=[];U=[]
        for i in range(n):
            t=i/(n-1); w=W*(math.sin(math.pi*min(1,(.06+.94*t)**.85))**.75)*(1 if t<.98 else .5)
            for j in range(7): q=(j-3)/3; V.append((q*w,L*(.06*t+.40*t**2.2)-.10*W*0+(-(q*q)*w*.55),L*(1.-.06*t)*t)); U.append((j/6,t))
        return mesh('pet',V,grid_faces(n,7,False),pm,uv=U)
    sx=pm.n('SeparateXYZ'); pm.l(u_,sx.inputs[0]); pm.l(pm.mix(.35,pm.ramp(sx.outputs['Y'],[(0,(.78,.62,.86)),(.3,(.46,.22,.74)),(1,(.34,.13,.66))]),img(pm,'caph',pm.tc('UV',(2,.4,1)))),pm.i('Base Color')); P1,P2=petal(.052,.0175),petal(.047,.0150); red=M('stig',col=(.72,.035,.012),rough=.5,sss=.2,sssr=(1,.2,.1),ssss=.003); yel=M('anth',col=(.85,.52,.05),rough=.6); gr=M('gr',col=(.05,.17,.035),rough=.5)
    for yc in(0,.70,1.38):
        for a in np.arange(-.13,.14,.052):
            for b in np.arange(-.25,.26,.056):
                if r.random()<.10: continue
                x,y=a+r.uniform(-.012,.012),yc+b+r.uniform(-.012,.012); h=r.uniform(.022,.045); op=r.uniform(.55,1.15); E=obj(None,(x,y,h),(r.uniform(-.16,.16),r.uniform(-.16,.16),r.uniform(0,6)),r.uniform(.9,1.15))
                for k in range(3): obj(P1,(0,0,0),(-.10-.34*(op-.5),0,k*2.094),parent=E); obj(P2,(0,0,0),(-.04-.25*(op-.5),0,k*2.094+1.047),parent=E)
                for k in range(3): an=k*2.094+.5; obj(tube([(0,0,0),(.004*math.cos(an),.004*math.sin(an),.026),(.016*math.cos(an),.016*math.sin(an),.046),(.026*math.cos(an),.026*math.sin(an),.050)],[.0006,.0007,.0010,.0014],red,6),parent=E); obj(tube([(.003*math.cos(an+1),.003*math.sin(an+1),.01),(.007*math.cos(an+1),.007*math.sin(an+1),.034)],[.0008,.0016],yel,6),parent=E)
                obj(tube([(0,0,-h),(0,0,.004)],.0022,M('pt',col=(.75,.66,.80),rough=.5) if 'pt' not in bpy.data.materials else bpy.data.materials['pt'],6),parent=E)
                for k in range(5): an=r.uniform(0,6.28); L=r.uniform(.05,.09); obj(tube([(0,0,-h),(.010*math.cos(an),.010*math.sin(an),L*.5-h),(.035*math.cos(an),.035*math.sin(an),L-h)],[.0015,.0014,.0004],gr,4),parent=E)
    light('AREA',(.55,-.5,.95),(0,0,.03),13,(1,.84,.62),.3); light('AREA',(-.75,.7,.55),(0,.1,.05),14,(.62,.72,1),.3); light('AREA',(-.7,-1.0,.55),(0,-.9,.03),12,(.75,1,.75),.3); light('AREA',(.5,-1.4,.9),(0,-1.,.03),10,(1,.88,.68),.3); c=cam(52,2.6)
    def f(u):
        k=ss(u,.18,.74); look(c,lerp((.52,-1.42,.235),(.46,.10,.165),k),lerp((.02,-.93,.035),(-.02,.38,.050),k),lerp((.09,-.96,.05),(.04,.26,.055),k))
    return f
@shotdef
def K():
    m=setup(spp=14); world(s=1.2,sky=[(0,(.72,.36,.17)),(.08,(.58,.31,.21)),(.25,(.18,.19,.32)),(.8,(.04,.07,.18))]); thatch(m); r=random.Random(8); V=[];n=80
    for i in range(n):
        for j in range(n): x,y=(i/(n-1)-.5)*110,(j/(n-1))*120-14; V.append((x,y,noise.noise(Vector((x*.12,y*.12,0)))*.5-.25))
    obj(mesh('g',V,grid_faces(n,n,False),m['earth'])); P=[]
    for i in range(6):
        for j in range(5):
            x=(j-2)*9.5+(i%2)*4+r.uniform(-1.3,1.3); y=2+i*9+r.uniform(-1.2,1.2); hut(m,(x,y,0),r.uniform(-.35,.35),1.,i<2,winc=(.10,1,.5) if (i+j)%3 else (1,.50,.16),e=2.4); P.append(Vector((x,y,3.2)))
            for q in range(2): tree(m,(x+r.choice((-1,1))*r.uniform(3.6,5),y+r.uniform(-2,4),0),r.uniform(3.5,5.5),i*50+j*7+q,170)
    ln=[]; 
    for a in range(len(P)):
        for b in sorted(range(len(P)),key=lambda k:(P[k]-P[a]).length)[1:4]:
            if b>a: p,q=P[a],P[b]; g=glow((.06,1,.5),0,'ln'); obj(tube([p.lerp(q,k/16)+Vector((0,0,1.5*math.sin(math.pi*k/16))) for k in range(17)],.016,g,5,cap=False)); ln.append((g,(p.y+q.y)/2))
    light('SUN',(30,60,14),(0,0,0),3.4,(1,.58,.30),.03); light('SUN',(-10,-20,30),(0,0,0),1.0,(.45,.62,1),.1); c=cam(34,11)
    def f(u):
        for g,y in ln: g.i('Emission Strength').default_value=1.7*ss(u,.08+y/140,.22+y/140)
        look(c,lerp((3,-9,4.2),(0,-15,14.),ss(u,-.1,1.05)),lerp((0,8,2.6),(0,22,.5),ss(u,0,1)),(0,14,1))
    return f
if __name__=='__main__':
    names=sys.argv[1]; mode=sys.argv[2]
    for n in names:
        t0=time.time(); f=SHOTS[n](); D=DUR[n]; c_=kit.sc.cycles; c_.samples=9; c_.adaptive_min_samples=6; c_.max_bounces=3; c_.diffuse_bounces=2
        if n=='E': c_.transparent_max_bounces=48
        if mode=='test':
            kit.sc.render.resolution_percentage=int(sys.argv[4]) if len(sys.argv)>4 else 50; kit.sc.cycles.samples=int(sys.argv[5]) if len(sys.argv)>5 else 8
            for u in [float(x) for x in sys.argv[3].split(',')]: t=time.time(); kit.sc.frame_set(round(u*D*RATE[n])); f(u); shot(R3+f'test/{n}_{int(u*100):03d}.png'); print('OK',n,u,'%.1fs build %.1f'%(time.time()-t,t-t0),flush=True)
        else:
            import os; FP=RATE[n]; N=round(D*FP)+1; os.makedirs(R3+f'fr/{n}',exist_ok=True)
            for k in range(N):
                p=R3+f'fr/{n}/{k:04d}.png'
                if os.path.exists(p) or (n=='G' and k>N*.46 and k%2): continue
                kit.sc.frame_set(k); f(k/FP/D); shot(p+'.tmp.png'); os.rename(p+'.tmp.png',p)
                if k%10==0: print('DONE',n,k,N,'%.0f'%(time.time()-t0),flush=True)
