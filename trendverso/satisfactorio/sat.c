// Motor de videos satisfactorios (My Marble World): siete máquinas de canicas que tocan la partitura.
// Uso: sat partitura.txt W H f0 f1 fps semilla -> rgb24 por stdout. Partitura: "E tipo t0 t1 paleta", "N t midi vel voz", "F t" (acorde final)
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
typedef struct{float x,y,z;} V;
static inline V v(float x,float y,float z){return (V){x,y,z};}
static inline V add(V a,V b){return v(a.x+b.x,a.y+b.y,a.z+b.z);}
static inline V sub(V a,V b){return v(a.x-b.x,a.y-b.y,a.z-b.z);}
static inline V mul(V a,float s){return v(a.x*s,a.y*s,a.z*s);}
static inline V had(V a,V b){return v(a.x*b.x,a.y*b.y,a.z*b.z);}
static inline float dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
static inline V crs(V a,V b){return v(a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x);}
static inline V norm(V a){return mul(a,1/sqrtf(dot(a,a)+1e-20f));}
static inline V mix(V a,V b,float t){return add(mul(a,1-t),mul(b,t));}
static inline float cl(float x,float a,float b){return x<a?a:x>b?b:x;}
static inline float ss(float a,float b,float x){x=cl((x-a)/(b-a),0,1);return x*x*(3-2*x);}
#define PI 3.14159265f
#define UP v(0,1,0)
static V hexc(int h){float r=((h>>16)&255)/255.f,g=((h>>8)&255)/255.f,b=(h&255)/255.f;return v(powf(r,2.2f),powf(g,2.2f),powf(b,2.2f));}
// ---------- partitura
#define MN 4096
static float nt[MN],nve[MN];static int nm[MN],nv[MN],nn;static int lo=127,hi=0;
static float et[34];static int nE;   // etapas de un mundo continuo: et[i] = segundo en que empieza la etapa i; et[nE] = final
typedef struct{int k,p;float a,b;}Esc;static Esc es[32];static int ne;static float tfin=1e9f;static int seed;
static float hsh(int i,int j){unsigned x=(unsigned)i*374761393u+(unsigned)j*668265263u+(unsigned)seed*974711u;x=(x^(x>>13))*1274126177u;x^=x>>16;return (x&0xffffff)/16777216.f;}
// ---------- paletas: fondo arriba, fondo abajo, suelo, neutro, ambiente bajo, ambiente alto, noche, 9 tonos
typedef struct{int a,b,s,n,l,h;float noche;int t[9];}Pal;
static const Pal PP[]={
 {0xF9E6CF,0xF0B795,0xF3CDB0,0xFBF1E4,0xE3A48A,0xF6EEE8,0,{0x3D5A98,0x2E86AB,0x1FA8A0,0x57B56A,0xB9C94B,0xF5C445,0xF59A3E,0xEE6A4C,0xDE4568}},
 {0xDDF3EA,0x9FD8C6,0xBFE6D8,0xF7FBF6,0x7DBBA8,0xF0F8F4,0,{0x2B4C7E,0x3A7CA5,0x2FA79B,0x8CC152,0xE9D25B,0xFFB347,0xFF8552,0xE85D75,0xB5488C}},
 {0xE9E1FA,0xB7A3E3,0xCFC0EE,0xFBF8FF,0x9A83CF,0xF3EEFC,0,{0x4B3F92,0x5E60CE,0x4EA8DE,0x56CFC3,0x9BE08B,0xFFE066,0xFFA94D,0xFF7096,0xE0479E}},
 {0xD9EEFB,0x8EC5EA,0xB4DBF3,0xFAFDFF,0x74A9D2,0xEFF7FD,0,{0x1D4E89,0x00779E,0x00A6A6,0x6CC17A,0xD6DB59,0xFCD34D,0xF79256,0xF25C54,0xC8428A}},
 {0xFDEFD8,0xF6C667,0xF8DA9C,0xFFFBF2,0xDFA24E,0xFFF6E6,0,{0x264653,0x2A7F8E,0x2A9D8F,0x7DB46C,0xE9C46A,0xF4A261,0xEE8959,0xE76F51,0xC4416B}},
 {0x1B2145,0x0B0E24,0x161B3A,0x2C3464,0x161A3A,0x3A4684,1,{0x4361EE,0x4895EF,0x4CC9F0,0x2EE6A8,0xB8F04A,0xFFE14D,0xFFA13D,0xFF5D73,0xF72585}},
 {0xFFE3E3,0xF7A6B8,0xFBC6CF,0xFFF7F5,0xDB8699,0xFFEFF0,0,{0x5B4B8A,0x4D7EA8,0x37A6A6,0x73C08A,0xDCE07A,0xFFD166,0xFF9F68,0xF76C6C,0xC9407F}}};
