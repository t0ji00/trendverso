// MUNDOS (el autor, 24 dic 2026: detalles y fondos en cada video de My Marble World). Ponen un lugar de juguete alrededor de la máquina:
// 0 ciudad · 1 taller · 2 jardín · 3 ciudad de noche · 4 sala de piano · 5 montañas. Nunca tapan ni tocan la acción: primero se recorre
// la escena entera y se marca dónde pasan las piezas, las canicas y la vista de la cámara. Solo adornan (N0 = piezas de la acción).
static int mundo=-1,N0=0;static float sy0,rtren;static V centro;static int fijo,conpiso,vertical;
#define CG 512
static unsigned char occ[CG][CG],vis_[CG][CG];
static int cg(float x){int i=(int)floorf(x/.5f);return ((i%CG)+CG)%CG;}
static void marca(unsigned char g[CG][CG],float x0,float x1,float z0,float z1){for(float x=x0;x<=x1+.49f;x+=.5f)for(float z=z0;z<=z1+.49f;z+=.5f)g[cg(x)][cg(z)]=1;}
static int libre(unsigned char g[CG][CG],float x,float z,float r){for(float a=-r;a<=r+.01f;a+=.5f)for(float b=-r;b<=r+.01f;b+=.5f)if(g[cg(x+a)][cg(z+b)])return 0;return 1;}
static void escena(Esc e,float t,int s);
static void mapear(Esc e,int ie){
  memset(occ,0,sizeof occ);memset(vis_,0,sizeof vis_);mundo=P->noche?3:(int[]){0,2,1,4,5}[(seed*2+ie)%5];float ymin=1e9f,ty0=1e9f,ty1=-1e9f;V s0=v(1e9f,0,1e9f),s1=v(-1e9f,0,-1e9f);int piso=0;
  for(int i=0;i<=60;i++){float t=e.a+(e.b-e.a)*i/60*.999f;escena(e,t,-1);piso|=suelo;if(suelo)sy0=sy;
    if(e.k!=1)for(int j=0;j<N;j++){Box*b=&B[j];float ex=fabsf(b->x.x)*b->h.x+fabsf(b->y.x)*b->h.y+fabsf(b->z.x)*b->h.z,ey=fabsf(b->x.y)*b->h.x+fabsf(b->y.y)*b->h.y+fabsf(b->z.y)*b->h.z,ez=fabsf(b->x.z)*b->h.x+fabsf(b->y.z)*b->h.y+fabsf(b->z.z)*b->h.z;
      if(ex<30&&ez<30)marca(occ,b->c.x-ex,b->c.x+ex,b->c.z-ez,b->c.z+ez);if(b->c.y-ey<ymin&&ex<30)ymin=b->c.y-ey;}
    escena(e,t,1);for(int j=0;j<nb;j++)marca(occ,bp[1][j].x-br[j],bp[1][j].x+br[j],bp[1][j].z-br[j],bp[1][j].z+br[j]);
    ty0=fminf(ty0,tgt.y);ty1=fmaxf(ty1,tgt.y);s0.x=fminf(s0.x,tgt.x);s1.x=fmaxf(s1.x,tgt.x);s0.z=fminf(s0.z,tgt.z);s1.z=fmaxf(s1.z,tgt.z);
    for(float q=-.25f;q<=1;q+=.06f){float w=.6f+1.6f*q;w=w<.6f?.6f:w;float x=cam.x+(tgt.x-cam.x)*q,z=cam.z+(tgt.z-cam.z)*q;marca(vis_,x-w,x+w,z-w,z+w);}}
  vertical=ty1-ty0>3&&!piso;conpiso=piso||!vertical;if(!piso)sy0=ymin-1.1f;centro=mul(add(s0,s1),.5f);fijo=s1.x-s0.x<5&&s1.z-s0.z<5;rtren=0;
  if(e.k!=1&&conpiso&&fijo&&mundo!=4)for(float r=4.5f;r<9.5f&&!rtren;r+=.25f){int ok=1;for(int i=0;i<90&&ok;i++){float a=i*PI/45;ok=libre(occ,centro.x+r*cosf(a),centro.z+r*sinf(a),.5f);}if(ok)rtren=r;}
}
static V tono(int i,float k){return mix(hexc(P->t[((i%9)+9)%9]),hexc(P->n),k);}
static void tx(int n0,int k){for(int i=n0;i<N;i++)B[i].tx=k;}
static void torre(float x,float z,float y,float w,float h,float g,int c,int hondo){int n=N;boxy(v(x,y+h/2-hondo*.5f,z),g,v(w,h/2+hondo*.5f,w),tono(c,mundo==3?.55f:.38f),0,.05f);tx(n,1);
  if(!hondo){boxy(v(x,y+h+.04f,z),g,v(w*1.06f,.04f,w*1.06f),hexc(P->n),0,.05f);if(hsh(c,41)<.4f)boxy(v(x+w*.3f,y+h+.2f,z),g,v(w*.22f,.14f,w*.22f),tono(c+3,.3f),0,.05f);if(h>1.6f&&hsh(c,43)<.4f)boxy(v(x,y+h+.35f,z),g,v(.025f,.32f,.025f),hexc(0xC9A46A),mundo==3?.8f:0,.3f);}}
