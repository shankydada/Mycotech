"""comp.py SHOT...  -> out/SHOT.mp4 (1920x1080, 24 fps, graded, with graphics and subtitles)"""
"""comp.py SHOT...  -> out/SHOT.mp4 (1920x1080, 24 fps, graded, with graphics and subtitles)"""
import sys,json,subprocess as sp,numpy as np,os
from PIL import Image,ImageDraw,ImageFont,ImageFilter
R=WORK; T=json.load(open(R+'tts/time.json')); VO=json.load(open(R+'tts/dur.json'))
RATE=dict(A=8,B=8,C=8,D=8,E=12,F=8,G=24,H=8,I=8,J=8,K=8); W,H=1920,1080; PH=818; Y0=(H-PH)//2-18
SUB=dict(A="Every night, in small village rooms, mushrooms are growing.",B="They need warmth, moisture and fresh air. All in balance.",C=["Get it right, and a cluster like this opens in days.","Get it wrong for one night, and the crop can be lost."],D="MycoTech reads the air where the crop breathes.",E=["A small AI, trained in thousands of simulated rooms,","makes a new decision every five minutes."],F="Mist. Cooling. Fresh air. It plans all three together.",G=["In our simulated night, a fan fails at ten.","By eleven, the AI knows which one."],H="So the grower sleeps, and wakes only when it matters.",I=["Across 552 simulated crops, it kept the climate right","14 to 20 points more often than sensor rules."],J=["Tomorrow, the same brain can learn new crops.","Fresh greens. And one day, saffron."],K="MycoTech. The grow room that looks after itself.")
FN='/usr/share/fonts/truetype/liberation/LiberationSans-%s.ttf'; F=lambda s,b=1:ImageFont.truetype(FN%('Bold' if b else 'Regular'),s)
def ss(x,a,b): x=min(1,max(0,(x-a)/(b-a))); return x*x*(3-2*x)
def layer(draw):
    im=Image.new('RGBA',(W,H),(0,0,0,0)); draw(ImageDraw.Draw(im)); a=im.getchannel('A'); sh=Image.new('RGBA',(W,H),(2,10,8,0)); sh.putalpha(a.filter(ImageFilter.GaussianBlur(9)).point(lambda v:min(255,int(v*1.1)))); sh.alpha_composite(im); x=np.asarray(sh,np.float32)/255; ys=np.nonzero(x[...,3].max(1))[0]; y0,y1=ys[0],ys[-1]+1; return y0,y1,x[y0:y1,:,:3]*x[y0:y1,:,3:],x[y0:y1,:,3:]
