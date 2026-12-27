// La parte de los momentos que mueve las piezas ya hechas del mundo. Va dentro de voces_mundo.h.
static V mo_gc[MO_MAX],mo_gd[MO_MAX],mo_nr_[MO_MAX];static float mo_R[MO_MAX];static float mo_gt[MO_MAX];static int mo_listo;
// Clases, para que dos momentos seguidos nunca sean iguales. Salto: 0 aro, 1 arco de colores, 2 corona de tapas. Ola: 0 onda, 1 volteretas en círculo. Tramo: 0 volteretas, 1 ecualizador.
static int mo_k[MO_MAX];static int mo_ok(int o){int n=0;for(int j=0;j<mo_no;j++)n+=mo_ot[j]<mo_ot[o]-.01f;return n&1;}static int mo_rk(int r){int n=0;for(int j=0;j<mo_nr;j++)n+=mo_ra[j]<mo_ra[r];return n&1;}
static float mo_libre(int k,V nr,float R){ // aire entre el aro (con sus dos postes) y las tres canicas mientras está fuera
  float S=vz_S,mi=9;V tr=v(-nr.z,0,nr.x),c=mo_gc[k];for(float t=mt[mo_gi[k]]-.8f;t<mo_gt[k]+1.4f;t+=1/60.f)for(int q=-1;q<vz_n;q++){V b=sub(q<0?vm_yo(t):vz_centro(q,t),c);float r=(q<0?.47f*S:vz[q].r)+.12f*S,x=dot(b,tr),z=dot(b,nr),g=atan2f(b.y,x),l;
    if(g<-140*PI/180)g+=2*PI;g=cl(g,-40*PI/180,220*PI/180);l=sqrtf((x-R*cosf(g))*(x-R*cosf(g))+(b.y-R*sinf(g))*(b.y-R*sinf(g))+z*z)-r;mi=fminf(mi,l);if(b.y<-.6f*R)mi=fminf(mi,hypotf(fabsf(x)-.766f*R,z)-r);}return mi;}
static void mo_prepara(void){if(mo_listo)return;mo_listo=1;for(int k=0;k<mo_ng;k++){int i=mo_gi[k],j=mo_gj[k];float t=mt[i]+ml_c[i];t=mo_gt[k]=t+(mt[j]-t)*.5f;mo_gc[k]=vm_yo(t);V d=sub(vm_yo(t+.05f),vm_yo(t-.05f));d.y=0;mo_gd[k]=d=dot(d,d)>1e-8f?norm(d):v(1,0,0);
    V l=v(-d.z,0,d.x);N=nb=0;NA=-1;ml_t=t;esc_nueva(vm_e,t,0,1,0);if(dot(l,sub(cam,mo_gc[k]))<0)l=mul(l,-1);mo_R[k]=0;static const float R_[3]={1.30f,1.45f,1.15f},A_[4]={40,30,50,20};for(int q=0;q<12&&mo_R[k]==0;q++){float an=A_[q/3]*PI/180,R=R_[q%3]*vz_S;V n=add(mul(d,cosf(an)),mul(l,sinf(an)));if(mo_libre(k,n,R)>.03f*vz_S){mo_R[k]=R;mo_nr_[k]=n;}}} for(int k=0;k<mo_ng;k++)mo_k[k]=k%3==0&&mo_R[k]==0?(k&&mo_k[k-1]==2?1:2):k%3;for(int k=1;k<mo_ng;k++)if(mo_k[k]==mo_k[k-1])mo_k[k]=mo_k[k]==1?2:1;} // si no cabe holgado, ese salto va sin aro
static float __attribute__((unused)) mo_dentro(int k,float t){return ss(mo_ra[k]-.5f,mo_ra[k]+.8f,t)*(1-ss(mo_rb[k]-.3f,mo_rb[k]+1.0f,t));}
// La cámara: se mide el ángulo del mundo en todo el recorrido, se le suma un vaivén que cambia de lado en cada momento y se suaviza junto. Siempre es un giro continuo, nunca un golpe.
static float mo_cy[VM_CM],mo_ch[VM_CM],mo_cl[VM_CM];static int mo_cn;
static float mo_lado(float t){float x=0;int k=0;for(;k<mo_ng&&t>mo_gt[k]-1.6f;k++)x=(k&1)?-11:11;return t>tfin-3.0f?0:x;}
static void mo_mide_camara(void){if(mo_cn)return;int n=(int)fminf((tfin+6)/VM_CP,VM_CM);for(int i=0;i<n;i++){float t=i*VM_CP;N=nb=0;NA=-1;ml_t=t;esc_nueva(vm_e,t,0,1,0);V d=sub(cam,tgt);float a=atan2f(d.z,d.x);if(i)a=mo_cy[i-1]+remainderf(a-mo_cy[i-1],2*PI);mo_cy[i]=a;mo_ch[i]=atan2f(d.y,hypotf(d.x,d.z));mo_cl[i]=logf(sqrtf(dot(d,d)));}
  for(int i=0;i<n;i++)mo_cy[i]+=mo_lado(i*VM_CP)*PI/180;mo_cn=n;}
