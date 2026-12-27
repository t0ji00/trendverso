// La canica sigue la melodía. Vale para cualquier canción y mundo: solo usa las notas de la partitura (segundo, altura, fuerza y si es bajo).
//  - Golpea las notas que se oyen al frente (ml_toca). Las del acompañamiento pasan por debajo de un salto: su pieza suena y se enciende poquito.
//  - Nota más aguda, pieza más alta: ml_alto(i), 0 grave .. 1 aguda.   - Hueco largo, salto alto y lento; notas rápidas, rebotes cortos: ml_H.
//  - Acento, bajo o nota larga, golpe más hondo y con más luz: ml_ac.  - Fin de frase, salto más grande: ml_fr.
//  Todo sale de la música, así que un motivo repetido da los mismos saltos.
static int ml_listo,ml_toca[MN],ml_sig[MN],ml_ant[MN],ml_fr[MN];static float ml_ac[MN],ml_al[MN],ml_t;
static int ml_cmp(const void*a,const void*b){float x=*(const float*)a,y=*(const float*)b;return (x>y)-(x<y);}
static float ml_pct(float*w,int n,float q){if(n<1)return 0;qsort(w,n,sizeof(float),ml_cmp);return w[(int)(q*(n-1)+.5f)];}
static float ml_f(int i){return nve[Mi[i]];}
#include "momentos.h"
static void ml_prepara(void){if(ml_listo||M<2)return;ml_listo=1;static float w[MN],ref[MN];int n,a;
  for(int i=0;i<M;i++){n=0;for(int j=0;j<M;j++)if(fabsf(mt[j]-mt[i])<2.4f)w[n++]=ml_f(j);ref[i]=fmaxf(ml_pct(w,n,.70f),1e-3f);ml_toca[i]=ml_f(i)>=.75f*ref[i];}
  ml_toca[0]=1;a=0;for(int i=1;i<M;i++)if(ml_toca[i]){if(mt[i]-mt[a]<.12f)ml_toca[(ml_f(i)>ml_f(a)&&a>0)?a:i]=0;if(ml_toca[i])a=i;} // dos notas casi juntas: se queda la más fuerte
  if(!ml_toca[M-1]){if(a>0&&mt[M-1]-mt[a]<.12f)ml_toca[a]=0;ml_toca[M-1]=1;} // la última siempre: de ahí sale el acorde final, sin saltar de sitio
  for(int v_=0;v_<3;v_++){a=0;for(int i=1;i<M;i++)if(ml_toca[i]){if(mt[i]-mt[a]>1.35f){int b=-1;float s,mejor=-1;for(int j=a+1;j<i;j++){s=ml_f(j)*fminf(mt[j]-mt[a],mt[i]-mt[j]);if(s>mejor){mejor=s;b=j;}}if(b>0)ml_toca[b]=1;}a=i;}} // nunca se queda demasiado en el aire si hay notas
  mo_elige(ref);
  a=-1;for(int i=0;i<M;i++){ml_ant[i]=a;if(ml_toca[i])a=i;}int s=M;for(int i=M-1;i>=0;i--){ml_sig[i]=s;if(ml_toca[i])s=i;}
  n=0;for(int i=0;i<M;i++)if(ml_toca[i]&&ml_sig[i]<M)w[n++]=mt[ml_sig[i]]-mt[i];float med=ml_pct(w,n,.5f);
  n=0;for(int i=0;i<M;i++)if(ml_toca[i])w[n++]=nm[Mi[i]];float g=ml_pct(w,n,.05f),h=ml_pct(w,n,.95f);if(h-g<5){float c=(g+h)/2;g=c-2.5f;h=c+2.5f;}
  for(int i=0;i<M;i++)ml_al[i]=(cl((nm[Mi[i]]-g)/(h-g),-.3f,1.3f)+.3f)/1.6f;
  for(int i=0;i<M;i++)if(!ml_toca[i]){int p=ml_ant[i]<0?0:ml_ant[i],q=ml_sig[i];ml_al[i]=q<M?ml_al[p]+(ml_al[q]-ml_al[p])*(mt[i]-mt[p])/(mt[q]-mt[p]):ml_al[p];} // las de paso van en fila entre las dos que toca
  for(int i=0;i<M;i++){int q=ml_sig[i];float T=(q<M?mt[q]:fmaxf(tfin,mt[M-1]))-mt[i],b=0;for(int j=0;j<Q;j++)b=fmaxf(b,fabsf(qt[j]-mt[i])<.04f);
    ml_fr[i]=ml_toca[i]&&(T>=1.5f*med||q>=M||etapa(mt[q])!=etapa(mt[i]));
    ml_ac[i]=ml_toca[i]?cl(.55f*(ml_f(i)/ref[i]-.65f)+.35f*b+.25f*(T>=1.5f*med),.1f,1):0;}}