static const Pal*P;
static V pc(int m){float t=cl((m-lo)/(float)(hi>lo?hi-lo:1),0,1)*8;int i=(int)t;if(i>7)i=7;return mix(hexc(P->t[i]),hexc(P->t[i+1]),t-i);}
// ---------- cajas + BVH
#define MB 5200
typedef struct{V c,x,y,z,h,col;float g,gl;int tx;}Box;
static Box B[MB];static int N;
// Árbol de grupos (25 dic 2026): las piezas cercanas van en un grupo y los grupos dentro de otros, de cuatro en cuatro; un rayo descarta el grupo entero sin mirar sus piezas.
typedef struct{float a[3],b[3];int l,n;}Nd;static Nd nd[MB*2+140];static int nnd;static int ord[MB+64];static float ba[MB+64][3],bb[MB+64][3];
typedef struct{float c[3][2][4];int h[4],n[4],k;}N4;static N4 n4[MB*2+140];static int nn4;   // c[eje][mín/máx][hijo]; n>0 = hoja con n piezas desde h
static void box(V c,V x,V y,V z,V h,V col,float g,float gl){if(N<MB)B[N++]=(Box){c,x,y,z,h,col,g,gl};}
static void boxy(V c,float yaw,V h,V col,float g,float gl){float s=sinf(yaw),k=cosf(yaw);box(c,v(k,0,s),UP,v(-s,0,k),h,col,g,gl);}
static float area(const float*a,const float*b){float x=b[0]-a[0],y=b[1]-a[1],z=b[2]-a[2];return x*y+y*z+z*x;}
static void crece(float*a,float*b,const float*c,const float*d){for(int k=0;k<3;k++){a[k]=fminf(a[k],c[k]);b[k]=fmaxf(b[k],d[k]);}}
#define CUB 12
static void bv(int id,int s,int n){Nd*d=&nd[id];float ca[3]={1e9f,1e9f,1e9f},cb[3]={-1e9f,-1e9f,-1e9f};for(int k=0;k<3;k++){d->a[k]=1e9f;d->b[k]=-1e9f;}
  for(int i=s;i<s+n;i++){int o=ord[i];crece(d->a,d->b,ba[o],bb[o]);for(int k=0;k<3;k++){float c=ba[o][k]+bb[o][k];ca[k]=fminf(ca[k],c);cb[k]=fmaxf(cb[k],c);}}
  d->l=s;d->n=n;if(n<=1)return;
  float mejor=1e30f;int me=-1,mc=0;     // corte que deja los grupos más compactos
  for(int e=0;e<3;e++){float an=cb[e]-ca[e];if(an<1e-6f)continue;float A[CUB][3],D[CUB][3],izq[CUB];int q[CUB]={0};for(int i=0;i<CUB;i++)for(int k=0;k<3;k++){A[i][k]=1e9f;D[i][k]=-1e9f;}
    for(int i=s;i<s+n;i++){int o=ord[i],c=(int)((ba[o][e]+bb[o][e]-ca[e])/an*(CUB*.9999f));if(c<0)c=0;if(c>=CUB)c=CUB-1;q[c]++;crece(A[c],D[c],ba[o],bb[o]);}
    float x[3]={1e9f,1e9f,1e9f},y[3]={-1e9f,-1e9f,-1e9f};int m=0;for(int i=0;i<CUB-1;i++){crece(x,y,A[i],D[i]);m+=q[i];izq[i]=m?area(x,y)*m:1e29f;}
    for(int k=0;k<3;k++){x[k]=1e9f;y[k]=-1e9f;}m=0;for(int i=CUB-1;i>0;i--){crece(x,y,A[i],D[i]);m+=q[i];float c=m?izq[i-1]+area(x,y)*m:1e29f;if(c<mejor){mejor=c;me=e;mc=i;}}}
  float ar=area(d->a,d->b);if(n<=4&&(me<0||mejor+.9f*ar>=ar*n))return;
  int m=0;if(me>=0&&mejor<1e28f){float an=cb[me]-ca[me];for(int i=s;i<s+n;i++){int o=ord[i],c=(int)((ba[o][me]+bb[o][me]-ca[me])/an*(CUB*.9999f));if(c<0)c=0;if(c>=CUB)c=CUB-1;if(c<mc){ord[i]=ord[s+m];ord[s+m]=o;m++;}}}
  if(m<=0||m>=n)m=n/2;
  int l=nnd;nnd+=2;d->l=l;d->n=0;bv(l,s,m);bv(l+1,s+m,n-m);}
static int junta4(int id){int h[4],k=1;h[0]=id;while(k<4){int m=-1;float a=-1;for(int i=0;i<k;i++)if(!nd[h[i]].n){float q=area(nd[h[i]].a,nd[h[i]].b);if(q>a){a=q;m=i;}}if(m<0)break;int l=nd[h[m]].l;h[m]=l;h[k++]=l+1;}
  int r=nn4++;N4*q=&n4[r];q->k=k;for(int i=0;i<4;i++)for(int e=0;e<3;e++){q->c[e][0][i]=i<k?nd[h[i]].a[e]:1e9f;q->c[e][1][i]=i<k?nd[h[i]].b[e]:1e9f;}
  for(int i=0;i<4;i++){q->h[i]=i<k?nd[h[i]].l:0;q->n[i]=i<k?nd[h[i]].n:0;}
  for(int i=0;i<k;i++)if(!nd[h[i]].n){int g=junta4(h[i]);n4[r].h[i]=g;}
  return r;}
// ---------- bolas, suelo, cilindro
#define MBL 64
static V bp[4][MBL],*bs;static float br[MBL];static V bcol[MBL];static int nb,nT;
static void bvh(void){for(int i=0;i<N;i++){Box*b=&B[i];float e[3]={fabsf(b->x.x)*b->h.x+fabsf(b->y.x)*b->h.y+fabsf(b->z.x)*b->h.z,fabsf(b->x.y)*b->h.x+fabsf(b->y.y)*b->h.y+fabsf(b->z.y)*b->h.z,fabsf(b->x.z)*b->h.x+fabsf(b->y.z)*b->h.y+fabsf(b->z.z)*b->h.z},c[3]={b->c.x,b->c.y,b->c.z};
    ord[i]=i;for(int k=0;k<3;k++){ba[i][k]=c[k]-e[k]-1e-4f;bb[i][k]=c[k]+e[k]+1e-4f;}}
  int n=N;for(int b=0;b<nb;b++,n++){ord[n]=n;for(int k=0;k<3;k++){ba[n][k]=1e9f;bb[n][k]=-1e9f;}for(int s=0;s<4;s++){float c[3]={bp[s][b].x,bp[s][b].y,bp[s][b].z};for(int k=0;k<3;k++){ba[n][k]=fminf(ba[n][k],c[k]-br[b]);bb[n][k]=fmaxf(bb[n][k],c[k]+br[b]);}}}
  nnd=1;nn4=0;nT=n;if(n){bv(0,0,n);junta4(0);}}