MI,AM,WH,SO,CO,SK=(93,240,192),(255,176,102),(244,251,247),(175,203,193),(255,120,90),(124,200,255)
def gfx(n,D):
    G=[]  # (layer,t_in,t_out,dy)
    v0={'A':.95,'K':.55}.get(n,.32); s=SUB[n]; s=[s] if isinstance(s,str) else s; tot=sum(map(len,s)); t=v0
    if n!='K':
        for i,q in enumerate(s):
            L=VO[n]*len(q)/tot; G.append((layer(lambda d,q=q:d.text((W/2,H-62),q,font=F(38,0),fill=WH,anchor='mm')),t,t+L-.06 if i<len(s)-1 else min(D-.08,t+L+.3),0,.12)); t+=L
    B=Y0+PH
    def big(a,b,x=120,y=None,c=MI,s1=112,s2=38): y=y or B-250; return layer(lambda d:(d.text((x,y),a,font=F(s1),fill=c),d.text((x+4,y+s1*1.16),b,font=F(s2,0),fill=WH)))
    if n=='D':
        for i,(a,b,c) in enumerate((('23.4 °C','temperature',AM),('88%','humidity',SK),('854 ppm','CO₂',MI))): G.append((big(a,b.replace('₂','2'),120,Y0+120+i*205,c,84,34),.45+i*.38,D,18,.35))
    if n=='E': G.append((layer(lambda d:(d.text((1000,B-96),'Our real trained network: 6,019 weights',font=F(36),fill=MI),)),1.4,D,14,.4))
    if n=='F':
        for i,(a,c) in enumerate((('Mist',SK),('Cooling',MI),('Fresh air',AM))): G.append((layer(lambda d,a=a,i=i,c=c:d.text(((430,960,1490)[i],B-105),a,font=F(72),fill=c,anchor='mm')),.32+[0,.62,1.25][i],D,18,.25))
    if n=='G': G+=[(big('22:00','Fan stops',120,Y0+70,CO,112,40),1.5,3.35,14,.3),(big('23:00','AI names the failed fan',120,Y0+70,MI,112,40),3.55,D,14,.3)]
    if n=='I': G.append((layer(lambda d:(d.text((90,Y0+70),'+14 to 20',font=F(92),fill=MI),*[d.text((94,Y0+186+k*48),q,font=F(37,0),fill=WH) for k,q in enumerate(('points more time in','the right climate than','sensor rules,','in simulation'))])),3.9,D,20,.45))
    if n=='J': G+=[(big('Fresh greens','Microgreens and leafy vegetables',120,Y0+60,MI,92,38),.6,2.55,14,.35),(big('Saffron','One day',120,Y0+60,(214,170,255),92,38),3.7,D,14,.35)]
    if n=='K':
        G+=[(layer(lambda d:d.text((W/2,H/2-60),'MycoTech',font=F(190),fill=WH,anchor='mm')),.55,D+9,0,.7),(layer(lambda d:d.text((W/2,H/2+78),'The grow room that looks after itself',font=F(54,0),fill=MI,anchor='mm')),1.5,D+9,0,.6),(layer(lambda d:(d.text((W/2,H-78),'Next step: a supervised pilot in a real room',font=F(36,0),fill=WH,anchor='mm'),d.text((W/2,H-32),'3D animation. All performance figures are from simulation, not from a farm',font=F(24,0),fill=SO,anchor='mm'))),2.6,D+9,0,.5)]
    return G
def tile(seed,n=1024):
    r=np.random.default_rng(seed); f=np.fft.fft2(r.normal(size=(n,n))); k=np.hypot(np.fft.fftfreq(n)[:,None]*n*1.7,np.fft.fftfreq(n)[None]*n); k[k<2]=1e9; x=np.fft.ifft2(f/k**1.75).real; x=(x-x.mean())/x.std(); return np.clip(x*.25+.4,0,1).astype(np.float32)
def _fit(v): return np.polyfit(np.arange(7)*.625,np.array(v,float)*1920/908.5,2)
FAN=[(_fit([368,363,360,353,347,339,333]),_fit([72,74,79,82,88,93,100])),(_fit([540,544,549,554,561,568,575]),_fit([72,74,79,82,88,93,100]))]
def spin(a,t):
    """Turn the still rotor into a turning one: keep the grille, blur the blades around the hub, add a moving sweep."""
    from scipy.ndimage import median_filter,gaussian_filter1d
    a=a.copy(); cy=250.5*1920/908.5-Y0
    for j,(fx,fr_) in enumerate(FAN):
        cx=np.polyval(fx,t); R0=np.polyval(fr_,t)*.90; r0=int(R0)+3; x0,y0=int(cx)-r0,int(cy)-r0; P=a[y0:y0+2*r0,x0:x0+2*r0]
        yy,xx=np.mgrid[0:P.shape[0],0:P.shape[1]]; dx,dy=xx+x0-cx,yy+y0-cy; rad=np.hypot(dx,dy); th=np.arctan2(dy,dx)
        soft=median_filter(P,size=(11,11,1)); grille=np.clip(P-soft-.012,0,1); b=np.minimum(rad.astype(int),r0*2)
        cnt=np.bincount(b.ravel())+1e-6; base=np.stack([gaussian_filter1d(np.bincount(b.ravel(),soft[...,c].ravel())/cnt,3)[b] for c in range(3)],-1)
        ph=5*(th-(1 if j else -1)*t*6.2); m=1+(.20*np.cos(ph)+.10*np.cos(ph*.4+1))*np.clip(rad/R0*1.6-.25,0,1); w=np.clip((R0-rad)/4,0,1)[...,None]
        a[y0:y0+2*r0,x0:x0+2*r0]=P*(1-w)+(base*m[...,None]+grille)*w
    return a