static void arbolito(float x,float z,float y,float e,int c){V ve=mundo==5?hexc(0x3E7C74):mix(hexc(0x5FAF5A),hexc(0xA9CF5C),hsh(c,3));boxy(v(x,y+.18f*e,z),0,v(.06f*e,.18f*e,.06f*e),hexc(0x9A6B45),0,.04f);for(int i=0;i<3;i++)boxy(v(x,y+(.48f+i*.27f)*e,z),.4f*i+hsh(c,5),v((.34f-.09f*i)*e,.15f*e,(.34f-.09f*i)*e),mul(ve,.85f+.12f*i),0,.03f);if(mundo==5)boxy(v(x,y+1.20f*e,z),.6f,v(.10f*e,.05f*e,.10f*e),hexc(0xFFFFFF),0,.05f);}
static void cosa(int gx,int gz,float x,float z,float y,float d,int bajo,float t,int k){float h1=hsh(k,1),h2=hsh(k,2),h3=hsh(k,3),g=(h3-.5f)*.5f;int c=(int)(h2*90);
  if(mundo==0||mundo==3){if(bajo||h1<.22f){if(h1<.5f)arbolito(x+(h2-.5f)*.5f,z+(h3-.5f)*.5f,y,.8f+.4f*h2,k);else{boxy(v(x,y+.10f,z),h2<.5f?0:PI/2,v(.30f,.07f,.15f),tono(c,.05f),0,.10f);boxy(v(x,y+.21f,z),h2<.5f?0:PI/2,v(.16f,.06f,.13f),hexc(P->n),0,.12f);}}
    else torre(x,z,y,.42f+.16f*h2,(.7f+1.5f*h1)*(.55f+.16f*d),0,c,0);}
  else if(mundo==1){if(h1<.42f){int n=2+(int)(h2*(bajo?2:5));float q=y;for(int i=0;i<n;i++){float a=.05f+.05f*hsh(k,20+i);boxy(v(x+.05f*hsh(k,30+i),q+a,z),g*2+.5f*(hsh(k,40+i)-.5f),v(.52f-.06f*hsh(k,50+i),a,.38f),tono(c+i*2,.12f),0,.05f);boxy(v(x+.05f*hsh(k,30+i)+.012f,q+a,z+.0f),g*2+.5f*(hsh(k,40+i)-.5f),v(.53f-.06f*hsh(k,50+i),a*.72f,.35f),hexc(0xFFF8E8),0,.02f);q+=2*a;}}
    else if(h1<.62f){for(int i=0;i<3;i++){float a=i*2.1f+h2*6;boxy(v(x+.24f*cosf(a),y+.17f,z+.24f*sinf(a)),h3*3+i,v(.17f,.17f,.17f),tono(c+i*3,0),0,.06f);}if(!bajo)boxy(v(x,y+.51f,z),h2*3,v(.17f,.17f,.17f),tono(c+7,0),0,.06f);}
    else if(h1<.82f&&!bajo){for(int j=-1;j<=1;j+=2)boxy(v(x+j*.36f,y+.42f,z),0,v(.13f,.42f,.16f),hexc(0xDDB27C),0,.05f);boxy(v(x,y+.96f,z),0,v(.56f,.12f,.17f),tono(c,0),0,.06f);boxy(v(x,y+1.2f,z),.78f,v(.15f,.13f,.15f),tono(c+4,0),0,.06f);}
    else{float a=h2*6;V u=v(cosf(a),0,sinf(a)),w=v(-sinf(a),0,cosf(a));box(v(x,y+.05f,z),u,UP,w,v(.62f,.05f,.05f),tono(c,0),0,.06f);box(add(v(x,y+.05f,z),mul(u,.68f)),u,UP,w,v(.07f,.035f,.035f),hexc(0xE9C9A0),0,.03f);box(add(v(x,y+.05f,z),mul(u,-.66f)),u,UP,w,v(.05f,.05f,.05f),hexc(0xF2A0B0),0,.05f);}}
  else if(mundo==2){if(!bajo&&h1<.55f)arbolito(x+(h2-.5f)*.4f,z+(h3-.5f)*.4f,y,(1.0f+.7f*h2)*(d>7?1.35f:1),k);else if(h1<.72f)boxy(v(x,y+.17f,z),0,v(.62f,.17f,.24f),mul(hexc(0x6FB35F),.8f+.3f*h2),0,.03f);
    else for(int i=0;i<4;i++){float a=i*1.7f+h2*6,b=x+.38f*cosf(a),q=z+.38f*sinf(a),s=.09f*sinf(t*1.7f+k+i);boxy(v(b,y+.12f,q),0,v(.018f,.12f,.018f),hexc(0x5E9A50),0,.03f);box(v(b+s*.2f,y+.27f,q),norm(v(1,s,0)),norm(v(-s,1,0)),v(0,0,1),v(.095f,.03f,.095f),tono(c+i*2,0),0,.05f);boxy(v(b+s*.2f,y+.31f,q),0,v(.035f,.02f,.035f),hexc(0xFFE08A),0,.05f);}}
  else if(mundo==4){if(!bajo&&h1<.35f){float h=.9f+.12f*d;boxy(v(x,y+h/2,z),g,v(.42f,h/2,.36f),mix(hexc(0x3A3346),tono(c,0),.35f),0,.08f);for(int i=0;i<2;i++){float l=h*(.30f+.42f*i),pu=.5f+.5f*sinf(t*5.2f+k);boxy(v(x,y+l,z),g,v(.24f+.02f*pu,.16f,.375f),mul(tono(c+4*i,0),.9f),.25f*pu,.10f);boxy(v(x,y+l,z),g,v(.36f+0*pu,.10f,.10f),hexc(P->n),0,.05f);}}
    else if(h1<.7f)for(int i=0;i<4;i++){boxy(v(x-.45f+.3f*i,y+.09f,z),0,v(.14f,.09f,.55f),hexc(0xFFFDF6),0,.10f);if(i!=1&&i<3)boxy(v(x-.30f+.3f*i,y+.24f,z-.16f),0,v(.08f,.07f,.34f),hexc(0x2B2735),0,.12f);}
    else{boxy(v(x,y+.18f,z),g,v(.30f,.18f,.30f),tono(c,.05f),0,.06f);boxy(v(x,y+.38f,z),g,v(.33f,.03f,.33f),hexc(P->n),0,.08f);}}
  else{if(!bajo&&h1<.45f){float h=(.9f+.9f*h2)*(d>7?1.7f:1);int n=5;for(int i=0;i<n;i++){float w=(1-i/(float)n)*.72f*(d>7?1.25f:1);boxy(v(x,y+h*(i+.5f)/n,z),.35f*i+g,v(w,h/n/2,w),i>=n-2?hexc(0xFFFFFF):mix(hexc(0x7F93B8),hexc(0xC7D3EA),i/(float)n),0,.05f);}}else if(h1<.8f)arbolito(x+(h2-.5f)*.4f,z,y,1.0f+.5f*h2,k);else boxy(v(x,y+.10f,z),g*3,v(.36f,.12f,.28f),hexc(0xDDE6F5),0,.04f);}
}
static void tren(float t,float y){int n=(int)(2*PI*rtren/.42f);for(int i=0;i<n;i++){float a=2*PI*i/n;boxy(v(centro.x+rtren*cosf(a),y+.015f,centro.z+rtren*sinf(a)),a,v(.24f,.015f,.055f),mix(hexc(0x9A6B45),cB,.15f),0,.03f);}
  n*=1;for(int i=0;i<n;i++){float a=2*PI*(i+.5f)/n,w=PI*rtren/n*1.04f;for(int j=-1;j<=1;j+=2){float r=rtren+j*.13f;boxy(v(centro.x+r*cosf(a),y+.045f,centro.z+r*sinf(a)),a,v(.016f,.016f,w),hexc(0xB9BCC6),0,.35f);}}
  for(int i=0;i<4;i++){float a=1.0f+t*1.1f/rtren-i*.74f/rtren;V p=v(centro.x+rtren*cosf(a),y+.23f,centro.z+rtren*sinf(a));boxy(p,a,v(.17f,.14f,.31f),tono(i*2+1,0),0,.10f);
    if(!i){boxy(add(p,v(0,.21f,0)),a+0,v(.15f,.10f,.13f),hexc(P->n),0,.10f);float b=a+.42f/rtren*.5f;boxy(v(centro.x+rtren*cosf(b),y+.44f,centro.z+rtren*sinf(b)),b,v(.045f,.10f,.045f),hexc(0x3A3346),0,.10f);
      for(int q=0;q<4;q++){float w=fmodf(t*1.1f+q*.25f,1),c=b-w*.5f/rtren;boxy(v(centro.x+rtren*cosf(c),y+.6f+w*.8f,centro.z+rtren*sinf(c)),w*3,v(.05f+.07f*w,.05f+.07f*w,.05f+.07f*w),mix(hexc(0xFFFFFF),cB,w),0,.02f);}}
    else if(i<3)for(int q=-1;q<=1;q++){float b=a+q*.17f/rtren;boxy(v(centro.x+rtren*cosf(b),y+.43f,centro.z+rtren*sinf(b)),b+q,v(.07f,.07f,.07f),tono(i*3+q,0),0,.10f);}}}
