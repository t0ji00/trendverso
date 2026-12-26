from poses_c import *
from PIL import Image
import sys,json,os
W,H,K,SS=640,760,1.5,2
OUT='/home/claude/manos/salida';os.makedirs(OUT,exist_ok=True)
bl=lambda a,s:cv2.GaussianBlur(a.astype(np.float32),(0,0),s)
def sst(a,b,x):t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)
hx=lambda s:np.array([int(s[i:i+2],16) for i in(0,2,4)],np.float32)
Lz=np.array([-.5,.55,.67],np.float32);Lz/=np.linalg.norm(Lz)
def eje_corto(v):
    u=v@np.array(m.h['lowerarm01.L']-m.h['wrist.L']);return np.hypot(u[0],u[1])/np.linalg.norm(u)<.7
def bufs(p,v,o,c,e,conm=True):
    k=K*SS;V,_,_=sub(m.pose(p));M=[(V,T3,grupo*10+marca,0)]
    if conm:M.append((*manga(),0))
    for (Vo,To,po),Ro,to in o:M.append((Vo@np.asarray(Ro).T+to,To,po,1))
    return raster(int(W*k),int(H*k),M,e*k,(c[0]*k,c[1]*k),v)
def sombra(z,q):
    h,w=z.shape;z=np.where(q==0,-1e4,z).astype(np.float32);sh=np.zeros((h//2,w//2),np.float32);z=z[::2,::2];qq=q[::2,::2]
    for s in range(3,64,2):
        zz=cv2.warpAffine(z,np.float32([[1,0,.62*s],[0,1,.78*s]]),(w//2,h//2),borderValue=-1e4);d=zz-z-s*1.5
        sh=np.maximum(sh,((d>1)&(d<170)&(qq>0)).astype(np.float32))
    return cv2.resize(bl(sh,1.3),(w,h))
def lineas(z,q):
    h,w=z.shape;zf=np.where(q==0,-400,z).astype(np.float32);ed=np.zeros_like(zf)
    for dx,dy in((1,0),(0,1),(1,1),(1,-1)):
        a=cv2.warpAffine(zf,np.float32([[1,0,dx],[0,1,dy]]),(w,h),borderMode=1);b=cv2.warpAffine(zf,np.float32([[1,0,-dx],[0,1,-dy]]),(w,h),borderMode=1);ed=np.maximum(ed,np.abs(a+b-2*zf)>9)
    return np.clip(bl(cv2.dilate(ed.astype(np.float32),np.ones((2,2))),.9),0,1)
def piel(z,n,q):
    dg=q//10;es=(q>0)&((dg<=5)|(dg==9));dif=n@Lz;S=sombra(z,q);t=dif*(1-.75*S)-.05*S
    lu,me,os_,ho=map(hx,('F8E0CC','E3B898','B57C61','5E382D'))
    im=ho+(os_-ho)*sst(-.25,.15,t)[...,None];im=im+(me-im)*sst(.1,.55,t)[...,None];im=im+(lu-im)*sst(.55,1.,t)[...,None]
    r=cv2.resize(bl(cv2.resize(((dg>=1)&(dg<=5)).astype(np.float32),None,fx=.25,fy=.25),7),z.shape[::-1])*.22
    im=im*(1-r[...,None])+im*np.float32([1.02,.80,.74])*r[...,None]
    una=bl((q%10==1)&es,1.5);im=im+(hx('F7DDD0')*(.55+.45*np.clip(dif,0,1)[...,None])-im)*(una*.5)[...,None]
    ue=np.clip(np.abs(cv2.Laplacian(una.astype(np.float32),cv2.CV_32F,ksize=5))*.05,0,.6);l=np.maximum(lineas(z,q)*.5,ue)
    return im+(hx('2A1712')-im)*l[...,None],es,S
def guarda(nom,rgb,a,q=88):
    s=(int(W*K),int(H*K));a=np.clip(a,0,1).astype(np.float32);pm=cv2.resize((rgb*a[...,None]).astype(np.float32),s,interpolation=cv2.INTER_AREA);aa=cv2.resize(a,s,interpolation=cv2.INTER_AREA)
    o=np.dstack([pm/np.maximum(aa,1e-3)[...,None],aa*255]);Image.fromarray(np.clip(o,0,255).astype(np.uint8),'RGBA').save(f'{OUT}/{nom}.webp',quality=q,alpha_quality=92,method=5)
def borde(n,mask):
    fr=np.clip(1-n[...,2],0,1);return sst(.45,.8,fr)*sst(.05,.5,n[...,0]*.9+n[...,1]*.25)*mask
def silueta(k):
    p,v,o,c,e=Q[k];k_=K*SS;(Vo,To,po),Ro,to=o[0];return raster(int(W*k_),int(H*k_),[(Vo@np.asarray(Ro).T+to,To,po,1)],e*k_,(c[0]*k_,c[1]*k_),v)[2]>0
def eje_brazo(v,c,e,sh):
    u=v@np.array(m.h['lowerarm01.L']-m.h['wrist.L']);u=u/np.linalg.norm(m.h['lowerarm01.L']);pr=np.hypot(u[0],u[1]);yy,xx=np.mgrid[0:sh[0],0:sh[1]].astype(np.float32)
    return ((xx-c[0]*K*SS)*u[0]/pr-(yy-c[1]*K*SS)*u[1]/pr)/(pr*e*K*SS)
def exporta(k,i=None,pose=None,solo_mano=False):
    p,v,o,c,e=Q[k];p=pose or p;suf='' if i is None else f'_{i}'
    z,n,q=bufs(p,v,(),c,e,False);im,es,_=piel(z,n,q);al=eje_brazo(v,c,e,z.shape);guarda(k+suf+'_mano',im,es*(1-sst(.24,.28,al)))
    zc,nc,qc=bufs(p,v,o,c,e)
    mb=(qc>0)&((qc<60)|(qc>=70))
    if k=='billetes':mb=mb&(((q//10==1))|~((lambda t:cv2.dilate(t,np.ones((5,5)))>0)(silueta(k).astype(np.uint8))))
    guarda(k+suf+'_borde',np.full(im.shape,255.,np.float32),borde(nc,mb)*np.where((qc==70)|(qc==71),0 if eje_corto(v) else 1-sst(.27,.33,al),1-sst(.24,.28,al)),80)
    if not i:
        zm,nm,qm=bufs(p,v,(),c,e);mg=(qm>=70)&(qm<80);S=sombra(zm,qm);t=(nm@Lz)*(1-.75*S);pu=qm==70
        g=(70+90*sst(-.25,.2,t)+55*sst(.1,.6,t)+30*sst(.55,1,t))*np.where(pu,1.0,.86);g=g*(1-.35*lineas(zm,qm))
        u=v@np.array(m.h['lowerarm01.L']-m.h['wrist.L']);u=u/np.linalg.norm(m.h['lowerarm01.L']);pr=np.hypot(u[0],u[1]);ux,uy=u[0]/pr,-u[1]/pr
        guarda(k+'_manga',np.repeat(g[...,None],3,2),mg*(1-sst(.33,.40,al)))
        json.dump(dict(muneca=[c[0]*K,c[1]*K],ang=round(float(np.degrees(np.arctan2(uy,ux))),2),proy=round(float(pr),3),esc=e*K),open(f'{OUT}/{k}_brazo.json','w'))
    if o:
        zo,no,qo=bufs(p,v,o,c,e,False);im2,es2,S2=piel(zo,no,qo);ob=(qo>=60)&(qo<70)
        # silueta del objeto solo
        k_=K*SS;(Vo,To,po),Ro,to=o[0];_,_,qs=raster(int(W*k_),int(H*k_),[(Vo@np.asarray(Ro).T+to,To,po,1)],e*k_,(c[0]*k_,c[1]*k_),v);sil=cv2.dilate((qs>0).astype(np.uint8),np.ones((71,71)))>0
        if k=='billetes':
            z1,n1,q1=z,n,q;fr=(q1//10==1)&sil;im2=im;hh,ww=z.shape;S2=bl(cv2.warpAffine(((q//10==1)).astype(np.float32),np.float32([[1,0,14],[0,1,18]]),(ww,hh)),5)*.8;ob=(qs>0)&~fr
        else:fr=es2&sil
        af=fr.astype(np.float32);as_=np.where(ob,S2*.42,0);a=np.maximum(af,as_);guarda(k+'_frente',im2*af[...,None],a,90)
        ax=(np.asarray(Ro).T@v.T)   # ejes locales en pantalla
        sz=np.ptp(Vo,axis=0);cc_=v@to;ex,ey=ax[0],ax[1]
        eje=-ax[2] if k=='escribir' else (ax[2] if k=='taza' else ax[1]);largo=sz[2] if k in('escribir','taza') else sz[1];ancho=sz[0]
        ang=np.degrees(np.arctan2(eje[0],eje[1]))
        meta={'x':(c[0]+cc_[0]*e)*K,'y':(c[1]-cc_[1]*e)*K,'w':ancho*e*K,'h':largo*np.hypot(eje[0],eje[1])*e*K,'rot':float(ang)}
        json.dump({a:round(float(b),2) for a,b in meta.items()},open(f'{OUT}/{k}.json','w'))
def mas(p,d):   # flexión extra por dedo
    p={a:list(b) for a,b in p.items()}
    for f,vals in d.items():
        for j,x in enumerate(vals,1):p[f'finger{f}-{j}']=[(flexax[f,j],x)]+p.get(f'finger{f}-{j}',[])
    return p
T4=lambda a,b,c:{d:(a+3*(d-2),b,c) for d in(2,3,4,5)}
SEC={'abierta':{**T4(34,46,30),1:(12,18,20)},'saludo':{**T4(34,46,30),1:(12,18,20)},'explicar':{**T4(40,50,30),1:(14,18,18)},'senalar':{2:(62,80,44)},'pulgar':{1:(34,34,34)},'puno':{**T4(-50,-70,-36),1:(-20,-14,-14)}}
NF=8
def trabajos():
    for k in Q:
        if k in SEC:
            for i in range(NF):yield k,i,(1-i/(NF-1))
        elif k in('teclear','tocar'):
            for i in range(NF):yield k,i,i/NF
        else:yield k,None,0
def hace(j):
    k,i,t=j
    if i is None:return exporta(k)
    p=Q[k][0]
    if k in SEC:p=mas(p,{d:[a*t for a in vv] for d,vv in SEC[k].items()})
    elif k=='tocar':g=.5-.5*np.cos(2*np.pi*t);p=mas(p,{2:(20*g,6*g,4*g)})
    else:p=mas(p,{d:(20*max(0,np.cos(2*np.pi*(t-f)))**3,8*max(0,np.cos(2*np.pi*(t-f)))**3,0) for d,f in((2,.0),(3,.55),(4,.3),(5,.8))})
    exporta(k,i,p)
if __name__=='__main__':
    J=list(trabajos());a=sys.argv[1:]
    if a and a[0]=='uno':
        for j in J:
            if j[0] in a[1:]:hace(j)
    else:
        for j in J[int(a[0])::2]:hace(j)
