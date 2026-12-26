import json,numpy as np,ctypes,cv2
L=ctypes.CDLL('/home/claude/manos/ras.so'); M='/home/claude/manos/mh/'
def load(sex=.5):
    V=[];F=[];g=''
    for l in open(M+'base.obj'):
        if l[:2]=='v ':V.append([float(x) for x in l.split()[1:4]])
        elif l[:2]=='g ':g=l[2:].strip()
        elif l[:2]=='f ' and g=='body':F.append([int(x.split('/')[0])-1 for x in l.split()[1:]])
    V=np.array(V)
    for f,w in(('caucasian-female-young',1-sex),('caucasian-male-young',sex)):
        for l in open(M+f+'.target'):
            if l[0] not in '#\n':
                a=l.split();V[int(a[0])]+=w*np.array([float(x) for x in a[1:]])
    return V,F
sk=json.load(open(M+'default.mhskel'));WT=json.load(open(M+'default_weights.mhw'))['weights']
B=[b for b in sk['bones'] if b.endswith('.L') and any(k in b for k in('finger','wrist','metac','lowerarm'))]
def orden(b):
    n=0
    while b in B:n+=1;b=sk['bones'][b]['parent']
    return n
B.sort(key=orden)
def rot(ax,deg):
    ax=np.asarray(ax,float);ax=ax/np.linalg.norm(ax);t=np.radians(deg);K=np.array([[0,-ax[2],ax[1]],[ax[2],0,-ax[0]],[-ax[1],ax[0],0]])
    return np.eye(3)+np.sin(t)*K+(1-np.cos(t))*K@K
class Mano:
    def __init__(s,sex=.5):
        V,F=load(sex);J=lambda k:V[sk['joints'][k]].mean(0)
        s.h={b:J(sk['bones'][b]['head']) for b in B};s.t={b:J(sk['bones'][b]['tail']) for b in B}
        W=np.zeros((len(V),len(B)))
        for i,b in enumerate(B):
            for v,w in WT.get(b,[]):W[v,i]=w
        ok=W.sum(1)>.55; F=[f for f in F if all(ok[v] for v in f)]
        us=sorted({v for f in F for v in f});m={v:i for i,v in enumerate(us)}
        s.V=V[us];s.W=W[us]/W[us].sum(1,keepdims=1);s.F=[[m[v] for v in f] for f in F]
        w=s.h['wrist.L'];U=s.h['finger3-1.L']-w;s.len=np.linalg.norm(s.t['finger3-3.L']-w);U/=np.linalg.norm(U)
        A=s.h['finger5-1.L']-s.h['finger2-1.L'];A-=U*(A@U);A/=np.linalg.norm(A);N=np.cross(A,U)
        s.R=np.array([A,U,N]); s.w=w   # filas: A=índice→meñique, U=dedos, N
        s.V=(s.V-w)@s.R.T/s.len;s.h={k:(v-w)@s.R.T/s.len for k,v in s.h.items()};s.t={k:(v-w)@s.R.T/s.len for k,v in s.t.items()}
        # subdivisión: matriz de Catmull-Clark aplicada a la malla posada
        s.fid=None
    def pose(s,p):
        T={}
        for b in B:
            par=sk['bones'][b]['parent'];P=T.get(par,np.eye(4));R=np.eye(3)
            for ax,a in p.get(b[:-2],[]):R=rot(ax,a)@R
            M4=np.eye(4);M4[:3,:3]=R;M4[:3,3]=s.h[b]-R@s.h[b];T[b]=P@M4
        X=np.c_[s.V,np.ones(len(s.V))];o=np.zeros((len(X),3))
        for i,b in enumerate(B):o+=s.W[:,i:i+1]*(X@T[b].T)[:,:3]
        s.T=T;return o
    def punto(s,b,cual='t'):
        q=(s.t if cual=='t' else s.h)[b+'.L'];return (s.T[b+'.L']@np.r_[q,1])[:3]
def cc(V,F,pid):
    F=[list(f) for f in F];fp=np.array([V[f].mean(0) for f in F]);E={}
    for i,f in enumerate(F):
        for a,b in zip(f,f[1:]+f[:1]):E.setdefault((min(a,b),max(a,b)),[]).append(i)
    ek=list(E);ei={e:i for i,e in enumerate(ek)};n=len(V)
    ep=np.array([(V[a]+V[b]+fp[E[a,b]].sum(0))/(2+len(E[a,b])) if len(E[a,b])>1 else (V[a]+V[b])/2 for a,b in ek])
    Q=np.zeros_like(V);c=np.zeros(n);Rm=np.zeros_like(V);ce=np.zeros(n);bo=np.zeros(n,bool);bs=np.zeros_like(V)
    for i,f in enumerate(F):Q[f]+=fp[i];c[f]+=1
    for (a,b),fs in E.items():
        m=(V[a]+V[b])/2
        for v in(a,b):
            Rm[v]+=m;ce[v]+=1
            if len(fs)==1:bo[v]=1;bs[v]+=m
    c=np.maximum(c,1)[:,None];NV=(Q/c+2*Rm/np.maximum(ce,1)[:,None]+(c-3)*V)/c;NV[bo]=bs[bo]/4+V[bo]/2
    NF=[];NP=[]
    for i,f in enumerate(F):
        k=len(f)
        for j in range(k):
            a,b,d=f[j],f[(j+1)%k],f[j-1];NF.append([a,n+ei[min(a,b),max(a,b)],n+len(ep)+i,n+ei[min(a,d),max(a,d)]]);NP.append(pid[i])
    return np.r_[NV,ep,fp],NF,NP
def normales(V,T):
    n=np.cross(V[T[:,1]]-V[T[:,0]],V[T[:,2]]-V[T[:,0]]);o=np.zeros_like(V)
    for j in range(3):np.add.at(o,T[:,j],n)
    return o/np.maximum(np.linalg.norm(o,axis=1,keepdims=1),1e-12)
def raster(W,H,mallas,esc,cen,view):
    z=np.full(W*H,-1e9,np.float32);N=np.zeros((W*H,3),np.float32);P=np.zeros(W*H,np.int32);c=lambda a,t:a.ctypes.data_as(ctypes.POINTER(t))
    f,i=ctypes.c_float,ctypes.c_int
    for V,T,pid,flat in mallas:
        X=V@view.T
        if flat:X=X[T].reshape(-1,3);T=np.arange(len(X)).reshape(-1,3)
        n=normales(X,T);px=np.c_[cen[0]+X[:,0]*esc,cen[1]-X[:,1]*esc,X[:,2]*esc].astype(np.float32).copy();n=n.astype(np.float32).copy();T=T.astype(np.int32).copy();p=np.asarray(pid,np.int32).copy()
        L.ras(W,H,len(T),c(T,i),c(px,f),c(n,f),c(p,i),c(z,f),c(N,f),c(P,i))
    N/=np.maximum(np.linalg.norm(N,axis=1,keepdims=1),1e-9)
    return z.reshape(H,W),N.reshape(H,W,3),P.reshape(H,W)
def tri(F,pid):
    T=[];q=[]
    for f,p in zip(F,pid):
        for j in range(1,len(f)-1):T.append([f[0],f[j],f[j+1]]);q.append(p)
    return np.array(T),np.array(q)