static void pared(float t){ // zigzag: la pared deja de ser lisa
  float yc=tgt.y;for(int j=-1;j<=1;j+=2)boxy(v(j*1.62f,yc,-.46f),0,v(.055f,9,.055f),hexc(0xC9A46A),0,.35f);
  int k0=(int)floorf((yc-7)/2.4f);for(int k=k0;k<k0+8;k++){float y=k*2.4f;for(int j=-1;j<=1;j+=2){boxy(v(j*1.62f,y,-.45f),0,v(.10f,.05f,.10f),hexc(0xE0C08A),0,.35f);
      float r=.34f+.12f*hsh(k,j+9),g=t*(j*(k&1?.8f:-.8f));V c=v(j*(.62f+.3f*hsh(k,j+5)),y+1.2f,-.46f);V co=tono(k*2+j,.45f);for(int i=0;i<4;i++){float a=g+i*PI/8;box(c,v(cosf(a),sinf(a),0),v(-sinf(a),cosf(a),0),v(0,0,1),v(r,r*.38f,.035f),co,0,.08f);}box(c,v(1,0,0),UP,v(0,0,1),v(.08f,.08f,.07f),hexc(0xC9A46A),0,.35f);}}}
static void decorar(Esc e,int ie,float t){N0=N;if(e.k==1){B[0].tx=3;pared(t);return;}
  float R=vertical?11:13.5f,p=1.5f;if(conpiso&&!suelo){suelo=1;sy=sy0;}if(suelo){sr0=fmaxf(sr0*1.25f,9);sr1=fmaxf(sr1*1.35f,17);}
  if(rtren>0)tren(t,sy0);
  int a0=(int)floorf((tgt.x-R)/p),a1=(int)ceilf((tgt.x+R)/p),b0=(int)floorf((tgt.z-R)/p),b1=(int)ceilf((tgt.z+R)/p);
  for(int a=a0;a<=a1;a++)for(int b=b0;b<=b1;b++){int k=((a+500)*1000+b+500)+ie*77;float x=a*p+(hsh(k,11)-.5f)*.35f,z=b*p+(hsh(k,12)-.5f)*.35f,d=hypotf(x-tgt.x,z-tgt.z);if(d>R||N>MB-60)continue;
    if(!libre(occ,x,z,vertical?1.2f:1.0f)||hsh(k,13)<.10f)continue;if(rtren>0&&fabsf(hypotf(x-centro.x,z-centro.z)-rtren)<.95f)continue;int bajo=!libre(vis_,x,z,.5f);
    if(vertical){if(bajo||d<4.5f||hsh(k,14)<.45f)continue;torre(x,z,niey+3,.55f+.2f*hsh(k,2),1.2f+2.6f*hsh(k,1),0,(int)(hsh(k,3)*90),14);continue;}
    float q=1-ss(R-2.2f,R-.3f,d);int n=N;cosa(a,b,x,z,sy0,d,bajo,t,k);if(q<1)for(int i=n;i<N;i++)B[i].c.y-=(1-q)*4;}}