static void mo_camara(float t){if(!mo_cn)return;float a=0,h=0,l=0,z=0;int c=(int)(t/VM_CP);for(int i=c-48;i<=c+49;i++){float d=(i*VM_CP-t)/1.0f,g=expf(-.5f*d*d);int j=i<0?0:i>=mo_cn?mo_cn-1:i;a+=g*mo_cy[j];h+=g*mo_ch[j];l+=g*mo_cl[j];z+=g;}
  a/=z;h=fmaxf(h/z,.07f);float L=expf(l/z);cam=add(tgt,v(L*cosf(h)*cosf(a),L*sinf(h),L*cosf(h)*sinf(a)));}
// ---- cuánto se mueve la pieza que está en p (y = cara de arriba) y golpea en el segundo tn
static float mo_nace(V p,float tn,float t);
static float mo_sube(V p,float tn,int i,float t){float S=vz_S,y=0;
  for(int k=0;k<mo_no;k++){float d=t-mo_ot[k];if(d<0||d>2.4f||mo_ok(k))continue;V q=sub(p,vm_p[mo_on[k]]);float r=hypotf(q.x,q.z)/S,e=(r-9.5f*d)/1.15f;y+=1.05f*S*mo_oa[k]*expf(-e*e)*expf(-.10f*r)*ss(.3f,1.4f,r);}
  for(int k=0;k<mo_nr;k++)if(mo_rk(k)&&tn>=mo_ra[k]-.01f&&tn<=mo_rb[k]+.01f){float d=t-tn-.30f;if(d>0)y+=.85f*S*expf(-.75f*d)*ss(0,.25f,d)*powf(sinf(PI*d/.435f+tn*3),2);}
  if(i>=0&&mo_gs[i]){float d=t-mt[i]-ml_c[i],v0=ml_out[i],Tp=1.35f*S/fmaxf(v0,1);if(d>0)y+=d<Tp?v0*d*.90f:1.215f*S*expf(-3.2f*(d-Tp))*cosf(7*(d-Tp));}
  if(y>0)for(int k=-1;k<vz_n;k++){V b=k<0?bp[0][0]:vz_centro(k,t);float R=k<0?.47f*S:vz[k].r,l=hypotf(b.x-p.x,b.z-p.z);if(l<R+.62f*S){float li=fmaxf(b.y-R-p.y-.03f*S,0),q=ss(R+.42f*S,R+.62f*S,l);if(y>li)y=li+(y-li)*q;}} // nunca le pega a una canica
  return y;}
static float mo_giro(V p,float tn,float t){for(int k=0;k<mo_nr;k++)if(!mo_rk(k)&&tn>=mo_ra[k]-.01f&&tn<=mo_rb[k]+.01f){float w=(t-tn-.34f)/.62f;if(w>0&&w<1)return w;}
  for(int k=0;k<mo_no;k++)if(mo_ok(k)){V q=sub(p,vm_p[mo_on[k]]);float r=hypotf(q.x,q.z)/vz_S,w=(t-mo_ot[k]-r/8.f)/.62f;if(r>.4f&&r<9&&w>0&&w<1&&(tn<t-w*.62f-.34f||tn>t+(1-w)*.62f+.45f))return w;}return -1;}
static V mo_vuela(V p,float tn,int i,float t){ // corona: las tapas que no se usan suben y giran alrededor de la canica
  if(i>=0)for(int k=0;k<mo_ng;k++)if(mo_k[k]==2){float a=mt[mo_gi[k]],b=mt[mo_gj[k]],d=t-a,T=b-a;if(d<0||d>T+.75f||(tn>a-.45f&&tn<b+1.0f))continue;V c=mo_gc[k];int n=0,yo=-1;for(int j=0;j<M&&n<6;j++)if(ml_toca[j]&&!(mt[j]>a-.45f&&mt[j]<b+1.0f)&&mt[j]<a+2.6f&&hypotf(vm_p[j].x-c.x,vm_p[j].z-c.z)<6.5f*vz_S){if(j==i)yo=n;n++;}if(yo<0)continue;
    float e=ss(.02f,.42f,d)*(1-ss(T-.12f,T+.7f,d)),g=yo*2*PI/n+4.2f*d,R=1.95f*vz_S;V q=v(c.x+R*cosf(g),c.y-.25f*vz_S+.30f*vz_S*sinf(2*g+k),c.z+R*sinf(g));return mul(sub(q,p),e);}return v(0,0,0);}
