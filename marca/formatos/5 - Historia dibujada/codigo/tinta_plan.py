import json, numpy as np, soundfile as sf, subprocess, re
D="/home/claude/kitcheck/public/tinta/"; SR=44100
lineas=[l.split("|",1) for l in open("/home/claude/kitcheck/public/tinta/guion.txt",encoding="utf-8").read().strip().split("\n")]
def leer(f):
    raw=subprocess.run(["ffmpeg","-v","error","-i",f,"-f","f32le","-ac","1","-ar",str(SR),"-"],capture_output=True).stdout
    return np.frombuffer(raw,np.float32).copy()
t=0.5; esc=[]; caps=[]; voces=[]
for n,tx in lineas:
    x=leer(D+n+".wav"); d=len(x)/SR
    hop=SR//100; e=np.array([np.sqrt((x[i:i+hop]**2).mean()) for i in range(0,len(x),hop)]); thr=e.max()*0.06
    on=np.where(e>thr)[0]; a,b=on[0]/100,(on[-1]+1)/100
    palabras=tx.split(); pes=[len(re.sub(r"[^\wáéíóúñü]","",p,flags=re.I))+1.5 for p in palabras]; tot=sum(pes)
    # pausas en puntos suspensivos y comas: reparte proporcional
    ws=[]; u=t+a
    for p,w in zip(palabras,pes):
        dur=(b-a)*w/tot; ws.append((p,u,u+dur)); u+=dur
    # números en cifras para los subtítulos
    NUM=[("mil novecientos treinta y dos,","1932,"),("veinte mil","20.000"),("diez mil","10.000"),("dos mil quinientas","2.500"),
         ("novecientos ochenta y seis","986"),("tres","3"),("dos","2"),("seis","6"),("diez","10")]
    toks=[]; i=0
    while i<len(ws):
        hecho=False
        for frase,cif in NUM:
            k=len(frase.split())
            if " ".join(q[0] for q in ws[i:i+k]).lower()==frase:
                toks.append((cif,ws[i][1],ws[i+k-1][2])); i+=k; hecho=True; break
        if not hecho: toks.append(ws[i]); i+=1
    # grupos de 1-3 palabras (corta en signos)
    g=[]
    for p,s0,s1 in toks:
        g.append((p,s0,s1))
        if len(g)==3 or re.search(r"[.,:?!…]$",p) or (len(g)==2 and len(p)>7):
            caps.append({"t0":round(g[0][1],2),"t1":round(g[-1][2]+0.05,2),"txt":" ".join(q[0] for q in g).strip(".,:")}); g=[]
    if g: caps.append({"t0":round(g[0][1],2),"t1":round(g[-1][2]+0.05,2),"txt":" ".join(q[0] for q in g).strip(".,:")})
    voces.append((x,t)); esc.append({"id":int(n),"t0":t,"t1":t+d,"palabras":[{"w":p,"t0":round(s0,2),"t1":round(s1,2)} for p,s0,s1 in ws]})
    t+=d+0.25
FIN=t+0.8
for i,e in enumerate(esc):
    e["a"]=round(0 if i==0 else e["t0"]-0.12,3); e["b"]=round(esc[i+1]["t0"]-0.12 if i+1<len(esc) else FIN,3)
# audio
N=int(FIN*SR)+SR; mix=np.zeros(N); voz=np.zeros(N)
for x,t0 in voces: i=int(t0*SR); voz[i:i+len(x)]+=x
voz*=0.9/np.abs(voz).max()
mix+=voz
def pon(f,t0,g):
    x=leer(D+"sfx/"+f); i=int(t0*SR); j=min(N,i+len(x)); mix[i:j]+=x[:j-i]*g
SFX=[]
for e in esc[1:]: SFX.append(("whoosh_1.mp3" if e["id"]%2 else "whoosh_2.mp3",e["a"]-0.08,0.45))
def palabra(eid,w):
    for p in esc[eid-1]["palabras"]:
        if p["w"].lower().startswith(w.lower()): return p["t0"]
    return esc[eid-1]["t0"]
SFX+=[("impact_1.mp3",palabra(1,"perdió"),0.7),("pop_1.mp3",palabra(3,"tres"),0.5),("pop_1.mp3",palabra(3,"dos"),0.5),("pop_1.mp3",palabra(3,"diez"),0.5),
      ("click_1.mp3",palabra(4,"trabó"),0.8),("click_1.mp3",palabra(4,"trabó")+0.25,0.8),("tick_1.mp3",esc[4]["t0"]+0.3,0.3),
      ("impact_2.mp3",palabra(6,"tanques"),0.6),("impact_1.mp3",palabra(7,"novecientos"),0.6),("pop_1.mp3",palabra(8,"dominó"),0.6),
      ("shimmer_1.mp3",palabra(9,"ganaron"),0.5),("impact_2.mp3",esc[9]["t0"],0.4)]
for f,t0,g in SFX: pon(f,t0,g)
m=leer(D+"musica.mp3"); m=np.tile(m,int(np.ceil(N/len(m))))[:N]
from scipy.ndimage import uniform_filter1d
hab=uniform_filter1d((np.abs(voz)>0.02).astype(float),int(0.4*SR))
vol=0.16*(1-0.55*np.clip(hab*3,0,1)); fade=np.minimum(1,np.arange(N)/(0.3*SR))*np.minimum(1,(N-np.arange(N))/(1.2*SR))
mix+=m*vol*fade; mix=np.tanh(mix*1.05)*0.92
sf.write(D+"mezcla.wav",np.stack([mix,mix],1).astype(np.float32),SR)
plan={"duracion":round(FIN,2),"audio":"tinta/mezcla.wav","escenas":esc,"subs":caps,"golpes":[round(t0,2) for f,t0,g in SFX if "impact" in f]}
json.dump(plan,open(D+"plan.json","w"),ensure_ascii=False)
print(FIN); [print(e["id"],e["a"],e["b"]) for e in esc]; print(caps[:8])