// dibujo del piso y de las caras con textura
static V piso(V p){V c=sc;float x=p.x,z=p.z;if(mundo<0)return c;if(mundo==6)return piso_p?piso_p(p):c;
  if(mundo==0||mundo==3){float a=fabsf(fr1(x/6+.125f)-.5f)*6,b=fabsf(fr1(z/6+.125f)-.5f)*6;int ca=a<.42f,cb_=b<.42f;V as=mundo==3?hexc(0x11152C):mix(hexc(0x8D93A3),sc,.35f);if(ca||cb_){c=as;if(ca&&!cb_&&a<.035f&&fr1(z*1.1f)<.55f)c=hexc(0xF4E3B0);if(cb_&&!ca&&b<.035f&&fr1(x*1.1f)<.55f)c=hexc(0xF4E3B0);}else if(a<.52f||b<.52f)c=mix(sc,v(1,1,1),.35f);else{float u=fr1(x*1.0f),w=fr1(z*1.0f);if(u<.03f||w<.03f)c=mul(c,.90f);}}
  else if(mundo==1){float w=.72f;int i=(int)floorf(x/w);float u=fr1(x/w),o=hsh(i,61)*5,q=fr1((z+o)/4.2f);int j=(int)floorf((z+o)/4.2f);V m=mix(hexc(0xD9A871),hexc(0xEBC793),hsh(i,62+j));float ve=.5f+.5f*sinf((u+.25f*sinf(z*1.3f+i))*24+i*3);c=mix(mul(m,.93f+.07f*ve),sc,.30f);if(u<.022f||q<.005f)c=mul(c,.62f);}
  else if(mundo==2){int i=(int)floorf(x/1.5f)+(int)floorf(z/1.5f);c=mix((i&1)?hexc(0x8CCB74):hexc(0x9AD582),sc,.22f);float u=fr1(x/3)-.5f,w=fr1(z/3)-.5f,r=hypotf(u,w)*3;if(r<.34f&&hsh((int)floorf(x/3),71+(int)floorf(z/3))<.5f)c=mix(hexc(0xE9E3D4),sc,.2f);}
  else if(mundo==4){int i=(int)floorf(x/1.1f)+(int)floorf(z/1.1f);c=(i&1)?mix(sc,v(1,1,1),.45f):mix(sc,hexc(P->t[0]),.22f);float u=fr1(x/1.1f),w=fr1(z/1.1f);if(u<.02f||w<.02f)c=mul(c,.85f);}
  else{float a=sinf(x*.9f+.6f*sinf(z*.7f))+sinf(z*.8f+.7f*sinf(x*.5f));c=mix(hexc(0xF3F7FE),mix(hexc(0xBFD0EC),sc,.3f),ss(.2f,1.6f,a)*.55f);}
  return c;}