static int suelo;static float sy,sr0,sr1;static V sc;static float rcil;
static V cam,tgt;static float fov=37.5f,nie0=1e9f,nie1=2e9f,niey=0,nieu0=1e9f,nieu1=2e9f;
static float hit(V o,V d,float tm,int*id,int nob,int any){
  float best=tm;int bi=-1;
  if(nT){float o3[3]={o.x,o.y,o.z},i3[3]={1/d.x,1/d.y,1/d.z};int sg[3]={d.x<0,d.y<0,d.z<0};int st[256],sn[256],sp=0;float sd[256];st[0]=0;sn[0]=0;sd[0]=0;sp=1;
    while(sp){sp--;if(sd[sp]>=best)continue;int hn=sn[sp],h0=st[sp];
      if(!hn){N4*q=&n4[h0];float tn[4],tf[4];const float*x0=q->c[0][sg[0]],*x1=q->c[0][!sg[0]],*y0=q->c[1][sg[1]],*y1=q->c[1][!sg[1]],*z0=q->c[2][sg[2]],*z1=q->c[2][!sg[2]];
        for(int k=0;k<4;k++){tn[k]=fmaxf(fmaxf((x0[k]-o3[0])*i3[0],(y0[k]-o3[1])*i3[1]),(z0[k]-o3[2])*i3[2]);tf[k]=fminf(fminf((x1[k]-o3[0])*i3[0],(y1[k]-o3[1])*i3[1]),(z1[k]-o3[2])*i3[2]);}
        int b0=sp;for(int k=0;k<q->k;k++)if(tn[k]<=tf[k]&&tf[k]>0&&tn[k]<best){int j=sp++;while(j>b0&&sd[j-1]<tn[k]){st[j]=st[j-1];sn[j]=sn[j-1];sd[j]=sd[j-1];j--;}st[j]=q->h[k];sn[j]=q->n[k];sd[j]=tn[k];}
        continue;}
      for(int j=h0;j<h0+hn;j++){int i=ord[j];if(i>=N){int b=i-N;if(b!=nob){V q=sub(o,bs[b]);float Bq=dot(q,d);if(Bq<0){float C=dot(q,q)-br[b]*br[b],D=Bq*Bq-C;if(D>0){float t=-Bq-sqrtf(D);if(t>1e-3f&&t<best){best=t;bi=10000+b;if(any){*id=bi;return best;}}}}}continue;}Box*b=&B[i];V p=sub(o,b->c);
        float jx=1/dot(d,b->x),jy=1/dot(d,b->y),jz=1/dot(d,b->z);float ax=-dot(p,b->x)*jx,ay=-dot(p,b->y)*jy,az=-dot(p,b->z)*jz,kx=fabsf(jx)*b->h.x,ky=fabsf(jy)*b->h.y,kz=fabsf(jz)*b->h.z;
        float nn=fmaxf(fmaxf(ax-kx,ay-ky),az-kz),ff=fminf(fminf(ax+kx,ay+ky),az+kz);
        if(nn<ff&&nn>1e-3f&&(nn<best-2e-5f||(nn<best+2e-5f&&(bi<0?nn<best:i<bi)))){best=nn;bi=i;   /* dos caras en el mismo plano: siempre gana la misma, sin parpadeo */ if(any){*id=i;return best;}}}}}
  if(rcil>0){float A=d.x*d.x+d.z*d.z,Bq=o.x*d.x+o.z*d.z,C=o.x*o.x+o.z*o.z-rcil*rcil,D=Bq*Bq-A*C;if(D>0){float t=(-Bq-sqrtf(D))/A;if(t>1e-3f&&t<best){best=t;bi=20000;}}}
  if(suelo&&d.y<0){float t=(sy-o.y)/d.y;if(t>1e-3f&&t<best){best=t;bi=30000;}}
  *id=bi;return best;}
static unsigned rs;static inline float rnd(void){rs^=rs<<13;rs^=rs>>17;rs^=rs<<5;return (rs>>8)*(1/16777216.f);}
static V L,LX,LY,cT,cB,aL,aH;static float DAc=PI/8,DHc=.30f;
static V env(V d){float y=d.y*.5f+.5f;V c=P->noche?mix(v(.10f,.10f,.30f),v(.55f,.60f,1.0f),ss(.2f,.95f,y)):mix(mul(cB,.9f),mix(cT,v(1,1,1),.35f),ss(0,.75f,y));
  float a=dot(d,L);c=add(c,mul(v(1,.96f,.9f),3.2f*ss(.90f,.94f,a)));V l2=norm(v(-L.x-.3f,.45f,-L.z+.4f));c=add(c,mul(v(.8f,.92f,1),1.3f*ss(.93f,.96f,dot(d,l2))));return c;}
typedef struct{V p,n,c;float g,gl;int k;}S;
static V piso(V p);static void cara(S*s,Box*b,V l);
static S surf(V o,V d,float t,int id){S s;s.p=add(o,mul(d,t));s.g=0;s.gl=.04f;s.k=0;
  if(id==30000){s.n=UP;s.c=piso(s.p);s.gl=.02f;}
  else if(id==20000){s.n=norm(v(s.p.x,0,s.p.z));float a=atan2f(s.p.z,s.p.x);float q=(a/DAc+s.p.y/DHc)/16;q-=floorf(q);float e=ss(.42f,.44f,q)*(1-ss(.56f,.58f,q));s.c=mix(hexc(P->n),mix(cB,hexc(P->n),.25f),e);}
  else if(id>=10000){int b=id-10000;s.n=norm(sub(s.p,bs[b]));s.k=b+1;s.c=bcol[b];}
  else{Box*b=&B[id];V q=sub(s.p,b->c);float l[3]={dot(q,b->x),dot(q,b->y),dot(q,b->z)},h[3]={b->h.x,b->h.y,b->h.z},w[3],m=0;
    for(int j=0;j<3;j++){float r=fminf(.035f,h[j]);float e=fabsf(l[j])-(h[j]-r);w[j]=e>0?copysignf(e/r,l[j]):0;m+=w[j]*w[j];}
    m=1/sqrtf(m+1e-9f);s.n=mul(add(add(mul(b->x,w[0]),mul(b->y,w[1])),mul(b->z,w[2])),m);s.c=b->col;s.g=b->g;s.gl=b->gl;if(b->tx)cara(&s,b,v(l[0],l[1],l[2]));}
  return s;}
static inline float fr1(float x);static int suave;static float g0,g1,g2,g3;static inline float fr1(float x){return x-floorf(x);}
static void luz(S s,int ns,int na,float*osh,float*oao){int id;V n=s.n,pp=add(s.p,mul(n,.004f));float r0=suave?g0:rnd(),r1=suave?g1:rnd(),sh=0,nl=dot(n,L);
  if(nl>0){for(int i=0;i<ns;i++){float r=.17f*sqrtf((i+(suave?g2:rnd()))/ns),a=2.399963f*i+6.2832f*r0;V l=norm(add(L,add(mul(LX,r*cosf(a)),mul(LY,r*sinf(a)))));if(hit(pp,l,40,&id,-1,1)>=40)sh+=1;}sh/=ns;}
  float ao=0;V tx=fabsf(n.y)<.9f?norm(v(n.z,0,-n.x)):v(1,0,0),ty=crs(n,tx);
  for(int i=0;i<na;i++){float u=(i+(suave?g3:rnd()))/na,r=sqrtf(u),a=2.399963f*i+6.2832f*r1;V l=add(add(mul(tx,r*cosf(a)),mul(ty,r*sinf(a))),mul(n,sqrtf(1-u)));float h=hit(pp,l,2.2f,&id,-1,0);ao+=h>=2.2f?1:.45f*h/2.2f;}
  *osh=sh;*oao=ao/na;}
static V color(S s,V d,float sh,float ao){V n=s.n;float nl=fmaxf(dot(n,L),0),N0=P->noche;V amb=mix(aL,aH,n.y*.5f+.5f);
  V c=had(s.c,add(mul(N0?v(.62f,.72f,1.0f):v(1,.93f,.82f),(N0?1.0f:2.0f)*nl*sh),mul(amb,(N0?1.5f:.72f)*ao)));
  V hf=norm(sub(L,d));c=add(c,mul(v(1,.97f,.92f),powf(fmaxf(dot(n,hf),0),90)*.5f*sh));
  if(s.g>0)c=add(c,mul(mix(s.c,v(1,.95f,.8f),N0?.12f:.35f),s.g*(N0?1.6f:.95f)));
  return c;}