typedef struct{V p;float t;int i;float y,w;V ej,vu;}Mo;static Mo mo_l[MN*2];static int mo_n;
static void mo_junta(float t){mo_n=0;for(int i=0;i<M;i++)if(ml_toca[i]&&cerca(vm_p[i].x,vm_p[i].z,-2)&&mt[i]-t<3.4f)mo_l[mo_n++]=(Mo){vm_p[i],mt[i],i};
  for(int k=0;k<vz_n;k++)for(int i=0;i<vz[k].n&&mo_n<MN*2;i++)if(cerca(vz[k].p[i].x,vz[k].p[i].z,-2)&&vz[k].T[i]-t<3.4f)mo_l[mo_n++]=(Mo){vz[k].p[i],vz[k].T[i],-1};
  int m=0;for(int i=0;i<mo_n;i++){Mo q=mo_l[i];q.y=mo_sube(q.p,q.t,q.i,t);{float na=mo_nace(q.p,q.t,t);if(na!=1)q.y+=(na-1)*(q.p.y-sy+.25f*vz_S);}q.w=mo_giro(q.p,q.t,t);q.vu=mo_vuela(q.p,q.t,q.i,t);if(q.w>=0){V a=vm_en(cl(idx(q.t)+.5f,0,M-1)),b=vm_en(cl(idx(q.t)-.5f,0,M-1));a=sub(a,b);a.y=0;q.ej=dot(a,a)>1e-6f?norm(a):v(1,0,0);}mo_l[m++]=q;}mo_n=m;}
static V mo_rot(V a,V e,float g){float c=cosf(g),s=sinf(g);return add(add(mul(a,c),mul(crs(e,a),s)),mul(e,dot(e,a)*(1-c)));}
static void mo_mueve(int n0,int n1,float t){float S=vz_S;mo_junta(t);if(!mo_n)return;for(int b_=n0;b_<n1;b_++){Box*b=&B[b_];float hx=fabsf(b->x.x)*b->h.x+fabsf(b->y.x)*b->h.y+fabsf(b->z.x)*b->h.z,hz=fabsf(b->x.z)*b->h.x+fabsf(b->y.z)*b->h.y+fabsf(b->z.z)*b->h.z;if(hx>.85f*S||hz>.85f*S)continue;
    int m=-1;float me=.62f*S;for(int i=0;i<mo_n;i++){float l=hypotf(b->c.x-mo_l[i].p.x,b->c.z-mo_l[i].p.z);if(l<me){me=l;m=i;}}if(m<0)continue;Mo*q=&mo_l[m];int vu=dot(q->vu,q->vu)>1e-6f;if(fabsf(q->y)<.002f&&q->w<0&&!vu)continue;
    float Y=q->p.y-.24f*S,y=q->y,hy=fabsf(b->x.y)*b->h.x+fabsf(b->y.y)*b->h.y+fabsf(b->z.y)*b->h.z,lo_=b->c.y-hy,hi_=b->c.y+hy;if(b->c.y>q->p.y+.45f*S)continue;
    if(b->c.y>=Y){if(q->w>=0){float w=q->w,g=2*PI*w*w*(3-2*w),su=4*.95f*S*w*(1-w);V ce=v(q->p.x,q->p.y-.09f*S,q->p.z);b->c=add(add(ce,mo_rot(sub(b->c,ce),q->ej,g)),v(0,su,0));b->x=mo_rot(b->x,q->ej,g);b->y=mo_rot(b->y,q->ej,g);b->z=mo_rot(b->z,q->ej,g);b->g=fmaxf(b->g,.30f*sinf(PI*w));}if(vu){b->c=add(b->c,q->vu);b->g=fmaxf(b->g,.22f);}b->c.y+=y;}
    else if(y>.002f||y<-.002f){float al=fmaxf(Y-sy,.1f),a=y*cl((lo_-sy)/al,0,1),z=y*cl((hi_-sy)/al,0,1);if(hi_<sy+.25f*S)continue;if(b->y.y>.98f){b->c.y+=(a+z)*.5f;b->h.y+=(z-a)*.5f;}else b->c.y+=(a+z)*.5f;}}}