static void cara(S*s,Box*b,V l){ // l = punto en la pieza
  if(b->tx==1){V n=s->n;if(fabsf(n.y)>.5f)return;float u=fabsf(l.x)/b->h.x>fabsf(l.z)/b->h.z?l.z:l.x,wd=fabsf(l.x)/b->h.x>fabsf(l.z)/b->h.z?b->h.z:b->h.x;int nc=(int)fmaxf(2,roundf(wd*2/.27f));float q=(u/wd*.5f+.5f)*nc,y=s->p.y/.30f;int i=(int)floorf(q),j=(int)floorf(y);
    if(fr1(q)>.24f&&fr1(q)<.76f&&fr1(y)>.22f&&fr1(y)<.74f){int cx=fabsf(l.x)/b->h.x>fabsf(l.z)/b->h.z,id=(int)floorf(b->c.x*13+.37f)+(int)floorf(b->c.z*29+.37f);float r=hsh(id+i*7,j+80+(cx?(l.x>0?1000:2000):(l.z>0?3000:4000)));if(mundo==3){if(r<.6f){s->c=mix(hexc(0xFFC861),hexc(0xFF9A5A),hsh(id+i,j));s->g=fmaxf(s->g,.85f);}else s->c=hexc(0x141A38);}else{s->c=mix(mul(s->c,.42f),hexc(0x9FD3EE),.45f);s->gl=.22f;}}}
  else if(b->tx==3){float y=s->p.y/.62f,x=s->p.x/.62f;int j=(int)floorf(y),i=(int)floorf(x);float a=fr1(x),c=fr1(y);if(a<.03f||c<.03f)s->c=mul(s->c,.80f);else s->c=mul(s->c,.95f+.08f*hsh(i,j+200));if(a>.03f&&a<.06f)s->c=mix(s->c,v(1,1,1),.2f);}}
static V fondo(V d,V bg){ // cielo: solo se nota si la cámara mira hacia el horizonte
  if(mundo==6)return cielo_p?cielo_p(d,bg):bg;if(mundo<0||d.y<0)return bg;float a=atan2f(d.z,d.x),k=ss(0,.22f,d.y),k2=ss(0,.07f,d.y);V c=mix(bg,mix(mix(cB,v(1,1,1),.35f),cT,ss(0,.5f,d.y)),k);
  for(int i=0;i<3;i++){float h=.15f-.045f*i+.035f*sinf(a*(3+i*2)+i*2+seed)+.018f*sinf(a*(9+4*i)+i);if(d.y<h)c=mix(c,mix(cB,hexc(P->t[1+i*2]),.10f+.09f*i),k2*.55f);}
  if(P->noche&&d.y>.1f){float q=a*40,w=d.y*60;float s=hsh((int)floorf(q),(int)floorf(w)+300);if(s>.985f){float u=fr1(q)-.5f,z=fr1(w)-.5f;c=add(c,mul(v(1,1,1),.8f*ss(.25f,.05f,hypotf(u,z))));}}
  return c;}