static V shade(S s,V d,int ns,int na){float a,b;luz(s,ns,na,&a,&b);return color(s,d,a,b);}
// ---------- mundo continuo (un solo escenario por video; el autor, 24 dic 2026)
static int un_mundo,NA;static float bruma0=8.5f,bruma1=16.5f,solx=.42f,soly=.80f,solz=.36f;static V (*piso_p)(V)=0;static V (*cielo_p)(V d,V bg)=0;
static void adorno(void){NA=N;}                      // desde aquí, las cajas son decorado: luz más barata y se pierden en la bruma
static int etapa(float t){int i=0;while(i<nE-1&&t>=et[i+1])i++;return i;}
static float nace(int i,float t,float dura){return i<=0?1:ss(et[i]-dura,et[i],t);}   // 0→1 mientras se construye la etapa i; ya está lista cuando empieza
static int cerca(float x,float z,float r){return hypotf(x-tgt.x,z-tgt.z)<bruma1+r;}  // ¿vale la pena dibujarlo?
// ---------- escenas
static int Mi[MN],Bi[MN],M,Q;static float mt[MN],qt[MN];static V mp[MN],qp[MN];
static float idx(float t){if(M<2)return 0;if(t<=mt[0])return (t-mt[0])/(mt[1]-mt[0]);int i=0;for(int j=1;j<M;j++)i+=(t>=mt[j]);if(i<M-1)return i+(t-mt[i])/(mt[i+1]-mt[i]);return M-1+(t-mt[M-1])/(mt[M-1]-mt[M-2]);}
static float sidx(float t){float s=0;for(int i=-8;i<=8;i++)s+=idx(t+i*.07f);return s/17;}
static V hop(float t,const float*T,const V*p,int n,float g,float hmax){
  if(n<1)return v(0,-99,0);
  if(t<T[0]){float d=T[0]-t;V e=n>1?mul(sub(p[1],p[0]),-.8f*d):v(0,0,0);return v(p[0].x+e.x,p[0].y+2.5f*d+9*d*d,p[0].z+e.z);}
  int i=0;for(int j=1;j<n;j++)i+=(t>=T[j]);V a=p[i],b;float dt;
  if(i<n-1){b=p[i+1];dt=T[i+1]-T[i];}else{dt=i>0?T[i]-T[i-1]:.4f;b=i>0?add(a,sub(a,p[i-1])):a;}
  float u=(t-T[i])/dt;float H=fminf(g*dt*dt/8,hmax);V r=mix(a,b,u);r.y+=4*H*u*(1-u);return r;}
static float gl(float d,float k){return d<0?0:expf(-k*d);}
static float spr(float d){return d<0?0:-.10f*expf(-7*d)*sinf(24*d);}
static V oro,azul;
static void bola(int s,V p,float r,V c){bp[s][nb]=p;br[nb]=r;bcol[nb]=c;}
static float onda(float x,float z,float t,V*tint,float*w){float y=0;*w=0;*tint=v(0,0,0);
  for(int i=0;i<M;i++){float d=t-mt[i];if(d<0||d>4)continue;float r=hypotf(x-mp[i].x,z-mp[i].z),e=(r-3.4f*d)/.52f,q=expf(-e*e);
    y+=.40f*expf(-1.2f*d)*q-.20f*expf(-9*d)*expf(-r*r/.25f);float k=q*expf(-.95f*d);*tint=add(*tint,mul(pc(nm[Mi[i]]),k));*w+=k;}
  if(*w>1e-4f)*tint=mul(*tint,1/ *w);*w=fminf(*w,1);return y;}
static void prep(Esc e){M=Q=0;for(int i=0;i<nn;i++)if(nt[i]>=e.a-.001f&&nt[i]<e.b-.001f){if(nv[i]==0){Mi[M]=i;mt[M++]=nt[i];}else if(nv[i]==1){Bi[Q]=i;qt[Q++]=nt[i];}}
  lo=127;hi=0;for(int i=0;i<M;i++){int m=nm[Mi[i]];if(m<lo)lo=m;if(m>hi)hi=m;}if(e.k==2)for(int i=0;i<Q;i++){int m=nm[Bi[i]];if(m<lo)lo=m;if(m>hi)hi=m;}}
