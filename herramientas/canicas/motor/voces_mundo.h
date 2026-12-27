// Una canica por voz en cualquier mundo nuevo. El mundo solo dibuja su canica principal; las demás salen de la partitura y van por filas paralelas a su recorrido.
#include "voz_base.h"
static Esc vm_e;static int vm_listo,vm_dentro;static V vm_p[MN];static float vm_R=.27f,vm_sg=1,vm_l[2];
static int vm_k(int k){return vz[k].bajo;}
static V vm_yo(float t){static V p[MBL],q[MBL];static float r[MBL];int n=nb;memcpy(p,bp[0],sizeof p);memcpy(q,bcol,sizeof q);memcpy(r,br,sizeof r);nb=0;float g=ml_t;ml_t=t;esc_nueva(vm_e,t,0,0,0);V a=bp[0][0];vm_R=br[0];ml_t=g;nb=n;memcpy(bp[0],p,sizeof p);memcpy(bcol,q,sizeof q);memcpy(br,r,sizeof r);return a;}
static V vm_en(float x){if(x<0)return add(vm_p[0],mul(sub(vm_p[1],vm_p[0]),x));int i=(int)fminf(x,M-1.001f);return mix(vm_p[i],vm_p[i+1],fminf(x,M-1)-i);}
static V vm_centro(float x){V s=v(0,0,0);for(int i=-3;i<=3;i++)s=add(s,vm_en(cl(x+i*.5f,-9,M-1)));return mul(s,1/7.f);}
static V vm_q[MN]; // hacia dónde queda el costado en cada nota: se calcula una vez, sin saltos ni cambios de lado en las curvas cerradas
static void vm_lados(void){static V w[MN];V a=v(0,0,1);for(int i=0;i<M;i++){V d=v(0,0,0);for(float h=1;h<7;h+=1.5f)d=add(d,mul(sub(vm_en(cl(i+h,-9,M-1)),vm_en(cl(i-h,-9,M-1))),1/(h*h)));d.y=0;float L=sqrtf(dot(d,d));V n=L>.35f*vm_R?v(-d.z/L,0,d.x/L):a;if(i&&dot(n,a)<0)n=mul(n,-1);w[i]=a=n;}
  for(int i=0;i<M;i++){V d=v(0,0,0);for(int j=-3;j<=3;j++)d=add(d,mul(w[i+j<0?0:i+j>=M?M-1:i+j],4-abs(j)));vm_q[i]=dot(d,d)>1e-4f?norm(d):w[i];}}
static V vm_lado(float x){x=cl(x,0,M-1.001f);int i=(int)x;V d=mix(vm_q[i],vm_q[i+1],x-i);return dot(d,d)>1e-4f?norm(d):vm_q[i];}
static V vm_riel(int k,float t){int b=vm_k(k);if(voz_sitio)return voz_sitio(b,t,.5f);float x=cl(idx(t),-9,M-1);return add(vm_centro(x),mul(vm_lado(x),vm_l[b]));}
static float vm_canta(int k,float t){float s=0;Voz*z=&vz[k];for(int i=0;i<z->n;i++)s=fmaxf(s,1-ss(.5f,1.6f,fabsf(z->T[i]-t)));return s;}
static V vm_mide(float t){ // lo que pide este momento: costado, avance y altura
  V f=norm(sub(tgt,cam)),rt=norm(v(-f.z,0,f.x)),up=crs(rt,f);float of=0,me=0,pr=0,z=0,ve=0,vu=0,vz_=0,vb=0,zb=0,solo=0,foc=1.05f/tanf(fov*PI/360*1.02f);
  for(int j=-10;j<=10;j++){float x=t+j*.09f,g=1+cosf(j*PI/11);V d=sub(vm_yo(x),cam);float R=vm_R,c=dot(d,rt),a=c-R,b=c+R,q=dot(d,f),h=x<mt[0]?R:fabsf(dot(d,up))+R,hu=x<mt[0]?-9:dot(d,up)+R,ab=x<mt[0]?9:dot(d,up)-R,ca=0;for(int k=0;k<vz_n;k++){ca=fmaxf(ca,vm_canta(k,x));if(x>=vz[k].T[0]-.35f){V d=sub(vz_centro(k,x),cam);float l=dot(d,rt),r=vz[k].r;a=fminf(a,l-r);b=fmaxf(b,l+r);q=fminf(q,dot(d,f));if(x>=vz[k].T[0]){h=fmaxf(h,fabsf(dot(d,up))+r);hu=fmaxf(hu,dot(d,up)+r);ab=fminf(ab,dot(d,up)-r);}}}
    of+=g*(a+b)*.5f;me+=g*(b-a)*.5f;pr+=g*q;ve+=g*h;if(hu>-9){float w=g*expf(hu/vm_R);vu+=w*hu;vz_+=w;}if(ab<9){float w=g*expf(-ab/vm_R);vb+=w*ab;zb+=w;}solo+=g*(1-ca);z+=g;}of/=z;me/=z;pr/=z;ve/=z;vu=vz_>0?vu/vz_:0;vb=zb>0?vb/zb:0;solo/=z;
  float D=fmaxf(fmaxf((me+.17f*vz_S)*foc/(.49f+.06f*solo),fminf(ve/.80f,fmaxf(vu-vb,0)/1.40f)*foc),pr*(.73f-.11f*solo)); // cuando la melodía queda sola al frente, la cámara se acerca
  return v(of,pr-D,1.15f*fminf(fmaxf(vu-.66f*1.05f*D/foc,0),fmaxf(vb+.80f*1.05f*D/foc,0)));} // y sube si una canica se va por arriba