def comp(n):
    D=T['dur'][n]; N=round(D*24); fr=RATE[n]; d=R+'fr/'+n; mid=R+f'out/{n}_i.mp4'; os.makedirs(R+'out',exist_ok=True)
    have=sorted(int(f[:4]) for f in os.listdir(d) if f.endswith('.png') and 'tmp' not in f)
    if n=='G':
        # the second half was rendered on every other frame: fill the gaps with motion-tracked frames
        g=R+'out/G/'; os.makedirs(g+'in',exist_ok=True); gap=[k for k in range(max(have)+1) if k not in have]; a=gap[0]-1
        for k in have:
            if not os.path.exists(g+f'{k:04d}.png'): os.symlink(f'{d}/{k:04d}.png',g+f'{k:04d}.png')
            if k>=a and not os.path.exists(g+f'in/{(k-a)//2:04d}.png'): os.symlink(f'{d}/{k:04d}.png',g+f'in/{(k-a)//2:04d}.png')
        sp.run(['ffmpeg','-v','error','-y','-framerate','12','-i',g+'in/%04d.png','-vf','minterpolate=fps=24:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1:scd=none',g+'t%04d.png'],check=True)
        for k in gap:
            t=g+f't{k-a+1:04d}.png'; os.replace(t,g+f'{k:04d}.png') if os.path.exists(t) else Image.open(f'{d}/{k-1:04d}.png').save(g+f'{k:04d}.png')
        d=R+'out/G'
    vf=('' if fr==24 else 'minterpolate=fps=24:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1:scd=none,')+f'tpad=stop_mode=clone:stop_duration=2,scale={W}:{PH}:flags=lanczos,unsharp=5:5:.45'
    p=sp.Popen(['ffmpeg','-v','error','-framerate',str(fr),'-i',d+'/%04d.png','-vf',vf,'-frames:v',str(N),'-f','rawvideo','-pix_fmt','rgb24','-'],stdout=sp.PIPE)
    o=sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','24','-i','-','-c:v','libx264','-preset','medium','-crf','14','-pix_fmt','yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-vf','scale=out_color_matrix=bt709:out_range=tv',R+f'out/{n}.mp4'],stdin=sp.PIPE)
    G=gfx(n,D); yy,xx=np.mgrid[0:PH,0:W].astype(np.float32); vig=(1-.36*np.clip(((xx/W-.5)**2*1.5+(yy/PH-.5)**2*1.3)*2.1,0,1))[...,None]; r=np.random.default_rng(5); gr=[r.normal(0,.0085,(PH,W,1)).astype(np.float32) for _ in range(6)]
    fog={'F':(.30,(.80,.93,1.)),'B':(.10,(.75,1.,.9)),'A':(.10,(.75,.70,.9)),'G':(.05,(.7,.8,1.))}.get(n); tl=tile(3) if fog else None; tl2=tile(9) if fog else None
    fly=[(r.uniform(.03,.97),r.uniform(.50,.93),r.uniform(0,6.3),r.uniform(.5,1.4),r.uniform(1.5,3.2)) for _ in range(26)] if n=='A' else []
    dust=[(r.uniform(0,1),r.uniform(0,1),r.uniform(0,6.3),r.uniform(.2,.8),r.uniform(1.2,3.4)) for _ in range(34)] if n in 'CDIJH' else []
    for i in range(N):
        b=p.stdout.read(W*PH*3)
        if len(b)<W*PH*3: raise SystemExit(f'{n}: short at {i}/{N}')
        t=i/24; u8=np.frombuffer(b,np.uint8).reshape(PH,W,3); a=u8.astype(np.float32)/255
        if n=='F': a=spin(a,t)
        if fog:
            k,c=fog; s=np.roll(tl,(int(-t*26),int(t*44)),(0,1))[:PH//2+1,:W//2]; s2=np.roll(tl2,(int(t*15),int(-t*31)),(0,1))[:PH//2+1,:W//2]; m=np.asarray(Image.fromarray((s*s2*2.1*255).clip(0,255).astype(np.uint8)).resize((W,PH),Image.BILINEAR),np.float32)/255; g=ss(t,.2,1.5) if n=='F' else 1; g2=(.35+.65*(1-yy/PH)) if n=='F' else (yy/PH)**2 if n=='A' else 1; m=(m*k*g*g2)[...,None]; a=1-(1-a)*(1-m*np.array(c,np.float32))
        for lst,col,al in ((fly,(1,.86,.35),.95),(dust,(1,.93,.80),.32)):
            for x,y,ph,sp_,rad in lst:
                px,py=(x+.02*np.sin(t*sp_+ph)+(.004*t if lst is dust else 0))%1*W,(y+.018*np.cos(t*sp_*1.3+ph*2)-(.008*t if lst is dust else 0))%1*PH; q=int(rad*7); x0,y0=int(px)-q,int(py)-q
                if x0<0 or y0<0 or x0+2*q>=W or y0+2*q>=PH: continue
                g=np.exp(-((xx[y0:y0+2*q,x0:x0+2*q]-px)**2+(yy[y0:y0+2*q,x0:x0+2*q]-py)**2)/(2*rad*rad)); f=al*(.5+.5*np.sin(t*sp_*2.2+ph*3))**(2 if lst is fly else 1); w=a[y0:y0+2*q,x0:x0+2*q]; w[:]=1-(1-w)*(1-(g*f)[...,None]*np.array(col,np.float32))
        lum=np.clip(a-.62,0,1)*1.6; s=Image.fromarray((lum*255).clip(0,255).astype(np.uint8)).resize((W//6,PH//6),Image.BOX); bl=(np.asarray(s.filter(ImageFilter.GaussianBlur(5)).resize((W,PH),Image.BICUBIC),np.float32)*.55+np.asarray(s.filter(ImageFilter.GaussianBlur(17)).resize((W,PH),Image.BICUBIC),np.float32)*.75)/255; a=1-(1-a)*(1-np.clip(bl,0,.9)*.62)
        l=a.mean(2,keepdims=True); a=a+(l-.42)*.05; a=l+(a-l)*1.10; a=a+np.array([-.006,.004,.006],np.float32)*(1-l)+np.array([.012,.004,-.008],np.float32)*l; a=a*vig+gr[i%6]
        if n=='K': a*=1-.52*ss(t,.4,1.4)
        fade=1.
        if n=='A': fade=ss(t,0,.8)
        if n=='K': fade=1-ss(t,D-.9,D-.1)
        out=np.zeros((H,W,3),np.float32); out[:]=(.010,.024,.020); out[Y0:Y0+PH]=a
        for (y0,y1,rgb,al),t0,t1,dy,fi in G:
            k=ss(t,t0,t0+fi)*(1-ss(t,t1-.18,t1))
            if k<=0: continue
            o_=int(round(dy*(1-ss(t,t0,t0+fi*1.4)))); Y=y0+o_; e=min(H,Y+(y1-y0)); m=e-Y; out[Y:e]=out[Y:e]*(1-al[:m]*k)+rgb[:m]*k
        o.stdin.write((np.clip(out*fade,0,1)*255+.5).astype(np.uint8).tobytes())
    o.stdin.close(); o.wait(); p.stdout.close(); p.kill(); print('COMP',n,N,flush=True)
if __name__=='__main__':
    for n in sys.argv[1:]: comp(n)
