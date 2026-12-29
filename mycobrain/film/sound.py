import os,sys; HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.dirname(HERE); sys.path.insert(0,HERE); WORK=os.environ.get("FILM_WORK",os.path.join(HERE,"work"))+"/"; [os.makedirs(WORK+d,exist_ok=True) for d in("tex","tts","fr","out","still","test")]; os.chdir(WORK)
import numpy as np, soundfile as sf, json
from scipy.signal import butter,sosfilt,fftconvolve,resample_poly
SR=48000; VO=json.load(open('tts/dur.json')); P=[1.5,.5,.8,.8,.7,.9,.7,.8,.6,.7,2.6]; D={k:round((v+p)*8)/8 for (k,v),p in zip(VO.items(),P)}
T0={};t=0
for k,v in D.items(): T0[k]=t; t+=v
TOT=t; N=int((TOT+.0)*SR); json.dump(dict(dur=D,start=T0,total=TOT),open('tts/time.json','w')); r=np.random.default_rng(3)
def filt(x,f,kind='low',o=2): return sosfilt(butter(o,np.array(f)/(SR/2),kind,output='sos'),x)
bus=np.zeros((N,2)); fx=np.zeros((N,2)); vo=np.zeros(N)
def add(b,x,at,g=1.,pan=0.):
    i=int(at*SR); 
    if i>=N: return
    if i<0: x=x[-i:]; i=0
    x=x[:N-i]; b[i:i+len(x),0]+=x*g*np.cos((pan+1)*np.pi/4)*1.41; b[i:i+len(x),1]+=x*g*np.sin((pan+1)*np.pi/4)*1.41