#define VM_CP .0625f
#define VM_CM 4096
static V vm_c[VM_CM];static float vm_s[VM_CM];static int vm_cn;
static float vm_su(float t){if(!vm_cn)return ml_sube(t)*(1-ss(tfin-1.5f,tfin,t));int c=(int)(t/VM_CP);float s=0,z=0;for(int i=c-12;i<=c+13;i++){float d=(i*VM_CP-t)/.18f,g=expf(-.5f*d*d);s+=g*vm_s[i<0?0:i>=vm_cn?vm_cn-1:i];z+=g;}return s/z;}
#include "momentos_mundo.h"
static void vm_mide_todo(void){int n=(int)fminf(tfin/VM_CP+2,VM_CM);for(int i=0;i<n;i++)vm_s[i]=vm_su(i*VM_CP);vm_cn=n;for(int i=0;i<n;i++){float t=i*VM_CP;N=nb=0;NA=-1;ml_t=t;esc_nueva(vm_e,t,0,1,0);float su=vm_su(t);cam.y+=su;tgt.y+=su;mo_camara(t);vm_c[i]=vm_mide(t);}}
static void vm_camara(float t){float fu=1-ss(tfin-3.2f,tfin-.4f,t);if(fu<=0||!vm_cn)return;V m=v(0,0,0);float z=0;int c=(int)(t/VM_CP); // el recorrido entero se mide una vez y se suaviza: la cámara nunca da tirones
  for(int i=c-20;i<=c+21;i++){float d=(i*VM_CP-t)/.32f,g=expf(-.5f*d*d);m=add(m,mul(vm_c[i<0?0:i>=vm_cn?vm_cn-1:i],g));z+=g;}m=mul(m,fu/z);
  V f=norm(sub(tgt,cam)),rt=norm(v(-f.z,0,f.x)),up=crs(rt,f),w=add(add(mul(rt,m.x),mul(f,m.y)),mul(up,m.z));cam=add(cam,w);tgt=add(tgt,w);}
static void vm_prepara(Esc e){if(vm_listo||M<4)return;vm_listo=1;vm_dentro=1;vm_e=e;ml_prepara();int n=N,m=nb,na=NA;V c=cam,g=tgt;float fv=fov;
  for(int i=0;i<M;i++){vm_p[i]=vm_yo(mt[i]);vm_p[i].y-=vm_R;}for(int i=0;i<M;i++)if(!ml_toca[i]){int p=ml_ant[i]<0?0:ml_ant[i],q=ml_sig[i];vm_p[i].y=q<M?vm_p[p].y+(vm_p[q].y-vm_p[p].y)*(mt[i]-mt[p])/(mt[q]-mt[p]):vm_p[p].y;} // el recorrido real de la principal, medido en cada nota
  vz_S=vm_R/.47f;vm_lados();
  float s=0;for(int i=1;i<14;i++){int k=i*(M-1)/14;N=nb=0;ml_t=mt[k];esc_nueva(e,mt[k],0,1,0);s+=dot(vm_lado(k),norm(sub(cam,tgt)))>0?1:-1;}vm_sg=s<0?-1:1; // el acompañamiento, chico, del lado de la cámara; el bajo, grande, detrás
  vm_l[0]=voz_lado[0]?voz_lado[0]:2.5f*vm_R*vm_sg;vm_l[1]=voz_lado[1]?voz_lado[1]:-3.0f*vm_R*vm_sg;
  N=n;nb=m;NA=na;cam=c;tgt=g;fov=fv;vz_riel=vm_riel;vz_mete(0,0);vz_mete(1,1);
  for(int k=0;k<vz_n;k++){Voz*z=&vz[k];int b=z->bajo;for(int i=0;i<z->n;i++){float t=z->T[i],al=z->a[i];V p;if(voz_sitio)p=voz_sitio(b,t,al);else{p=vm_riel(k,t);p.y+=(al-.5f)*(b?.35f:.6f)*vz_S-.05f;
      float ce=b?.40f:.42f;if((i&&t-z->T[i-1]<ce)||(i<z->n-1&&z->T[i+1]-t<ce))p=add(p,mul(vm_lado(cl(idx(t),-9,M-1)),(b?(i&1?.18f:-.18f):(i&1?.32f:0)*(vm_l[0]<0?-1:1))*vz_S));}z->p[i]=p;}vz_mueve(z);}
  mo_prepara();mo_mide_camara();if(vz_n)vm_mide_todo();fu_prepara();N=n;nb=m;NA=na;cam=c;tgt=g;fov=fv;vm_dentro=0;}