static void torre(float x,float z,float y,float w,float h,float g,int c,int hondo);static void arbolito(float x,float z,float y,float e,int c);static V tono(int i,float k);   // piezas de decorado de mundos.h
#ifdef NUEVAS
#include NUEVAS   // escenas 7 en adelante: carpeta escenas/ (las une __main__.py)
#else
static void nueva(Esc e,float t,int s,int todo,float u){}
#endif
static void escena(Esc e,float t,int s){ // s<0: arma todo; s 0..3: solo posiciones de bolas para el desenfoque
  int todo=s<0;if(todo)s=0;float dur=e.b-e.a,u=cl((t-e.a)/dur,0,1);
  if(todo){N=0;nb=0;suelo=0;rcil=0;NA=-1;bruma0=8.5f;bruma1=16.5f;nie0=1e9f;nie1=2e9f;nieu0=1e9f;nieu1=2e9f;fov=37.5f;}
  nb=0;
  if(e.k==0){ // escalera de caracol
    DAc=PI/8;DHc=.30f;
    for(int i=0;i<M;i++)mp[i]=v(1.28f*cosf(i*DAc),-i*DHc+.30f,1.28f*sinf(i*DAc));
    for(int i=0;i<Q;i++){float a=idx(qt[i]);qp[i]=v(2.42f*cosf(a*DAc),-a*DHc+.415f,2.42f*sinf(a*DAc));}
    if(todo){rcil=.42f;for(int k=-18;k<M+22;k++){int j=((k%M)+M)%M;float d=k>=0&&k<M?t-mt[k]:-1,a=k*DAc;boxy(v(1.02f*cosf(a),-k*DHc+spr(d),1.02f*sinf(a)),a,v(.68f,.075f,.215f),pc(nm[Mi[j]]),gl(d,3.2f),.05f);}
      for(int i=0;i<Q;i++){float k=idx(qt[i]),a=k*DAc,d=t-qt[i];boxy(v(2.42f*cosf(a),-k*DHc+spr(d)*1.1f,2.42f*sinf(a)),a,v(.56f,.075f,.42f),hexc(P->n),gl(d,3.2f),.05f);boxy(v(1.2f*cosf(a),-k*DHc-.17f,1.2f*sinf(a)),a,v(.8f,.022f,.022f),hexc(0xC9A46A),0,.3f);}
      float q=sidx(t),yc=-q*DHc,ca=q*DAc+.56f,R=8.6f-1.4f*ss(.0f,.25f,1-u)*0;cam=v(R*cosf(ca),yc+4.6f,R*sinf(ca));tgt=v(0,yc-.35f,0);niey=yc;nie0=1.8f;nie1=7.2f;nieu0=2.3f;nieu1=4.3f;}
    bola(s,hop(t,mt,mp,M,46,1.0f),.225f,oro);nb++;if(Q){bola(s,hop(t,qt,qp,Q,8,1.5f),.34f,azul);nb++;}
  }else if(e.k==1){ // zigzag en la pared
    static float yy[MN],sx[MN];float y=0;for(int i=0;i<M;i++){float w=.62f+.42f*hsh(i,1);sx[i]=(i&1)?w:-w;yy[i]=y;float dt=i<M-1?mt[i+1]-mt[i]:.3f;y-=fmaxf(.75f,2.7f*dt);}
    float ti=.30f;for(int i=0;i<M;i++){float sg=sx[i]>0?1:-1;V n=v(-sg*sinf(ti),cosf(ti),0);mp[i]=add(v(sx[i],yy[i],0),mul(n,.09f+.23f));}
    float yc=0;for(int j=-8;j<=8;j++)yc+=hop(cl(t+j*.09f,mt[0],1e9f),mt,mp,M,0,0).y;yc/=17;
    if(todo){box(v(0,yc-1,-.75f),v(1,0,0),UP,v(0,0,1),v(9,14,.25f),mix(hexc(P->s),hexc(P->n),.35f),0,.02f);
      for(int i=0;i<M;i++){float sg=sx[i]>0?1:-1,d=t-mt[i],a=ti-(d<0?0:.35f*expf(-6*d)*sinf(20*d));V x=v(cosf(a),sg*sinf(a),0),n=v(-sg*sinf(a),cosf(a),0);
        box(v(sx[i]+sg*.12f,yy[i]+sg*sg*.036f,0),x,n,v(0,0,1),v(.56f,.09f,.44f),pc(nm[Mi[i]]),gl(d,3.2f),.05f);
        box(v(sx[i]+sg*.30f,yy[i]-.12f,-.3f),v(1,0,0),UP,v(0,0,1),v(.05f,.05f,.3f),hexc(0xC9A46A),0,.3f);}
      for(int i=0;i<Q;i++){V p=hop(qt[i],mt,mp,M,0,0);float d=t-qt[i];for(int j=-1;j<=1;j+=2){float sz=.36f+.10f*gl(d,4)*sinf(PI*cl(d*3,0,1));box(v(j*1.95f,p.y-.4f,-.36f),v(.7071f,.7071f,0),v(-.7071f,.7071f,0),v(0,0,1),v(sz,sz,.14f),hexc(P->n),gl(d,2.4f),.05f);}}
      cam=v(2.3f*sinf(.5f*(t-e.a)*.6f-.7f),yc+1.5f,7.4f);tgt=v(0,yc-.55f,-.2f);}
    bola(s,hop(t,mt,mp,M,40,.45f),.23f,oro);nb++;
  }else if(e.k==2){ // marimba
    int us[128]={0},pos[128],n=0;for(int i=0;i<M;i++)us[nm[Mi[i]]]=1;for(int i=0;i<Q;i++)us[nm[Bi[i]]]=1;for(int i=0;i<128;i++)if(us[i])pos[i]=n++;
    float dz=n>14?8.4f/n:.62f;float z0=(n-1)*dz/2;
    for(int i=0;i<M;i++)mp[i]=v(.42f,.09f+.25f,z0-pos[nm[Mi[i]]]*dz);for(int i=0;i<Q;i++)qp[i]=v(-.45f,.09f+.30f,z0-pos[nm[Bi[i]]]*dz);
    if(todo){suelo=1;sy=-.75f;sr0=6;sr1=13;
      for(int m=0;m<128;m++)if(us[m]){float z=z0-pos[m]*dz,d=1e9f;for(int i=0;i<M;i++)if(nm[Mi[i]]==m&&t>=mt[i])d=fminf(d,t-mt[i]);for(int i=0;i<Q;i++)if(nm[Bi[i]]==m&&t>=qt[i])d=fminf(d,t-qt[i]);
        float l=1.85f-.85f*pos[m]/(float)n;boxy(v(0,d<1e8f?spr(d)*.8f:0,z),0,v(l,.09f,dz*.40f),pc(m),d<1e8f?gl(d,3.2f):0,.06f);
        for(int j=-1;j<=1;j+=2)boxy(v(j*l*.62f,.115f,z),0,v(.045f,.02f,.045f),hexc(0xC9A46A),0,.3f);}
      for(int j=-1;j<=1;j+=2){float a=j*.085f;boxy(v(j*.93f,-.25f,0),a,v(.08f,.12f,z0+.5f),hexc(P->n),0,.05f);for(int q=-1;q<=1;q+=2)boxy(v(j*(.93f-q*-.0f),-.55f,q*(z0+.1f)),0,v(.09f,.22f,.09f),hexc(P->n),0,.05f);}
      float a=.42f*sinf(.33f*(t-e.a)-.8f);float R=cl(7.6f+.26f*n,9.4f,12.f)-.9f*u;cam=v(R*.68f*sinf(a),R*.66f,R*.76f*cosf(a));tgt=v(0,-.1f,-.15f);}
    bola(s,hop(t,mt,mp,M,30,1.7f),.25f,oro);nb++;if(Q){bola(s,hop(t,qt,qp,Q,30,2.1f),.30f,azul);nb++;}
  }else if(e.k==3){ // fichas de dominó en espiral
    int n=M+10;static V dp[MN],df[MN];float th=2.6f*PI,gap=.37f,b0=.30f;for(int i=0;i<n;i++){float r=.5f+b0*th;float sg=(seed&1)?-1:1;dp[i]=v(r*cosf(th),0,sg*r*sinf(th));df[i]=norm(v(-r*sinf(th)+b0*cosf(th),0,sg*(r*cosf(th)+b0*sinf(th))));th+=gap/sqrtf(r*r+b0*b0);}
    float H=1.12f,E=.13f;
    float k=cl(sidx(t),0,n-2);int i0=(int)k;V foco=mix(dp[i0],dp[i0+1],k-i0);
    if(todo){suelo=1;sy=0;sr0=9;sr1=17;
      for(int i=0;i<n;i++){float dt=i<M-1?mt[i+1]-mt[i]:.156f,d=i<M?t-mt[i]:-1;float a=d<=0?0:fminf(.24f*powf(d/dt,1.5f),i==M-1?1.18f:1.18f);if(i>=M)a=0;if(i==M-1)a=fminf(a,.24f);
        V f=df[i],uu=add(mul(UP,cosf(a)),mul(f,sinf(a))),ff=sub(mul(f,cosf(a)),mul(UP,sinf(a))),pv=add(dp[i],mul(f,E/2));V c=add(sub(pv,mul(ff,E/2)),mul(uu,H/2));int m=i<M?nm[Mi[i]]:nm[Mi[i-M]];
        box(c,crs(uu,ff),uu,ff,v(.29f,H/2,E/2),pc(m),gl(d,4.0f),.06f);}
      float a=.9f+.35f*(t-e.a)*.35f,R=6.6f+5.2f*ss(.55f,1,u);V fo=mul(foco,1-ss(.55f,1,u));cam=add(fo,v(R*.62f*cosf(a),R*.95f,R*.62f*sinf(a)));tgt=add(fo,v(0,.2f,0));}
    {float d=mt[0]-t;V p=sub(dp[0],mul(df[0],E/2+.27f+(d>0?3.2f*d:-.0f)));p.y=.27f;bola(s,p,.27f,oro);nb++;}
    for(int i=0;i<Q;i++){} 
  }else if(e.k==4){ // torre que se arma
    float h=.17f;int top=0;for(int i=0;i<M;i++)if(t>=mt[i])top=i+1;float kk=cl(sidx(t),0,M);
    if(todo){suelo=1;sy=0;sr0=6;sr1=14;
      boxy(v(0,.1f,0),0,v(1.75f,.1f,1.75f),hexc(P->n),0,.05f);
      for(int i=0;i<M;i++){float d=t-mt[i];float y=.2f+h+2*h*i,f=0;if(d<-.55f)continue;if(d<0){f=16*d*d*.9f+1.2f*-d;}
        float sq=0;for(int j=i;j<M&&j<i+7;j++){float q=t-mt[j];if(q>0)sq+=-.05f*expf(-8*q)*sinf(26*q)*(1-(j-i)/7.f);}
        float w=1.18f+.34f*sinf(i*.42f+hsh(3,3)*6);float a=i*.17f+(d<0?d*1.6f:0);boxy(v(0,y+f+sq*(i+1)*.12f,0),a,v(w,h-.012f,w),pc(nm[Mi[i]]),gl(d,3.0f),.05f);}
      float a=.7f+.42f*(t-e.a),yc=.2f+2*h*kk;float R=8.8f+.05f*kk;cam=v(R*cosf(a),yc+3.6f,R*sinf(a));tgt=v(0,yc-.9f,0);}
    (void)top;{float d=t-(e.b-.32f);float y=.2f+2*h*M+.28f+(d<0?18*d*d-1.0f*d:.0f);if(d>-.7f){bola(s,v(0,y,0),.28f,oro);nb++;}}
  }else if(e.k==5){ // mar de cubos
    int nx=8,nz=13;float g=.50f;
    for(int i=0;i<M;i++){float a=i*2.0f+hsh(i,7)*1.2f,r=.35f+1.15f*hsh(i,9);mp[i]=v(roundf(r*cosf(a)/g)*g,0,roundf(1.5f*r*sinf(a)/g)*g);}
    for(int i=0;i<M;i++){V q;float w;float y=onda(mp[i].x,mp[i].z,mt[i]-1e-4f,&q,&w);mp[i].y=.45f+.26f+y;}
    if(todo){for(int i=-nx;i<=nx;i++)for(int j=-nz;j<=nz;j++){V q;float w,x=i*g,z=j*g;float y=onda(x,z,t,&q,&w);
        boxy(v(x,y,z),0,v(.232f,.45f,.232f),mix(hexc(P->n),q,.95f*w),w*(P->noche?.55f:.35f),.06f);}
      float a=.35f*sinf(.35f*(t-e.a)-.9f);cam=v(8.2f*sinf(a),8.4f,7.4f*cosf(a));tgt=v(0,.0f,.1f);fov=36;suelo=1;sy=-.47f;sr0=9;sr1=16;}
    bola(s,hop(t,mt,mp,M,34,1.5f),.26f,oro);nb++;
  }else if(e.k>=7){nueva(e,t,s,todo,u);
  }else{ // girasol de canicas
    for(int i=0;i<M&&i<MBL;i++){float r=.60f*sqrtf(i+.55f),a=2.399963f*i;mp[i]=v(r*cosf(a),.10f+.25f,r*sinf(a));}
    if(todo){suelo=1;sy=-.16f;sr0=6;sr1=14;
      for(int i=0;i<M&&i<MBL;i++){float d=t-mt[i],f=t-tfin;float ap=ss(-.5f,-.1f,d);float a=atan2f(mp[i].z,mp[i].x);float r=hypotf(mp[i].x,mp[i].z);float gf=f-r*.05f;
        boxy(v(mp[i].x,-.02f+spr(d)*.8f+(gf>0?spr(gf)*1.4f:0),mp[i].z),a,v(.40f*(.35f+.65f*ap),.12f,.40f*(.35f+.65f*ap)),mix(hexc(P->n),pc(nm[Mi[i]]),.15f+.85f*ap),fmaxf(gl(d,3.2f),gl(gf,1.3f)),.05f);}
      float q=ss(.35f,1,u),a=.6f+.30f*(t-e.a);float R=(7.6f+1.6f*u)*sqrtf(fmaxf(M,24)/32.f);V c1=v(R*.72f*cosf(a),R*.72f,R*.72f*sinf(a)),c2=v(.42f*R*cosf(a),R*1.34f,.42f*R*sinf(a));cam=mix(c1,c2,q);tgt=v(0,0,0);}
    for(int i=0;i<M&&i<MBL;i++){float d=t-mt[i];if(d<-.6f)continue;V p=mp[i];
      if(d<0)p.y+=16*d*d-1.5f*d;else{float T=.36f,q=d,hh=.55f;for(int j=0;j<5&&q>T;j++){q-=T;T*=.72f;hh*=.52f;}if(q<=T&&hh>.03f)p.y+=4*hh*(q/T)*(1-q/T);}
      float f=t-tfin,r=hypotf(p.x,p.z),J=.50f+.0f*r;if(f>-J&&f<0&&d>.5f){float w=(f+J)/J;p.y=mp[i].y+4*(1.5f-.22f*r)*w*(1-w);}else if(f>=0&&f<1.1f){float T=.40f,q=f,hh=.5f;for(int j=0;j<4&&q>T;j++){q-=T;T*=.72f;hh*=.52f;}if(q<=T)p.y=mp[i].y+4*hh*(q/T)*(1-q/T);}
      bola(s,p,.25f,i%3==0?oro:i%3==1?azul:v(.93f,.90f,.86f));nb++;}
  }}
