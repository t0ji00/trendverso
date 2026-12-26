from mano import *
A,U,N0=np.eye(3)
m=Mano(.42)
dom=m.W.argmax(1);base=[1+int(np.bincount([dom[v] for v in f]).argmax()) for f in m.F]
name={i+1:b[:-2] for i,b in enumerate(B)}
def sub(V):
    F,p=m.F,base
    for _ in range(3):V,F,p=cc(V,F,p)
    return V,F,p
# topología y marcas (uñas, pliegues) una sola vez, sobre la mano en reposo
R0,F3,P3=sub(m.V);T3,q3=tri(F3,P3);nr=normales(R0,T3);C=R0[T3].mean(1);nc=nr[T3].mean(1)
grupo=np.zeros(len(q3),int);marca=np.zeros(len(q3),int)
for i,b in name.items():
    k=q3==i;grupo[k]=int(b[6]) if b.startswith('finger') else 9
flexax={}
for d in range(1,6):
    for j in(1,2,3):
        b=f'finger{d}-{j}.L';h,t=m.h[b],m.t[b];u=t-h;ln=np.linalg.norm(u);u/=ln
        if d==1:
            ax=np.cross(u,A*.75+N0*.35);ax/=np.linalg.norm(ax)
        else:ax=A-u*(A@u);ax/=np.linalg.norm(ax)
        flexax[d,j]=ax;pal=np.cross(ax,u);k=grupo==d;loc=C-h;tt=loc@u/ln;la=loc@ax/ln;pn=nc@pal;kk=k&(q3==[i for i,n in name.items() if n==b[:-2]][0])
        if j==3:
            r=np.abs(loc[kk]@ax).max()
            marca[kk&(pn<-.25)&(((tt-.74)/.30)**2+((loc@ax)/(r*.66))**2<1)]=1
        if j>1 or d>1:marca[k&(np.abs(tt+(.0 if j>1 else -.42))<.022/ln*.35)&(pn>.25)&(np.abs(loc@ax)<.05)]=2
def F(d,*a,sp=0,opp=0,tw=0):
    o={}
    for j,x in enumerate(a,1):
        l=[]
        if j==1 and tw:u=m.t[f'finger{d}-1.L']-m.h[f'finger{d}-1.L'];l.append((u,tw))
        l.append((flexax[d,j],x))
        if j==1 and sp:l.append((N0,sp))
        if j==1 and opp:l.append((U,opp))
        o[f'finger{d}-{j}']=l
    return o
def caja(w,h,g,r=.05,n=6):   # caja redondeada centrada; devuelve V,T,pid(cara 60 borde 61)
    pts=[]
    for cx,cy,a0 in((w/2-r,h/2-r,0),(-w/2+r,h/2-r,90),(-w/2+r,-h/2+r,180),(w/2-r,-h/2+r,270)):
        for i in range(n+1):
            a=np.radians(a0+90*i/n);pts.append((cx+r*np.cos(a),cy+r*np.sin(a)))
    return prisma(np.array(pts),g)
def prisma(p,g):
    n=len(p);V=np.r_[np.c_[p,np.full(n,g/2)],np.c_[p,np.full(n,-g/2)],[[0,0,g/2],[0,0,-g/2]]];T=[];q=[]
    for i in range(n):
        j=(i+1)%n;T+=[[2*n,i,j],[2*n+1,n+j,n+i],[i,n+i,n+j],[i,n+j,j]];q+=[60,62,61,61]
    return V,np.array(T),np.array(q)
def disco(r,g,n=60):
    a=np.linspace(0,2*np.pi,n,endpoint=False);return prisma(np.c_[r*np.cos(a),r*np.sin(a)],g)
def manga(corta=False):
    # tubo elíptico a lo largo del antebrazo
    a=m.h['lowerarm01.L'];w=m.h['wrist.L'];u=(w-a)/np.linalg.norm(w-a);e1=np.cross(u,N0);e1/=np.linalg.norm(e1);e2=np.cross(e1,u);n=48
    S=[(-.17,.165,.125),(-.175,.185,.145),(-.20,.19,.15),(-.31,.195,.155),(-.325,.18,.142),(-.36,.20,.16),(-.55,.215,.18),(-.8,.235,.2),(-1.2,.26,.225),(-1.6,.27,.23)]
    if corta:S=S[:6]   # antebrazo hacia la cámara: solo el puño
    V=[];T=[];q=[]
    for s,(d,rx,ry) in enumerate(S):
        for i in range(n):
            t=2*np.pi*i/n;f=1+(.02*np.sin(3*t+d*14)+.015*np.sin(5*t-d*23) if s>4 else 0);V.append(w+u*(d+.0)+e1*rx*np.cos(t)*f+e2*ry*np.sin(t)*f)
        if s:
            for i in range(n):
                p,k=(s-1)*n+i,(s-1)*n+(i+1)%n;T+=[[p,k,k+n],[p,k+n,p+n]];q+=[70 if s<4 else 71]*2
    return np.array(V),np.array(T),np.array(q)
def render(pose,view,objs=(),W=700,H=900,esc=620,cen=(350,700),ss=2):
    V,_,_=sub(m.pose(pose));q=grupo*10+marca
    M=[(V,T3,q,0),(*manga(),0)]
    for (Vo,To,po),Ro,to in objs:M.append((Vo@np.asarray(Ro).T+to,To,po,1))
    return raster(W*ss,H*ss,M,esc*ss,(cen[0]*ss,cen[1]*ss),view)