static float vm_giro(int k,float t){V d=sub(vm_riel(k,t+.15f),vm_riel(k,t-.15f));return atan2f(d.z,d.x);}
static void vm_pedestal(int k,V p,float w,V c,float g,float b){float S=vz_S,th=.08f*S,y=p.y-th-(1-b)*1.2f,a=(k?.42f:.23f)*S,h=fmaxf(.01f,(y-th-sy)*.5f);V cr=hexc(0xFFF1D6);
  for(int j=0;j<2;j++)boxy(v(p.x,y-.001f*j,p.z),w+j*PI/4,v(a*b,th,a*b),c,g,.10f);boxy(v(p.x,y-th*1.4f,p.z),w,v(a*1.12f*b,th*.4f,a*1.12f*b),cr,.1f+.4f*g,.08f);
  boxy(v(p.x,sy+h,p.z),w,v(a*(k?.55f:.24f)*b,h,a*(k?.55f:.24f)*b),k?mul(c,.45f):hexc(0xC9A46A),.1f*k,k?.1f:.3f);}
static void vm_piezas(float t){float S=vz_S;for(int k=0;k<vz_n;k++){Voz*z=&vz[k];int b=z->bajo,ult=0;while(ult<z->n-1&&t>=z->T[ult+1])ult++;
    for(int i=0;i<z->n;i++){V p=z->p[i];if(z->T[i]-t>2.7f)break;if(!cerca(p.x,p.z,.6f))continue;float a=ss(0,1,cl((t-z->T[i]+2.6f)/.5f,0,1));if(a<.01f)continue;if(i==ult)p.y+=vz_onda(z,t);
      V c=mix(mul(z->pieza,.72f),mix(z->pieza,v(1,1,1),.22f),cl(z->a[i],0,1));float g=.24f+gl(t-z->T[i],3)*(b?1.1f:.9f);if(t>tfin)g=fmaxf(g,.8f*gl(t-tfin,1.2f));(voz_pieza?voz_pieza:vm_pedestal)(b,p,vm_giro(k,z->T[i]),c,g,a);
      if(i<z->n-1){float A=z->T[i]+z->c[i],Z=z->T[i+1]-z->vuelo[i]-.13f;if(Z-A>.45f){int n=1+(int)((Z-A)/.16f);for(int j=0;j<n;j++){float x=A+(Z-A)*j/n,y=A+(Z-A)*(j+1)/n;if(x-t>2.4f)break;V q=vz_pos(z,x+1e-3f),r=vz_pos(z,y-1e-3f),d=sub(r,q);float L=sqrtf(dot(d,d));if(L<1e-3f||!cerca(q.x,q.z,.3f))continue;
          V X=mul(d,1/L),W=norm(crs(X,UP)),Y=crs(W,X);float o=ss(0,1,cl((t-x+2.3f)/.4f,0,1)),gg=.18f+.8f*expf(-3*fabsf(t-x))*(t>x-.2f);V m=mul(add(q,r),.5f);m.y-=.03f*S+(1-o)*.5f;box(m,X,Y,W,v(L*.52f,.025f*S,(b?.16f:.10f)*S*o+.001f),mix(z->pieza,v(1,1,1),.15f),gg,.15f); // riel del silencio
          if(j%4==2&&m.y>sy+.1f){float h=(m.y-sy)*.5f;boxy(v(m.x,sy+h-.02f,m.z),0,v(.035f*S,h,.035f*S),hexc(0xC9A46A),0,.3f);}}}}}
    for(int i=1;i<(b?6:9);i++){V p=vz_centro(k,t-.030f*i-.05f);float q=z->r*(b?.20f:.30f)*(1-i/(b?6.f:9.f))+.01f;boxy(p,t*3+i*.7f,v(q,q,q),mix(z->pieza,v(1,1,1),.25f),.60f-.05f*i,.05f);}}}
static void vm_mundo(Esc e,float t,int s,int todo,float u){ml_t=t;ml_prepara();vm_prepara(e);ml_t=t;esc_nueva(e,t,s,todo,u);
  if(todo){float su=vm_su(t);cam.y+=su;tgt.y+=su;mo_camara(t);vm_camara(t);mo_inicio(t);
    int nm0=NA<0?N:NA;mo_mueve(0,nm0,t);int n0=N;vm_piezas(t);mo_mueve(n0,N,t);mo_aros(t);mo_fuegos(t);for(int i=n0;i<N;i++){Box*b=&B[i];V d=sub(b->c,cam);float q=ss(1.2f,2.6f,sqrtf(dot(d,d)));if(q<1)b->h=mul(b->h,fmaxf(q,.001f));}
    if(NA>=0&&NA<n0){static Box w[MB];int m=N-n0,a=NA;memcpy(w,B+n0,m*sizeof(Box));memmove(B+a+m,B+a,(n0-a)*sizeof(Box));memcpy(B+a,w,m*sizeof(Box));NA=a+m;}} // son piezas, no decorado
  for(int k=0;k<vz_n;k++){bola(s<0?0:s,vz_centro(k,t),vz[k].r,vz[k].col);nb++;}}