#include "mundos.h"
int main(int ac,char**av){FILE*f=fopen(av[1],"r");char ln[256];while(fgets(ln,256,f)){float a,b,c;int k,p,m;
    if(ln[0]=='E'&&sscanf(ln+1,"%d %f %f %d",&k,&a,&b,&p)==4)es[ne++]=(Esc){k,p%7,a,b};
    else if(ln[0]=='N'&&sscanf(ln+1,"%f %d %f %d",&a,&m,&c,&k)==4){nt[nn]=a;nm[nn]=m;nve[nn]=c;nv[nn++]=k;if(k<=1){if(m<lo)lo=m;if(m>hi)hi=m;}}
    else if(ln[0]=='S'&&nE<32&&sscanf(ln+1,"%f",&a)==1)et[nE++]=a;
    else if(ln[0]=='F')sscanf(ln+1,"%f",&tfin);}
  un_mundo=nE>0;if(un_mundo)et[nE]=es[ne-1].b;
  int W=atoi(av[2]),H=atoi(av[3]),f0=atoi(av[4]),f1=atoi(av[5]);float fps=atof(av[6]);seed=atoi(av[7]);int info=ac>8&&!strcmp(av[8],"info"),paso=ac>8&&!info?atoi(av[8]):1;
  static Box ant[MB];static V ab[MBL];int an=-1,anb=0;
  oro=v(1,.74f,.33f);azul=v(.30f,.50f,.95f);unsigned char*im=malloc(W*H*3);float*Ls=malloc(4*W*H),*La=malloc(4*W*H),*Fs=malloc(4*W*H),*Fa=malloc(4*W*H);int*Li=malloc(4*W*H);V*Ln=malloc(sizeof(V)*W*H);
  for(int fr=f0;fr<f1;fr+=paso){float t=fr/fps;int ie=0;for(int j=0;j<ne-1;j++)ie+=(t>=es[j].b);Esc e=es[ie];P=&PP[e.p];cT=hexc(P->a);cB=hexc(P->b);aL=hexc(P->l);aH=hexc(P->h);sc=hexc(P->s);prep(e);
    static int cual=-1;if(un_mundo){if(cual<0){cual=ie;mundo=6;escena(e,e.a,-1);V w=sub(tgt,cam);float a=atan2f(-w.z,-w.x);V l0=v(.42f,.80f,.36f);solx=l0.x*cosf(a)-l0.z*sinf(a);solz=l0.x*sinf(a)+l0.z*cosf(a);}}
    else if(!info&&getenv("SAT_LISO")==0&&cual!=ie){cual=ie;mapear(e,ie);}
    escena(e,t,-1);for(int s=0;s<4;s++)escena(e,t+(s-1.5f)*.0022f,s);if(un_mundo){N0=NA<0?N:NA;}else if(!info&&cual==ie)decorar(e,ie,t);
    if(info){int mov=0,mb=0,mal=0;for(int i=0;i<N;i++){Box*b=&B[i];float w=b->c.x+b->c.y+b->c.z+b->h.x+b->h.y+b->h.z+b->x.x+b->y.y+b->z.z+b->col.x+b->g;if(!(fabsf(w)<1e5f))mal++;if(i<an){V q=sub(b->c,ant[i].c),g=sub(b->x,ant[i].x),y=sub(b->y,ant[i].y);if(dot(q,q)>1e-5f||dot(g,g)>1e-5f||dot(y,y)>1e-5f)mov++;}}
      V fw=norm(sub(tgt,cam)),rt=norm(v(-fw.z,0,fw.x)),up=crs(rt,fw);float foc=1.05f/tanf(fov*PI/360*1.02f);int ve=0;for(int i=0;i<nb;i++){V p=bp[1][i],q=sub(p,cam);if(!(fabsf(p.x+p.y+p.z)<1e5f))mal++;float z=dot(q,fw);if(z>0&&fabsf(dot(q,rt)*foc/z)<1&&fabsf(dot(q,up)*foc/z)<(float)H/W)ve++;if(i<anb){V k=sub(p,ab[i]);if(dot(k,k)>1e-5f)mb++;}ab[i]=p;}
      if(un_mundo){static unsigned char g3d[48][48][48];static V c0,g0_,b0;static int hay;int z=etapa(t),nuevas=0,vh=0,na=NA<0?N:NA;float sc_=0,sg=0,sb=0; // mide si el lugar crece y si hay saltos
        #define CEL(p) {int a=((int)floorf((p).x/1.6f)%48+48)%48,b=((int)floorf((p).y/1.6f)%48+48)%48,c=((int)floorf((p).z/1.6f)%48+48)%48;if(!g3d[a][b][c]){g3d[a][b][c]=1;nuevas++;}}
        for(int i=0;i<nb;i++){V q=sub(bp[1][i],cam);float w=dot(q,fw);if(w>0&&fabsf(dot(q,rt)*foc/w)<1&&fabsf(dot(q,up)*foc/w)<(float)H/W){CEL(bp[1][i]);if(!i)vh=1;}}
        for(int i=0;i<na;i++)if(B[i].g>.12f){V q=sub(B[i].c,cam);float w=dot(q,fw);if(w>0&&fabsf(dot(q,rt)*foc/w)<1&&fabsf(dot(q,up)*foc/w)<(float)H/W)CEL(B[i].c);}
        if(hay){V q=sub(cam,c0);sc_=sqrtf(dot(q,q));q=sub(tgt,g0_);sg=sqrtf(dot(q,q));if(nb){q=sub(bp[1][0],b0);sb=sqrtf(dot(q,q));}}hay=1;c0=cam;g0_=tgt;if(nb)b0=bp[1][0];V q=sub(cam,tgt);
        printf("M %d %d %d %.3f %.3f %.3f %.2f %d %.4f %.4f %.4f\n",z,nuevas,vh,sc_,sg,sb,sqrtf(dot(q,q))/foc,na,nb?bp[1][0].x:0,nb?bp[1][0].y:0,nb?bp[1][0].z:0);}
      memcpy(ant,B,sizeof(Box)*N);an=N;anb=nb;printf("%d %d %d %d %d %d %d\n",fr,N,mov,nb,mb,ve,mal);continue;}
    bvh();bs=bp[1];
    V fw=norm(sub(tgt,cam)),rt=norm(v(-fw.z,0,fw.x)),up=crs(rt,fw);{float a=atan2f(-fw.z,-fw.x);V l0=norm(v(.42f,.80f,.36f));L=norm(v(l0.x*cosf(a)-l0.z*sinf(a),l0.y,l0.x*sinf(a)+l0.z*cosf(a)));if(e.k==1)L=norm(v(-.45f,.62f,.62f));if(un_mundo)L=norm(v(solx,soly,solz));}
    LX=norm(v(L.z,0,-L.x));LY=crs(L,LX);float foc=1.05f/tanf(fov*PI/360*1.02f);static const float jx[4]={-.125f,.375f,-.375f,.125f},jy[4]={-.375f,-.125f,.125f,.375f};
    // primera pasada: luz con pocos rayos; luego se promedia solo entre vecinos de la misma cara
    for(int y=0;y<H;y++)for(int x=0;x<W;x++){int i=y*W+x;rs=(unsigned)(x*73856093u^y*19349663u^(unsigned)(fr+7)*83492791u)|1;rnd();rnd();
      V d=norm(add(mul(fw,foc),add(mul(rt,(x+.5f-W*.5f)/(W*.5f)),mul(up,-(y+.5f-H*.5f)/(W*.5f)))));int id;float h=hit(cam,d,1e6f,&id,-1,0);Li[i]=-1;
      if(id<0||(id>=10000&&id<20000))continue;S q=surf(cam,d,h,id);Li[i]=id;Ln[i]=q.n;suave=1;{int p=(x&3)+4*(y&3);static const int bay[16]={0,8,2,10,12,4,14,6,3,11,1,9,15,7,13,5};float k=bay[p]/16.f+1/32.f;g0=k;g1=fr1(k+.5f);g2=fr1(k*4+.125f*(p%3));g3=fr1(k*4+.37f);}{int ad=id>=N0&&id<10000&&mundo>=0;float dl=mundo>=0&&(ad||id==30000)?hypotf(q.p.x-tgt.x,q.p.z-tgt.z):0;if(dl>bruma1-1){Ls[i]=1;La[i]=.8f;}else luz(q,ad||dl>7?2:4,ad||dl>7?3:5,&Ls[i],&La[i]);}suave=0;}
    for(int y=0;y<H;y++)for(int x=0;x<W;x++){int i=y*W+x;if(Li[i]<0)continue;float a=0,b=0,w=0;V n=Ln[i];
      for(int dy=-3;dy<=3;dy++)for(int dx=-3;dx<=3;dx++){int xx=x+dx,yy=y+dy;if(xx<0||yy<0||xx>=W||yy>=H)continue;int j=yy*W+xx;if(Li[j]!=Li[i]||dot(n,Ln[j])<.96f)continue;float k=dy*dy+dx*dx;{static const float t4[7]={.25f,.5f,.75f,1,.75f,.5f,.25f};k=t4[dx+3]*t4[dy+3];}a+=k*Ls[j];b+=k*La[j];w+=k;}
      Fs[i]=a/w;Fa[i]=b/w;}
    float ent=1; // entrada de cada escena sin fundido: corte en el golpe
    for(int y=0;y<H;y++){V bg=mix(cT,cB,ss(0,1.05f,(float)y/H));for(int x=0;x<W;x++){rs=(unsigned)(x*73856093u^y*19349663u^(unsigned)(fr+1)*83492791u)|1;rnd();rnd();
      S sf[4];V dd[4],col[4];int id[4],own[4],cnt[4]={0};
      for(int s=0;s<4;s++){bs=bp[s];float uu=(x+.5f+jx[s]-W*.5f)/(W*.5f),w=-(y+.5f+jy[s]-H*.5f)/(W*.5f);dd[s]=norm(add(mul(fw,foc),add(mul(rt,uu),mul(up,w))));float h=hit(cam,dd[s],1e6f,&id[s],-1,0);if(id[s]>=0)sf[s]=surf(cam,dd[s],h,id[s]);
        own[s]=s;for(int q=0;q<s;q++)if(own[q]==q&&id[q]==id[s]&&(id[s]<0||dot(sf[q].n,sf[s].n)>.96f)){own[s]=q;break;}cnt[own[s]]++;}
      V acc=v(0,0,0);
      for(int s=0;s<4;s++){if(own[s]!=s)continue;bs=bp[s];V c,d=dd[s];
        if(id[s]<0)c=fondo(d,bg);else{S q=sf[s];int many=cnt[s]>=3;float fr5=powf(1-cl(-dot(q.n,d),0,1),5);
          V rd=sub(d,mul(q.n,2*dot(d,q.n))),rc=v(0,0,0);
          int ad=id[s]>=N0&&id[s]<10000&&mundo>=0;if(ad&&q.gl<.2f){rc=mix(cB,cT,.5f+.5f*rd.y);}else if(q.k||fr5>.02f||q.gl>.03f){int i2;V o2=add(q.p,mul(q.n,.004f));float h2=hit(o2,rd,1e6f,&i2,q.k?q.k-1:-1,0);
            if(i2<0)rc=env(rd);else{S q2=surf(o2,rd,h2,i2);rc=q2.k?had(q2.c,env(sub(rd,mul(q2.n,2*dot(rd,q2.n))))):q.k?shade(q2,rd,many?4:2,many?6:2):color(q2,rd,.5f,.7f);if(i2==30000)rc=mix(rc,cB,ss(sr0,sr1,hypotf(q2.p.x-tgt.x,q2.p.z-tgt.z)));}}
          if(q.k)c=had(rc,mix(q.c,v(1,1,1),fr5));
          else{float F=q.gl+(1-q.gl)*fr5*.7f;int i=y*W+x,ok=-1;for(int z=0;z<9&&ok<0;z++){static const int ox[9]={0,1,-1,0,0,1,-1,1,-1},oy[9]={0,0,0,1,-1,1,-1,-1,1};int xx=x+ox[z],yy=y+oy[z];if(xx>=0&&yy>=0&&xx<W&&yy<H&&Li[yy*W+xx]==id[s]&&dot(Ln[yy*W+xx],q.n)>.93f)ok=yy*W+xx;}(void)i;
            V k=ok>=0?color(q,d,Fs[ok],Fa[ok])  :shade(q,d,ad?2:5,ad?3:6);c=add(mul(k,1-F),mul(rc,F));}
          if(id[s]==30000)c=mix(c,bg,ss(sr0,sr1,hypotf(q.p.x-tgt.x,q.p.z-tgt.z)));
          if(id[s]>=N0&&id[s]<10000&&mundo>=0&&e.k!=1)c=mix(c,bg,ss(bruma0,bruma1,hypotf(q.p.x-tgt.x,q.p.z-tgt.z))*(un_mundo?1:.85f));
          float fog=fmaxf(ss(nie0,nie1,niey-q.p.y),ss(nieu0,nieu1,q.p.y-niey));c=mix(c,bg,fog*.97f);}
        acc=add(acc,mul(v(fminf(c.x,4),fminf(c.y,4),fminf(c.z,4)),cnt[s]*.25f));}
      float C[3]={acc.x*ent,acc.y*ent,acc.z*ent};for(int k=0;k<3;k++){float z=C[k];z=z<.6f?z:.6f+.4f*(1-expf(-(z-.6f)/.4f));z=powf(z,1/2.2f)*255+(rnd()-.5f);im[(y*W+x)*3+k]=(unsigned char)cl(z+.5f,0,255);}}}
    fwrite(im,1,W*H*3,stdout);fflush(stdout);}
}
