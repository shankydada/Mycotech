import os,sys; HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.dirname(HERE); sys.path.insert(0,HERE); WORK=os.environ.get("FILM_WORK",os.path.join(HERE,"work"))+"/"; [os.makedirs(WORK+d,exist_ok=True) for d in("tex","tts","fr","out","still","test")]; os.chdir(WORK)
import numpy as np; from PIL import Image, ImageDraw, ImageFilter; import random
rng=np.random.default_rng(4)
def fbm(n,b=2.2,ax=1.,ay=1.,seed=0,lo=1):
    r=np.random.default_rng(seed); f=np.fft.fft2(r.normal(size=(n,n))); fx=np.fft.fftfreq(n)*n; k=np.sqrt((fx[None]*ax)**2+(fx[:,None]*ay)**2); k[k<lo]=1e9; x=np.fft.ifft2(f/k**(b/2)).real; x=(x-x.mean())/x.std(); return np.clip(x*.18+.5,0,1)
def ramp(x,st):
    P=[s[0] for s in st]; return np.stack([np.interp(x,P,[s[1][c] for s in st]) for c in range(3)],-1)
def save(a,n): Image.fromarray((np.clip(a,0,1)*255).astype('uint8')).save('tex/'+n+'.png')
N=1536
# straw: thousands of shaded strokes
im=Image.new('RGB',(N,N),(38,24,12)); h=Image.new('L',(N,N),0); d=ImageDraw.Draw(im); g=ImageDraw.Draw(h); R=random.Random(1)
for i in range(5200):
    x,y=R.uniform(-60,N+60),R.uniform(-60,N+60); a=R.gauss(1.2,.9); L=R.uniform(18,110); w=R.uniform(3,10); dx,dy=np.cos(a)*L/2,np.sin(a)*L/2; k=.25+.75*i/5200; b=R.uniform(.55,1.1)*k; c=(int(205*b),int(160*b*R.uniform(.9,1.05)),int(84*b*R.uniform(.8,1.15)))
    for ox in(0,N,-N):
        d.line((x-dx+ox,y-dy,x+dx+ox,y+dy),fill=c,width=int(w)); d.line((x-dx+ox-w*.25,y-dy-w*.25,x+dx+ox-w*.25,y+dy-w*.25),fill=tuple(min(255,int(q*1.28)) for q in c),width=max(1,int(w*.3))); g.line((x-dx+ox,y-dy,x+dx+ox,y+dy),fill=int(255*k),width=int(w))
im.filter(ImageFilter.GaussianBlur(.7)).save('tex/straw.png'); H=np.asarray(h.filter(ImageFilter.GaussianBlur(1.6)))/255.
my=ramp(fbm(N,1.7,seed=2,lo=5),[(.2,(.70,.64,.53)),(.5,(.88,.84,.76)),(.8,(.97,.95,.90))]); th=fbm(N,1.1,seed=7,lo=30); save(my*(.88+.24*th[...,None]),'myc')
save(np.clip((fbm(N,2.3,seed=3,lo=2)-.5)*1.25+.5+.12*(1-H),0,1),'mask'); save(.55*H+.45*fbm(N,1.5,seed=5,lo=8),'bagh')
# plastic wrinkles
w=1-np.abs(fbm(N,2.4,1.,.33,seed=11,lo=3)*2-1); save(w**2.2,'wrink')
# cap: v = radius, u = angle. fibrous streaks
s=fbm(1024,1.5,.35,6,seed=8,lo=5); s2=fbm(1024,1.8,seed=9,lo=5); v=np.linspace(0,1,1024)[::-1,None]*np.ones((1,1024))
base=ramp(v+.06*(s-.5),[(0,(.55,.43,.32)),(.2,(.36,.265,.19)),(.55,(.50,.385,.28)),(.85,(.70,.585,.455)),(.97,(.85,.76,.63)),(1,(.92,.86,.75))]); save(base*(.72+.56*(.65*s+.35*s2))[...,None],'cap'); save(.6*s+.4*s2,'caph')
u=np.arange(1024)/1024; gl=.5+.5*np.sin(2*np.pi*92*(u[None]+.0022*np.sin(v*9+u*40))); gl=gl**.7; save(ramp(gl*.8+.2*s2,[(0,(.30,.22,.15)),(.5,(.74,.64,.51)),(1,(.95,.89,.79))]),'gill'); save(gl,'gillh')
save(ramp(fbm(1024,2.2,seed=20,lo=1),[(.2,(.25,.32,.29)),(.5,(.37,.44,.40)),(.8,(.50,.55,.50))])*(.9+.2*fbm(1024,1.2,seed=21,lo=20)[...,None]),'wall'); save(fbm(1024,1.6,seed=22,lo=4),'wallh')
save(ramp(fbm(1024,2.0,seed=23,lo=1),[(.2,(.055,.058,.056)),(.8,(.17,.17,.16))]),'floor'); save(np.clip((fbm(1024,2.3,seed=24,lo=1)-.42)*2.2,.05,.62),'floorr')
# brick, earth, cloth weave, leaf
bw,bh=128,48; B=np.zeros((1536,1536,3)); BH=np.zeros((1536,1536)); n=fbm(1536,1.6,seed=30,lo=4)
yy,xx=np.mgrid[0:1536,0:1536]; row=yy//bh; xo=(xx+(row%2)*bw//2)%1536; col=xo//bw; tone=rng.uniform(.7,1.15,(40,20))[row,col]; mort=((yy%bh)<6)|((xo%bw)<6); B=np.stack([.52*tone,.22*tone,.13*tone],-1)*(.7+.6*n[...,None]); B[mort]=np.array([.36,.33,.29])*(.7+.6*n[mort][:,None]); BH=np.where(mort,0,.7+.3*n); save(B,'brick'); save(np.asarray(Image.fromarray((BH*255).astype('uint8')).filter(ImageFilter.GaussianBlur(2)))/255.,'brickh')
save(ramp(fbm(1024,1.7,seed=31,lo=3),[(.2,(.07,.045,.028)),(.8,(.26,.17,.10))]),'earth'); save(fbm(1024,1.3,seed=32,lo=6),'earthh')
