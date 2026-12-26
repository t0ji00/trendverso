from escena import *
from scipy.optimize import minimize
Vw=lambda y,p,r:rot((0,0,1),r)@rot((1,0,0),p)@rot((0,1,0),y)
def mez(*d):
    o={}
    for x in d:o.update(x)
    return o
def yema(d):
    b=f'finger{d}-3';u=m.t[b+'.L']-m.h[b+'.L'];ax=flexax[d,3];pal=np.cross(ax,u/np.linalg.norm(u));q=m.h[b+'.L']+u*.62+pal*(.052 if d==1 else .042)
    T=m.T[b+'.L'];return (T@np.r_[q,1])[:3],T[:3,:3]@pal
P={}
P['abierta']=(mez(F(1,2,3,4),F(2,6,5,3,sp=-1),F(3,3,6,4),F(4,6,8,5,sp=4),F(5,8,8,5,sp=8)),Vw(-14,4,-6),[])
P['senalar']=(mez(F(1,30,30,34,opp=36),F(2,3,4,3),F(3,74,98,58),F(4,78,100,58,sp=4),F(5,80,98,58,sp=10)),Vw(-38,0,14),[])
# pinza: se resuelve para que las dos yemas toquen la moneda
otros=mez(F(3,26,26,16),F(4,16,20,14,sp=4),F(5,10,14,10,sp=9));g=.185
def pz(x):return mez(F(1,x[0],x[1],x[1]*.9,opp=x[2]),F(2,x[3],x[4],x[4]*.5),otros)
def ob(x):
    m.pose(pz(x));a,na=yema(1);b,nb=yema(2);d=b-a;L_=np.linalg.norm(d)
    return 60*(L_-g)**2+.35*(1+na@nb)+.0002*((x[0]-10)**2+(x[1]-18)**2+(x[3]-48)**2+(x[4]-42)**2)/10+.0002*(max(0,-x[1])**2)
r=minimize(ob,[12,18,40,50,42],method='Nelder-Mead',options=dict(maxiter=500));print(r.x.round(1),r.fun)
m.pose(pz(r.x));a,na=yema(1);b,nb=yema(2);n_=(nb-na);n_/=-np.linalg.norm(n_);mid=(a+b)/2;print(np.linalg.norm(a-b),na@nb)
n_=(b-a)/np.linalg.norm(b-a)
vp=Vw(-52,-6,-8);cam=vp.T@np.array([.25,.15,1.]);cn=cam-n_*(cam@n_);cn/=np.linalg.norm(cn)
P['pinza']=(pz(r.x),vp,[(disco(g/2,.022),np.c_[n_,np.cross(cn,n_),cn],mid+cn*.012)])
th=52;Rz=rot(N0,th)
P['movil']=(mez(F(1,4,14,16,opp=22),F(2,10,14,10),F(3,38,62,40),F(4,38,62,40,sp=3),F(5,34,58,38,sp=8)),Vw(-4,0,-54),[(caja(.42,.86,.045,.06),Rz,np.array([-.055,.36,.142]))])
if __name__=='__main__':
    out=[]
    for k,(p,v,o) in P.items():
        c=dict(movil=(330,620),pinza=(420,720),senalar=(380,700)).get(k,(350,720))
        z,n,q=render(p,v,o,ss=1,cen=c);s=np.clip(n@np.array([-.45,.55,.7]),0,1);im=np.dstack([s*170+30,s*185+30,s*200+35]);im[(q>=60)&(q<65)]*=.5;im[q==0]=60;out.append(np.clip(im,0,255).astype(np.uint8))
    cv2.imwrite('t2.jpg',np.hstack(out))
