from t2 import *
R=lambda ax,a:rot(ax,a)
def taza_():   # cilindro eje Z local
    V,T,q=disco(.165,.50,72);q=np.array(q);q[q==61]=61;return V,T,q
def lapiz():return disco(.017,.80,20)
def puno(ex=0,t=(30,30,34,36)):return mez(F(1,t[0],t[1],t[2],opp=t[3]),F(2,66,92,48),F(3,68,92,48),F(4,70,92,48,sp=2),F(5,70,90,48,sp=5))
cur=lambda a,b,c,s=1:mez(F(2,a,b,c,sp=-1*s),F(3,a+3,b+3,c),F(4,a+6,b+4,c,sp=3*s),F(5,a+8,b+2,c,sp=7*s))
Q={}
# nombre: (pose, vista, objetos, centro muñeca(px), escala)
Q['reposo']=(mez(F(1,10,10,12,opp=14),cur(22,26,14)),Vw(118,0,172),[],(330,170),440)
Q['abierta']=P['abierta'][:3]+((300,620),520)
Q['saludo']=(mez(F(1,0,-2,0),F(2,3,3,3,sp=2),F(3,1,3,3),F(4,3,4,3,sp=0),F(5,4,4,3,sp=2)),Vw(4,2,0),[],(300,620),520)
Q['explicar']=(mez(F(1,-4,2,4),F(2,10,12,8,sp=-2),F(3,16,16,10),F(4,22,20,12,sp=3),F(5,24,20,12,sp=8)),Vw(-20,-58,-62),[],(150,470),540)
Q['senalar']=P['senalar'][:3]+((340,620),520)
Q['tocar']=(mez(F(1,22,24,24,opp=30),F(2,8,10,8),F(3,62,78,44),F(4,68,82,44,sp=3),F(5,70,82,44,sp=8)),Vw(200,-10,10),[],(330,640),520)
Q['pulgar']=(mez(puno(t=(0,-6,-10,0)),F(1,-10,-8,-14,opp=-10)),Vw(-34,0,-82),[],(150,400),520)
Q['puno']=(puno(),Vw(-24,0,8),[],(320,620),540)
Q['teclear']=(mez(F(1,6,10,14,opp=14),cur(18,34,24)),Vw(184,38,0),[],(310,640),540)
Q['pinza']=P['pinza'][:3]+((345,620),520)
Q['movil']=P['movil'][:3]+((210,560),500)
Q['taza']=(mez(F(1,14,20,24,opp=44),cur(40,56,34,.5)),Vw(158,-4,90),[(taza_(),np.c_[N0,U,-A],np.array([.03,.40,.235]))],(470,380),500)
Q['billetes']=(mez(F(1,12,20,16,opp=30),cur(9,12,9,.4)),Vw(-8,0,-22),[(caja(.36,.82,.012,.012,1),R(N0,12)@R(A,16),np.array([-.03,.80,.215]))],(300,690),470)
# lápiz: pinza cerrada con el lápiz entre pulgar e índice
g2=.05
def pl(x):return mez(F(1,x[0],x[1],x[1]*.9,opp=x[2]),F(2,x[3],x[4],x[4]*.5),F(3,54,58,34),F(4,62,66,38,sp=3),F(5,66,66,38,sp=8))
def ob2(x):
    m.pose(pl(x));a,na=yema(1);b,nb=yema(2);L_=np.linalg.norm(b-a);return 60*(L_-g2)**2+.35*(1+na@nb)+.00002*((x[0]-12)**2+(x[1]-24)**2+(x[3]-50)**2+(x[4]-38)**2)
r2=minimize(ob2,[12,24,40,50,38],method='Nelder-Mead',options=dict(maxiter=600)).x
m.pose(pl(r2));a,_=yema(1);b,_=yema(2);mid2=(a+b)/2;ap=m.punto('finger2-1','h')+np.array([-.10,.0,.02]);dl=mid2-ap;dl/=np.linalg.norm(dl);e1=np.cross(dl,A);e1/=np.linalg.norm(e1)
Q['escribir']=(pl(r2),Vw(106,-8,-40),[(lapiz(),np.c_[e1,np.cross(dl,e1),dl],mid2-dl*.20)],(200,560),500)

for k_,(a_,b_) in dict(movil=(245,540),escribir=(270,520),explicar=(240,430),pulgar=(270,400),taza=(385,380),reposo=(330,290),abierta=(300,540),saludo=(300,540),senalar=(340,510),tocar=(330,520),teclear=(310,520),pinza=(345,500),puno=(320,470),billetes=(310,625)).items():
    q_=Q[k_];Q[k_]=(q_[0],q_[1],q_[2],(a_,b_),q_[4])