static float ml_alto(int i){ml_prepara();return M<2?0:ml_al[i<0?0:i>=M?M-1:i];}
static float ml_luz(int i){ml_prepara();return M<2||i<0||i>=M?1:ml_toca[i]?.75f+.55f*ml_ac[i]:.30f;}  // cuánto se enciende
static float ml_tam(int i){ml_prepara();return M<2||i<0||i>=M||ml_toca[i]?1:.62f;}                    // las de paso son más chicas
static float ml_tc(int i,float dt){return fminf(.050f+.045f*ml_ac[i],.24f*dt);}                       // segundos que se hunde con la pieza
static float ml_H(int i,float T,float g,float tope,float dy){float H=g*T*T/8;return fmaxf(tope*(1-expf(-H/tope))*(ml_fr[i]?1.15f:1),.30f*fabsf(dy)+.02f);} // siempre llega bajando
static float ml_her(float u,float T,float a,float b){return T*(u*(1-u)*(1-u)*a-u*u*(1-u)*b);} // de 0 a 0 en T segundos: entra con velocidad a y sale con b
static int ml_busca(float t){int a=0,b=M-1;while(a<b){int m=(a+b+1)/2;if(mt[m]<=t+1e-3f)a=m;else b=m-1;}return a;}
static float ml_onda(int a,float d,float T,float in,float out){ // la pieza golpeada baja con la canica y después vibra hasta quedarse quieta
  if(!ml_toca[a])return -.035f*expf(-9*d)*sinf(26*d);if(T<=0)return 0;if(d<T)return ml_her(d/T,T,in,out);d-=T;return (.45f+.75f*ml_ac[a])*fminf(out,8)/34*expf(-7.5f*d)*sinf(34*d);}
// ---- para los mundos nuevos: las mismas ayudas del motor (hop, spr, gl), pero siguiendo la melodía
static int ml_hay;static float ml_in[MN],ml_out[MN],ml_c[MN],ml_h[MN];
static void ml_saltos(const V*p,float tope){if(ml_hay||M<2)return;ml_hay=1;ml_prepara();float vy=-2.5f;
  for(int i=0;i<M;i=ml_sig[i]){int n=ml_sig[i];float dt=(n<M?mt[n]:fmaxf(tfin,mt[M-1]+.05f))-mt[i];ml_c[i]=ml_tc(i,dt);float T=dt-ml_c[i],dy=n<M?p[n].y-p[i].y:0,H=ml_h[i]=mo_H(i,ml_H(i,T,30,tope,dy),tope);
    ml_in[i]=fminf(vy,-.3f);ml_out[i]=(dy+4*H)/T;vy=(dy-4*H)/T;}}
static V ml_hop(float t,const float*T,const V*p,int n,float g,float hmax){if(T!=mt||n!=M||M<2||t<mt[0]||t>=fmaxf(tfin,mt[M-1]+.05f))return hop(t,T,p,n,g,hmax);
  ml_saltos(p,1.75f*hmax);int i=ml_busca(t);if(!ml_toca[i])i=ml_ant[i];int s=ml_sig[i],k=ml_ant[i];float d=t-mt[i],dt=(s<M?mt[s]:fmaxf(tfin,mt[M-1]+.05f))-mt[i],Tc=ml_c[i],w=(d-Tc)/(dt-Tc),q=d/dt;
  V a=p[i],b=s<M?p[s]:a,r=mix(a,b,q);
  if(s<M){int z=ml_sig[s]<M?ml_sig[s]:s;V va=mul(sub(b,p[k<0?i:k]),1/(mt[s]-mt[k<0?i:k])),vb=mul(sub(p[z],a),1/(mt[z]-mt[i])),c=mix(a,b,q*q*(3-2*q));c=add(c,mul(sub(mul(va,q*(1-q)*(1-q)),mul(vb,q*q*(1-q))),dt));r=mix(r,c,.65f);}
  r.y=d<Tc?a.y+ml_her(d/Tc,Tc,ml_in[i],ml_out[i]):a.y+(b.y-a.y)*w+4*ml_h[i]*w*(1-w);return r;}
static int ml_es(float d){if(M<2||d<0)return -1;int a=ml_busca(ml_t-d);return fabsf(mt[a]-(ml_t-d))<2e-3f?a:-1;} // ¿de qué nota habla d = t - mt[i]?
static float ml_spr(float d){int a=ml_es(d);return a<0||!ml_hay?spr(d):ml_onda(a,d,ml_c[a],ml_in[a],ml_out[a]);}
static float ml_gl(float d,float k){int a=ml_es(d);return gl(d,k)*(a<0?1:ml_luz(a));}
static float ml_sube(float t){ // la cámara acompaña los saltos altos con suavidad: cuánto sube en este momento
  if(M<2||!ml_hay)return 0;float s=0,z=0;for(int j=-10;j<=10;j++){float x=t+j*.07f,g=1+cosf(j*PI/11);z+=g;if(x<mt[0]||x>=tfin)continue;int i=ml_busca(x);if(!ml_toca[i])i=ml_ant[i];int n=ml_sig[i];
    float w=(x-mt[i]-ml_c[i])/((n<M?mt[n]:fmaxf(tfin,mt[M-1]+.05f))-mt[i]-ml_c[i]);if(w>0&&w<1)s+=g*4*ml_h[i]*w*(1-w);}return .85f*fmaxf(s/z-.35f,0);}
// ---- una canica por voz (voces_mundo.h). Lo que el mundo puede cambiar dentro de esc_nueva, con k = 0 acompañamiento, 1 bajo:
static V (*voz_sitio)(int k,float t,float a);                       // dónde golpea la voz k en el segundo t (a: 0 nota grave .. 1 aguda). Sin esto, fila al costado
static void (*voz_pieza)(int k,V p,float giro,V c,float g,float b); // cómo es su pieza: p = punto de arriba, c color, g brillo, b 0..1 mientras aparece. Sin esto, un pedestal
static float voz_lado[2];                                           // distancia al centro de su fila (con signo). Sin esto, 2.5 y 3 radios de la canica principal
static int mia(int i){ml_prepara();return M<2||i<0||i>=M||ml_toca[i];} // ¿esta nota la golpea la canica principal? Las demás tienen su propia canica y su pieza
