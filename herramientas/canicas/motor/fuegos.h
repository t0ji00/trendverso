// Inicio y fuegos artificiales. Va al final de momentos_mundo.h; vale para cualquier mundo.
//  - Inicio: la cámara baja desde lo alto hasta la canica en 4 s y las piezas del camino salen del suelo en ola. La música y los golpes empiezan igual, en el segundo 0.
//  - Fuegos: dos en el inicio, uno en un salto sí y otro no, y una traca en el acorde final. Tres formas que se turnan: bola, anillo y palmera.
static void vm_camara(float t);
#define FU_MAX 32
typedef struct{V c;float t,e;V a,b;int k;}Fu;static Fu fu[FU_MAX];static int fu_n,fu_listo;
static void mo_inicio(float t){float q=1-ss(-.6f,4.2f,t);if(q<=0||!mo_cn)return;V d=sub(cam,tgt);float r=hypotf(d.x,d.z),L=sqrtf(dot(d,d))*(1+.85f*q),a=atan2f(d.z,d.x)-14*PI/180*q,h=fminf(atan2f(d.y,r)+13*PI/180*q,1.2f);cam=add(tgt,v(L*cosf(h)*cosf(a),L*sinf(h),L*cosf(h)*sinf(a)));}
static float mo_nace(V p,float tn,float t){if(t>3.2f)return 1;float r=hypotf(p.x-vm_p[0].x,p.z-vm_p[0].z)/vz_S,x=(t+.30f-r*.115f)/.50f;x=fmaxf(x,(t-tn+.75f)/.45f);if(x<=0)return 0;if(x>=1)return 1;x-=1;return 1+2.3f*x*x*x+1.3f*x*x;}
static void fu_pon(float t,float x,float y,float lejos,int k){if(fu_n>=FU_MAX)return;N=nb=0;NA=-1;ml_t=t;esc_nueva(vm_e,t,0,1,0);float su=vm_su(t);cam.y+=su;tgt.y+=su;mo_camara(t);vm_camara(t);mo_inicio(t); // se coloca mirando por la cámara de ese momento: siempre cae en el cielo del cuadro
  V f=norm(sub(tgt,cam)),rt=norm(v(-f.z,0,f.x)),up=crs(rt,f);float foc=1.05f/tanf(fov*PI/360*1.02f);V w=sub(tgt,cam);float D=fmaxf(sqrtf(dot(w,w))*lejos,9*vz_S);fu[fu_n++]=(Fu){add(cam,mul(add(f,add(mul(rt,x/foc),mul(up,y/foc))),D)),t,D/foc,rt,up,k};}
static float fu_nota(float t){float m=t,d=9;for(int i=0;i<M;i++)if(fabsf(mt[i]-t)<d){d=fabsf(mt[i]-t);m=mt[i];}return d<.35f?m:t;} // revienta sobre una nota
static void fu_prepara(void){if(fu_listo)return;fu_listo=1;int k=0;fu_pon(fu_nota(.70f),-.50f,.98f,1.5f,k++);fu_pon(fu_nota(1.35f),.48f,1.12f,1.6f,k++);
  for(int j=1;j<mo_ng;j+=2){float s=j&2?-1:1;fu_pon(mo_gt[j],.52f*s,1.10f,1.0f,k++);fu_pon(mo_gt[j]+.30f,-.55f*s,.90f,1.1f,k++);}
  static const float F[9][3]={{.05f,-.50f,1.05f},{.40f,.52f,1.20f},{.80f,-.05f,1.38f},{1.15f,-.58f,.70f},{1.45f,.60f,.78f},{1.80f,.10f,1.10f},{2.15f,-.45f,1.30f},{2.45f,.48f,1.32f},{2.75f,-.02f,1.02f}};for(int i=0;i<9;i++)fu_pon(tfin+F[i][0],F[i][1],F[i][2],.80f,k++);}
static void mo_fuegos(float t){static const int C[6]={0xFF1E3C,0xFFC400,0xFF2AC8,0x18E070,0xFF6A00,0x8A3CFF};for(int q=0;q<fu_n;q++){Fu*f=&fu[q];float d=t-f->t,e=f->e;if(d<-.6f||d>1.9f)continue;V c1=hexc(C[(f->k+f->k/3)%6]),c2=hexc(C[(f->k+f->k/3+3)%6]);
    if(d<0){for(int i=0;i<7;i++){float u=d-.035f*i;if(u<-.6f)break;V p=add(f->c,mul(UP,-(2.2f*u*u+.35f*-u)*e));float z=(.017f-.002f*i)*e;boxy(p,u*9,v(z,z*1.8f,z),mix(hexc(0xFFE9A0),c1,i/7.f),.8f,.05f);}continue;} // sube la bengala
    int fo=f->k%3,n=fo==0?54:fo==1?34:26;float R=(fo==2?.50f:.46f)*e,k=fo==2?2.2f:3.4f,g=(fo==2?.20f:.10f)*e,vi=fo==2?1.8f:1.45f;if(d>vi)continue;
    for(int i=0;i<n;i++){V di;if(fo==1){float a=i*2*PI/n;di=add(mul(f->a,cosf(a)),mul(add(mul(f->b,.90f),mul(crs(f->a,f->b),.42f)),sinf(a)));}else{float y=1-2*(i+.5f)/n,a=i*2.399963f,r=sqrtf(1-y*y);di=v(r*cosf(a),fo==2?.35f+.65f*y:y,r*sinf(a));}
      float m=fo==0&&(i&1)?.62f:1,la=fo==2?.16f:.07f;V p=v(0,0,0),o=p;for(int h=0;h<2;h++){float u=fmaxf(d-h*la,0),s=R*m*(1-expf(-k*u));V x=add(f->c,add(mul(di,s),v(0,-g*u*u,0)));if(h)o=x;else p=x;}
      V dd=sub(p,o);float l=sqrtf(dot(dd,dd));V Z=l>1e-4f?mul(dd,1/l):di,X=fabsf(Z.y)<.97f?norm(crs(UP,Z)):v(1,0,0),Y=crs(Z,X);float ch=d>vi*.55f?.55f+.45f*sinf(d*40+i*2.1f):1,z=.0175f*e*(1-ss(vi*.60f,vi,d))*ch;if(z<.0012f*e)continue;V co=fo==2?mix(hexc(0xFFB000),hexc(0xFF5A00),cl(d,0,1)):fo==0&&(i&1)?c2:c1;box(mul(add(p,o),.5f),X,Y,Z,v(z,z,l*.5f+z),mul(mix(co,v(1,.97f,.85f),.8f*expf(-14*d)),.90f),.10f+.6f*expf(-9*d),.05f);}}}