// ---- aro que sube del suelo antes del vuelo y se guarda después; y las chispas de la nota
static void mo_chispas(V p,float d,int n,float f,V c,int k){float S=vz_S;if(d<0||d>.85f)return;for(int i=0;i<n;i++){float a=i*2.399963f+k,r=(1.3f+1.5f*hsh(i,k+300))*f*S,vy=(4.2f+3.4f*hsh(i,k+330))*f*S;V q=add(p,v(r*d*cosf(a),vy*d-6.5f*S*d*d,r*d*sinf(a)));float z=(.055f+.05f*hsh(i,k+360))*S*(1-ss(.35f,.85f,d));if(z<.006f||q.y<sy+.02f)continue;V X=norm(v(cosf(a+7*d),.6f*sinf(9*d+i),sinf(a+7*d))),Z=norm(crs(X,UP)),Y=crs(Z,X);box(q,X,Y,Z,v(z,z,z),mix(c,v(1,.93f,.75f),.45f*(i&1)),.75f,.1f);}}
static void mo_aros(float t){float S=vz_S;V oc=hexc(0xFFB628),bl=hexc(0xFFF1D6);for(int k=0;k<mo_ng;k++){int i=mo_gi[k];float o=ss(mt[i]-1.7f,mt[i]-.75f,t)*(1-ss(mo_gt[k]+.75f,mo_gt[k]+1.5f,t)),d=t-mo_gt[k];if(mo_k[k]==0&&o>.01f&&cerca(mo_gc[k].x,mo_gc[k].z,1)){
      float pa=d>0?expf(-3.2f*d):0,R=mo_R[k]*(1+.10f*(d>0?expf(-4*d)*sinf(16*d):0)),y0=sy-1.3f*S,cy=y0+(mo_gc[k].y-y0)*o;V nr=mo_nr_[k],tr=v(-nr.z,0,nr.x),c=v(mo_gc[k].x,cy,mo_gc[k].z); // girado 40 grados: el aro se ve abierto desde la cámara; por debajo está abierto, para que la canica caiga sin rozarlo
      int m=16;float A0=-40*PI/180,A1=220*PI/180;for(int j=0;j<m;j++){float g=A0+(A1-A0)*(j+.5f)/m;V ra=add(mul(tr,cosf(g)),v(0,sinf(g),0)),ta=crs(nr,ra);box(add(c,mul(ra,R)),ta,ra,nr,v((A1-A0)*R/m*.53f,.075f*S,.10f*S),(j&1)?bl:oc,.16f+1.0f*pa,.14f);}
      for(int z=-1;z<2;z+=2){V e=add(c,mul(tr,z*R*cosf(A0)));float yb=cy+R*sinf(A0)-.02f*S,h=yb-sy;if(h>.06f){float gi=atan2f(tr.z,tr.x);for(int j=0;j<3;j++)boxy(v(e.x,sy+h*(j+.5f)/3,e.z),gi,v((.055f-.009f*j)*S,h/6,(.055f-.009f*j)*S),hexc(0xC9A46A),.3f*pa,.3f);boxy(v(e.x,yb,e.z),gi,v(.12f*S,.09f*S,.13f*S),oc,.3f*pa,.14f);boxy(v(e.x,sy+.05f*S,e.z),gi,v(.17f*S,.05f*S,.17f*S),hexc(0x6A5A50),0,.1f);}}
      mo_chispas(c,d,10,.8f,oc,k+40);}
    if(mo_k[k]==1){static const int AR[6]={0xFF3E5E,0xFF8A1E,0xFFD21E,0x3CCB4E,0x1EA8F0,0x8A4CF0};float a=mt[i]+ml_c[i]+.05f,z=mt[mo_gj[k]]-.03f;int m=22;for(int j=0;j<m;j++){float x=a+(z-a)*(j+.5f)/m,e=t-x-.27f;if(e<0)continue;float f=t-mt[mo_gj[k]]-.10f-.028f*j;if(f>1)continue;V q=vm_yo(x),n=sub(vm_yo(x+.012f),vm_yo(x-.012f));float L=sqrtf(dot(n,n));V X=mul(n,1/L),W=norm(crs(X,UP)),Y=crs(W,X);L=L/.024f*(z-a)/m*.5f;
        float o=ss(0,.09f,e),su=1;if(f>0){q.y-=8*S*f*f;su=1-ss(.35f,.9f,f);X=mo_rot(X,W,5*f);Y=mo_rot(Y,W,5*f);}if(q.y<sy||su<.02f)continue;box(q,X,Y,W,v(fminf(L*.92f,.5f*S)*o*su,.085f*S*o*su,.26f*S*o*su),mul(hexc(AR[j*6/m]),.72f),.05f+.35f*expf(-6*e),.10f);}} // el arco queda dibujado detrás de la canica y cae cuando ella aterriza
    for(int q=0;q<2;q++){int j=q?mo_gj[k]:i;V p=vm_p[j];float d=t-mt[j];if(d<0||d>1.1f)continue;mo_chispas(p,d,q?8:12,q?.85f:1.15f,q?hexc(0xFFC21E):hexc(0xFF7A2A),k+20*q);}}}

#include "fuegos.h"