hz=lambda m:440*2**((m-69)/12)
def env(n,a,rl): e=np.ones(n); a=min(int(a*SR),n//2); q=min(int(rl*SR),n//2); e[:a]=np.sin(np.linspace(0,np.pi/2,a))**2; e[-q:]=np.cos(np.linspace(0,np.pi/2,q))**2; return e
def pad(m,L,cut=900):
    n=int(L*SR); tt=np.arange(n)/SR; x=np.zeros(n)
    for d in(-.07,.0,.06):
        ph=r.uniform(0,6.28); f=hz(m+d)*(1+.0012*np.sin(2*np.pi*4.6*tt+ph)*np.minimum(1,tt/2)); p=2*np.pi*np.cumsum(f)/SR
        for h in range(1,9): x+=np.sin(h*p+ph*h)/h**1.25*(1 if h%2 else .7)
    return filt(x,cut)*env(n,1.3,1.6)*.13
def bell(m,L=2.6,b=.6):
    n=int(L*SR); tt=np.arange(n)/SR; f=hz(m); return (np.sin(2*np.pi*f*tt+b*np.exp(-tt*5)*np.sin(2*np.pi*f*3.0*tt))*np.exp(-tt*2.3)+.35*np.sin(2*np.pi*2*f*tt)*np.exp(-tt*4))*np.minimum(1,tt/.004)*.2
def felt(m,L=3.):
    n=int(L*SR); tt=np.arange(n)/SR; f=hz(m); x=sum(np.sin(2*np.pi*f*h*(1+.0004*h*h)*tt)*np.exp(-tt*(1.4+.75*h))/h**1.6 for h in range(1,8)); return (x+filt(r.normal(size=n),900)*np.exp(-tt*60)*.25)*np.minimum(1,tt/.006)*.24
def sub(m,L): n=int(L*SR); tt=np.arange(n)/SR; return np.sin(2*np.pi*hz(m)*tt)*env(n,.25,.8)*.3
# chords per scene (root, notes); F major world, dark for the failure
CH=dict(A=[(41,(53,57,60,67))],B=[(38,(53,57,62,64))],C=[(46,(53,58,62,65)),(48,(52,55,60,67))],D=[(41,(53,57,60,67))],E=[(38,(50,57,60,65)),(46,(53,58,62,69))],F=[(48,(52,55,60,67))],G=[(38,(50,53,57,62)),(34,(50,53,56,62))],H=[(31,(50,55,58,62))],I=[(41,(53,57,60,69)),(48,(55,60,64,72)),(46,(58,62,65,74))],J=[(38,(53,57,62,69)),(46,(58,62,65,70))],K=[(41,(53,60,65,69,77))])
BPM=76; beat=60/BPM
for k,cs in CH.items():
    L=D[k]/len(cs); lift={'I':1.25,'J':1.1,'K':1.15,'G':.85,'H':.7}.get(k,.85)
    for i,(rt,no) in enumerate(cs):
        at=T0[k]+i*L
        for j,m in enumerate(no): add(bus,pad(m,L+1.4,650 if k in 'GH' else 1100 if k in 'IJK' else 850),at-.35,.62*lift,(j/len(no)-.4)*1.1)
        add(bus,sub(rt-0,L+.5),at-.1,.9*lift)
        if k=='G': continue
        n=0; tt=at+.05
        while tt<at+L-.1:
            seq=no+(no[1]+12,no[2]+12); m=seq[(n*2+n//4)%len(seq)]+(12 if k in 'EIJ' else 0)
            add(bus,(bell(m) if k in 'EDJ' else felt(m)),tt+r.normal(0,.006),(.62 if n%4 else .9)*lift*(.8 if k in 'AH' else 1),.5*np.sin(n*1.7)); n+=1; tt+=beat/(2 if k in 'EFIJ' else 1)
# pulse under failure and results
for q in np.arange(T0['G']+D['G']*.42,T0['H'],beat/2): n=int(.3*SR); tt=np.arange(n)/SR; add(bus,np.sin(2*np.pi*(46+30*np.exp(-tt*40))*tt)*np.exp(-tt*11),q,.36)
for q in np.arange(T0['I'],T0['K'],beat): n=int(.35*SR); tt=np.arange(n)/SR; add(bus,np.sin(2*np.pi*(48+40*np.exp(-tt*45))*tt)*np.exp(-tt*9),q,.36)
# ---- effects
def nz(L): return r.normal(size=int(L*SR))
L=D['A']+.8; x=np.zeros(int(L*SR)); tt=np.arange(len(x))/SR
for f,rate,ph in((4300,2.1,0),(4720,1.7,1.1),(3900,2.6,2.)): x+=np.sin(2*np.pi*f*tt)*(np.sin(2*np.pi*26*tt+ph)>.1)*np.clip(np.sin(2*np.pi*rate/2*tt+ph)*3,0,1)
add(fx,filt(filt(x,[3000,6500],'band'),5200)*env(len(x),.8,.9),0,.020,-.4); add(fx,filt(nz(L),500)*env(int(L*SR),1,.9),0,.25,.2)
def hum(L,f=48): n=int(L*SR); tt=np.arange(n)/SR; return (sum(np.sin(2*np.pi*f*h*tt+h)/h for h in(1,2,3,5))*.10+filt(filt(nz(L),700),90,'high')*.7)
for a,b,g in(('B','D',.10),('E','E',.035),('F','F',.15)): L=T0[b]+D[b]-T0[a]+.3; add(fx,hum(L)*env(int(L*SR),.4,.4),T0[a]-.1,g)
L=1.0*D['F']; x=filt(filt(nz(L),9000),3500,'high'); add(fx,x*env(len(x),.5,.8),T0['F']+.2,.085,.35)
for q in(.25,1.9): n=int(.5*SR); tt=np.arange(n)/SR; add(fx,(np.sin(2*np.pi*1760*tt)*np.exp(-tt*16)+.5*np.sin(2*np.pi*2637*np.maximum(tt-.07,0))*(tt>.07)*np.exp(-np.maximum(tt-.07,0)*14)),T0['D']+q,.10,.2)
for i in range(22): n=int(.09*SR); tt=np.arange(n)/SR; add(fx,np.sin(2*np.pi*hz(84+[0,3,7,10,12][i%5])*tt)*np.exp(-tt*55),T0['E']+.4+i*.27+r.uniform(-.03,.03),.05,r.uniform(-.7,.7))
# fan spins down over the first 42% of G
L=D['G']*.46; n=int(L*SR); u=np.linspace(0,1,n); f=52*(1-u)**1.15+3; p=2*np.pi*np.cumsum(f)/SR; x=(np.sin(p)+.6*np.sin(2*p)+.4*np.sin(5*p)*.6)*.22+filt(nz(L),900)[:n]*(.9*(1-u)**1.4)*(.65+.35*np.sin(p/2)); add(fx,x*env(n,.05,.3),T0['G'],.17)
n=int(1.4*SR); tt=np.arange(n)/SR; add(fx,np.sin(2*np.pi*(38+26*np.exp(-tt*9))*tt)*np.exp(-tt*3.2),T0['G']+D['G']*.43,.36)
for i in range(3):
    for j,m in enumerate((81,76)): n=int(.34*SR); tt=np.arange(n)/SR; add(fx,(np.sin(2*np.pi*hz(m)*tt)+.3*np.sin(4*np.pi*hz(m)*tt))*np.exp(-tt*8)*np.minimum(1,tt/.004),T0['G']+D['G']*.52+i*.86+j*.19,.085,.4)
for q in(0,.14): n=int(.10*SR); tt=np.arange(n)/SR; add(fx,(np.sin(2*np.pi*165*tt)+.5*np.sin(2*np.pi*330*tt))*np.sin(np.pi*tt/.10)**.5,T0['H']+D['H']*.45+q,.16)
for m,q in((84,.0),(88,.12),(91,.24)): add(fx,bell(m,1.6,.3),T0['H']+D['H']*.45+q,.5,.1)
L=D['I']; # morning birds
for i in range(11): 
    at=T0['I']+r.uniform(0,L*.75); f0=r.uniform(3000,4600)
    for j in range(r.integers(2,5)): n=int(.085*SR); tt=np.arange(n)/SR; add(fx,np.sin(2*np.pi*(f0*tt+r.uniform(-9000,9000)*tt*tt))*np.sin(np.pi*tt/.085)**2,at+j*.11,.022,r.uniform(-.8,.8))
def whoosh(at,L=1.3,g=.16): x=filt(filt(nz(L),2200),250,'high'); e=np.sin(np.linspace(0,np.pi,len(x)))**3; add(fx,x*e,at-L*.55,g)
for k in 'CEIK': whoosh(T0[k])
add(bus,bell(89,4),T0['K']+D['K']-2.9,.7,.1); add(bus,bell(81,4),T0['K']+D['K']-2.9,.6,-.2)
# voice
for k in D:
    a,s=sf.read(f'tts/{k}.wav'); a=resample_poly(a,2,1); a=filt(a,75,'high'); a=a+.22*filt(a,190)+.16*filt(a,3200,'high'); at=T0[k]+(.95 if k=='A' else .55 if k=='K' else .32); i=int(at*SR); a=a[:N-i]; vo[i:i+len(a)]+=a
rms=np.sqrt(np.mean(vo[np.abs(vo)>.01]**2)); vo*=.125/rms; vo=np.tanh(vo*1.25)/1.25
# reverb
n=int(2.6*SR); tt=np.arange(n)/SR; IR=np.stack([filt(r.normal(size=n),5200)*np.exp(-tt*2.6)*np.minimum(1,tt/.012) for _ in(0,1)],1); IR/=np.sqrt((IR**2).sum(0)); wet=np.stack([fftconvolve(bus[:,c],IR[:,c])[:N] for c in(0,1)],1); vw=np.stack([fftconvolve(vo,IR[:,c])[:N] for c in(0,1)],1)
mus=bus*.55+wet*.42; mus*=.075/np.sqrt(np.mean(mus**2))
e=np.maximum(0,fftconvolve(np.abs(vo),np.ones(int(.35*SR))/int(.35*SR),'same')); duck=1-.52*np.clip(e/.05,0,1)
out=mus*duck[:,None]+fx*(.55+.45*duck[:,None])*1.0+vo[:,None]*1.0+vw*.045
f=np.ones(N); a=int(.5*SR); f[:a]=np.linspace(0,1,a); b=int(1.6*SR); f[-b:]*=np.cos(np.linspace(0,np.pi/2,b))**2; out*=f[:,None]; out*=.89/np.abs(out).max(); sf.write('sound.wav',out,SR,subtype='PCM_16'); sf.write('voice_only.wav',vo,SR); print(D,TOT)
