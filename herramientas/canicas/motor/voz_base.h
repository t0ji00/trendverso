// Una canica por voz de la partitura. La principal (melodía) es la de rebote.h; aquí van el acompañamiento y el bajo, y las que traiga la partitura con otro número.
// La cantidad sale sola: una voz necesita al menos 12 notas y la décima parte de las de la melodía.
#define VZ_MAX 3
typedef struct {int n,bajo;float T[MN],a[MN],f[MN],c[MN],vuelo[MN],h[MN],in[MN],out[MN];int m[MN];V p[MN];float r,tope,maxv;V col,pieza;} Voz;
static float vz_S=1; // tamaño: 1 = el parque; en otro mundo, según el radio de su canica principal
static V (*vz_riel)(int k,float t); // si está, en los silencios largos la canica rueda por aquí junto a la principal
static Voz vz[VZ_MAX];static int vz_n,vz_listo;
static void vz_mete(int k,int bajo){int n=0;if(vz_n>=VZ_MAX)return;Voz*z=&vz[vz_n];for(int i=0;i<nn&&n<MN;i++)if(nv[i]==k&&nt[i]<tfin-.05f){int va=1;if(k==0)for(int j=0;j<M;j++)if(Mi[j]==i)va=!ml_toca[j];if(va&&(n==0||nt[i]-z->T[n-1]>.10f)){z->T[n]=nt[i];z->m[n]=nm[i];z->f[n++]=nve[i];}}
  if(n<12||n*10<M)return;if(vz_riel&&tfin-z->T[n-1]>.3f&&n<MN){z->T[n]=tfin;z->m[n]=z->m[n-1];z->f[n++]=1;}z->n=n;z->bajo=bajo;static float w[MN];for(int i=0;i<n;i++)w[i]=z->m[i];float g=ml_pct(w,n,.05f),h=ml_pct(w,n,.95f);if(h-g<4){float c=(g+h)/2;g=c-2;h=c+2;}for(int i=0;i<n;i++)z->a[i]=cl((z->m[i]-g)/(h-g),-.2f,1.2f);
  z->r=(bajo?.52f:.29f)*vz_S;z->tope=(bajo?1.25f:1.0f)*fmaxf(vz_S,.7f);z->maxv=bajo?.80f:1.1f;z->col=bajo?v(10.42f,.16f,.95f):vz_n?v(.45f,1,.25f):v(.10f,.85f,.80f);z->pieza=hexc(bajo?0x6A3BE0:vz_n?0x58C23A:0x12B5B0);vz_n++;}
static float vz_onda(const Voz*z,float t){ // lo que se hunde la pieza que tocó de último, y cómo queda vibrando
  int i=0;if(t<z->T[0])return 0;while(i<z->n-1&&t>=z->T[i+1])i++;float d=t-z->T[i];if(d<z->c[i])return ml_her(d/z->c[i],z->c[i],z->in[i],z->out[i]);d-=z->c[i];return (z->bajo?1.1f:.7f)*fminf(fabsf(z->in[i]),8)/34*expf(-8*d)*sinf(34*d);}
// Con riel, un silencio corto se salta de una vez: rodar en menos de .35 s daría un tirón
static void vz_mueve(Voz*z){float vy=-5;for(int i=0;i<z->n;i++){int u=i==z->n-1;float dt=u?1:z->T[i+1]-z->T[i],Tc=fminf(z->bajo?.10f:.06f,.24f*dt),F=fminf(dt-Tc,z->maxv),dy=u?0:z->p[i+1].y-z->p[i].y;int quieta=u||dt-Tc-F>(vz_riel?.35f:.12f);if(!quieta)F=dt-Tc;int rueda=quieta&&!u&&vz_riel;if(rueda)dy=0;
    float H=30*F*F/8;H=fmaxf(z->tope*(1-expf(-H/z->tope)),.30f*fabsf(dy)+.02f);z->c[i]=Tc;z->vuelo[i]=F;z->h[i]=H;z->in[i]=fminf(vy,-.3f);z->out[i]=quieta?0:(dy+4*H)/F;vy=(dy-4*H)/F;}}
static V vz_pos(const Voz*z,float t){ // punto de contacto de la canica (su centro va z->r más arriba)
  if(t<z->T[0]){float d=z->T[0]-t;V r=z->p[0];r.y+=5*d+15*d*d;return r;}int i=0;while(i<z->n-1&&t>=z->T[i+1])i++;V a=z->p[i];float d=t-z->T[i];if(i==z->n-1){a.y+=d<z->c[i]?ml_her(d/z->c[i],z->c[i],z->in[i],0):0;return a;}
  V b=z->p[i+1];float dt=z->T[i+1]-z->T[i],F=z->vuelo[i],s=dt-F,H=z->h[i];int quieta=s>z->c[i]+1e-4f;float w=(d-s)/F,q=quieta?cl(w,0,1):d/dt;V r=mix(a,b,q);
  if(quieta&&vz_riel){int k=(int)(z-vz);V l=vz_riel(k,t),l0=vz_riel(k,z->T[i]),l1=vz_riel(k,z->T[i+1]);float u=d/dt,y=a.y+(b.y-a.y)*ss(z->c[i],s-.13f,d);r=add(l,add(mul(sub(a,l0),1-u),mul(sub(b,l1),u)));
    r.y=d<z->c[i]?a.y+ml_her(d/z->c[i],z->c[i],z->in[i],0):w>=0?b.y+4*H*w*(1-w):y+(s-d<.12f?ml_her(1-(s-d)/.12f,.12f,0,4*H/F):0);return r;}
  if(!quieta&&i>0&&i<z->n-2&&z->T[i]-z->T[i-1]<1.3f&&z->T[i+2]-z->T[i+1]<1.3f){V va=mul(sub(b,z->p[i-1]),1/(z->T[i+1]-z->T[i-1])),vb=mul(sub(z->p[i+2],a),1/(z->T[i+2]-z->T[i])),c=mix(a,b,q*q*(3-2*q));c=add(c,mul(sub(mul(va,q*(1-q)*(1-q)),mul(vb,q*q*(1-q))),dt));r=mix(r,c,.65f);}
  if(w>=0)r.y=a.y+(b.y-a.y)*w+4*H*w*(1-w);else if(d<z->c[i])r.y=a.y+ml_her(d/z->c[i],z->c[i],z->in[i],z->out[i]);else{r.y=a.y;float l=s-d;if(l<.12f)r.y+=ml_her(1-l/.12f,.12f,0,(b.y-a.y+4*H)/F);} // si hay silencio, espera apoyada y toma impulso
  return r;}
static V vz_centro(int k,float t){V p=vz_pos(&vz[k],t);p.y+=vz[k].r;return p;}
