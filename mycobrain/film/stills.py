import os,sys; HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.dirname(HERE); sys.path.insert(0,HERE); WORK=os.environ.get("FILM_WORK",os.path.join(HERE,"work"))+"/"; [os.makedirs(WORK+d,exist_ok=True) for d in("tex","tts","fr","out","still","test")]; os.chdir(WORK)
import sys,os; which=sys.argv[1]; low=len(sys.argv)>2; sys.argv=['x','','none']; exec(open(HERE+'/film.py').read().split("if __name__")[0])
S=dict(A=(.75,28,-.17,.02),C=(.86,None,-.10,0),E=(.62,37,0,-.085),G=(.72,27,-.24,.0),J=(.86,None,0,0),K=(.62,None,-.10,0),B=(.75,None,0,0),I=(.45,None,-.17,0),H=(.95,None,-.26,.02))
os.makedirs(R3+'still',exist_ok=True)
for n in which:
    out=R3+(f'test/s_{n}.png' if low else f'still/{n}.png')
    if os.path.exists(out) and not low: continue
    u,lens,sx,sy=S[n]; f=SHOTS[n](); r=kit.sc.render; r.resolution_x,r.resolution_y=1920,1080; r.resolution_percentage=30 if low else 100; c=kit.sc.cycles; c.samples=8 if low else 56; c.adaptive_threshold=.02; c.adaptive_min_samples=8 if low else 16; c.max_bounces=3 if low else 5; c.transparent_max_bounces=48
    kit.sc.frame_set(round(u*DUR[n]*RATE[n])); f(u); d=kit.sc.camera.data; d.shift_x,d.shift_y=sx,sy
    if lens: d.lens=lens
    shot(out); print('STILL',n,flush=True)
