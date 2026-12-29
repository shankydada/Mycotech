import os,sys; HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.dirname(HERE); sys.path.insert(0,HERE); WORK=os.environ.get("FILM_WORK",os.path.join(HERE,"work"))+"/"; [os.makedirs(WORK+d,exist_ok=True) for d in("tex","tts","fr","out","still","test")]; os.chdir(WORK)
from kokoro_onnx import Kokoro; import soundfile as sf, numpy as np, json
k=Kokoro("tts/kokoro-v1.0.onnx","tts/voices-v1.0.bin")
L=dict(A="Every night, in small village rooms, mushrooms are growing.",
B="They need warmth, moisture and fresh air. All in balance.",
C="Get it right, and a cluster like this opens in days. Get it wrong for one night, and the crop can be lost.",
D="MycoTech reads the air where the crop breathes.",
E="A small AI, trained in thousands of simulated rooms, makes a new decision every five minutes.",
F="Mist. Cooling. Fresh air. It plans all three together.",
G="In our simulated night, a fan fails at ten. By eleven, the AI knows which one.",
H="So the grower sleeps, and wakes only when it matters.",
I="Across five hundred and fifty-two simulated crops, it kept the climate right fourteen to twenty points more often than sensor rules.",
J="Tomorrow, the same brain can learn new crops. Fresh greens. And one day, saffron.",
K="MycoTech. The grow room that looks after itself.")
D={}
for s,t in L.items():
    a,sr=k.create(t,voice="bm_george",speed=1.0,lang="en-gb"); n=np.abs(a)>.01; i=np.argmax(n); j=len(a)-np.argmax(n[::-1]); a=a[max(0,i-600):j+2400]; sf.write(f"tts/{s}.wav",a,sr); D[s]=round(len(a)/sr,2)
print(D,sum(D.values())); json.dump(D,open('tts/dur.json','w')); print(k.tokenizer.phonemize("Myco Tech. A I, saffron",'en-gb'))
