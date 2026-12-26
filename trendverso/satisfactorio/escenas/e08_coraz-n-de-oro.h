// Corazón de oro: dos ascensores de cadena suben canicas y con cada nota lanzan una pareja que encaja EXACTO en un corazón de casillas hexagonales.
// En el centro hay un hoyo dorado vacío desde el primer cuadro. La canica de oro toca la marimba de arriba y, cuando todo está lleno, da un salto enorme,
// cae en el hoyo y el corazón entero late con cada nota final. Abajo, tres engranajes que engranan de verdad mueven las cadenas.
static float e8_cx[97],e8_cy[97],e8_gx[MBL],e8_gy[MBL],e8_paso;static int e8_G,e8_K=-1;
static const int e8_PV=96;
static const float e8_E=.135f,e8_CY=3.72f,e8_CZ=.95f,e8_TH=.42f;
static float e8_sc=1,e8_HY=.12f;static int e8_nb;
static V e8_tono(float x){x=cl(x,0,1)*8;int i=(int)x;if(i>7)i=7;return mix(hexc(P->t[i]),hexc(P->t[i+1]),x-i);}
static float e8_dt(void){return M>1?fmaxf((mt[M-1]-mt[0])/(M-1),.05f):.3f;}
static float e8_tk(int k){float d=e8_dt();return k<0?mt[0]+k*d:k>=M?mt[M-1]+(k-M+1)*d:mt[k];}
static void e8_curva(void){for(int i=0;i<=e8_PV;i++){float a=2*PI*i/e8_PV,q=sinf(a);e8_cx[i]=16*q*q*q*e8_E;e8_cy[i]=(13*cosf(a)-5*cosf(2*a)-2*cosf(3*a)-cosf(4*a)+2.5f)*e8_E;}}
// distancia al borde del corazón (positiva por dentro)
static float e8_dist(float x,float y){float m=1e9f;int d=0;for(int i=0;i<e8_PV;i++){float ax=e8_cx[i],ay=e8_cy[i],bx=e8_cx[i+1]-ax,by=e8_cy[i+1]-ay,q=cl(((x-ax)*bx+(y-ay)*by)/(bx*bx+by*by+1e-9f),0,1);
    m=fminf(m,hypotf(x-ax-q*bx,y-ay-q*by));if((ay>y)!=(ay+by>y)&&x<bx*(y-ay)/by+ax)d=!d;}return d?m:-m;}
// casillas en panal, simétricas, con el hoyo central libre: cada grupo = una pareja (o una sola en el eje)
static int e8_llena(float p,int guarda){int g=0,b=0;float h=p*.8660254f;for(int j=-9;j<=9;j++)for(int i=0;i<9;i++){float x=(i+((j&1)?.5f:0))*p,y=e8_HY+j*h;if(hypotf(x,y-e8_HY)<p*1.1f||e8_dist(x,y)<p*.47f)continue;
    if(guarda&&g<MBL){e8_gx[g]=x;e8_gy[g]=y;}g++;b+=x>.01f?2:1;}e8_nb=b;return b>60?999:g;}
// busca el tamaño y la altura del panal que mejor llenan el corazón con las notas que hay
static void e8_casillas(int K){if(e8_K==K)return;e8_K=K;e8_curva();float mejor=.85f,my=.12f,ma=-1;int mg=0;for(int q=0;q<11;q++){e8_HY=-.05f+.04f*q;for(float p=.85f;p>.38f;p-=.005f){int g=e8_llena(p,0);float a=e8_nb*p*p*(g>=K*.8f?1:.6f);if(g<=K&&g>0&&a>ma){ma=a;mg=g;mejor=p;my=e8_HY;}}}
  e8_HY=my;e8_paso=mejor;e8_G=mg;if(e8_G)e8_llena(mejor,1);}
// punto y pieza sobre el corazón inclinado; todo late junto con e8_sc
static V e8_h(float x,float y,float h){float s=sinf(e8_TH),c=cosf(e8_TH);x*=e8_sc;y=e8_HY+(y-e8_HY)*e8_sc;return v(x,e8_CY+y*c+h*s,e8_CZ-y*s+h*c);}
static void e8_ph(float x,float y,float h,float g,V m,V c,float b,float r){float s=sinf(e8_TH),k=cosf(e8_TH),p=cosf(g),q=sinf(g);V U=v(0,k,-s),W=v(0,s,k);
  box(e8_h(x,y,h),add(v(p,0,0),mul(U,q)),add(v(-q,0,0),mul(U,p)),W,v(m.x*e8_sc,m.y*e8_sc,m.z),c,b,r);}
static void e8_hex(float x,float y,float h,float r,float z,V c,float b,float q){for(int i=0;i<3;i++)e8_ph(x,y,h+.0004f*i,i*PI/3,v(r,r*.57735f,z),c,b,q);}
static void e8_viga(V a,V b,float w,V c,float q){V d=sub(b,a);float l=sqrtf(dot(d,d));d=mul(d,1/l);V X=norm(crs(d,v(.02f,.01f,1)));box(mix(a,b,.5f),X,d,crs(X,d),v(w,l*.5f,w),c,0,q);}
static void e8_z(V c,float g,V m,V col,float b,float q){box(c,v(cosf(g),sinf(g),0),v(-sinf(g),cosf(g),0),v(0,0,1),m,col,b,q);}
static void e8_eng(V c,float g,int n,float r,V a,V b,V met,float br){float k=r-.075f;for(int i=0;i<n/2;i++)e8_z(add(c,v(0,0,.0004f*i)),g+2*PI*i/n,v(r+.085f,.068f,.11f),a,br,.10f);
  for(int i=0;i<6;i++){float q=g+PI*i/6;e8_z(add(c,v(0,0,.012f+.0004f*i)),q,v(k,k*.268f,.12f),a,br,.10f);e8_z(add(c,v(0,0,.05f+.0004f*i)),q,v(r*.70f,r*.70f*.268f,.12f),b,br*.5f,.08f);}
  for(int i=0;i<3;i++)e8_z(add(c,v(0,0,.17f+.0004f*i)),g+PI*i/3,v(r*.62f,.075f,.045f),a,br,.10f);
  for(int i=0;i<6;i++){float q=g+PI*i/3;e8_z(add(c,v(r*.55f*cosf(q),r*.55f*sinf(q),.215f)),q,v(.045f,.045f,.03f),met,br,.35f);}
  for(int i=0;i<2;i++)e8_z(add(c,v(0,0,.21f)),g+PI*i/4,v(.17f,.17f,.06f+.001f*i),met,br,.35f);}
// momento en que el grupo g sale volando del ascensor: tres notas antes de encajar
static float e8_suelta(const int*li,int g,float d){return g<0||e8_G<1?e8_tk((e8_G?li[0]:0)-3)+g*d:g>=e8_G?e8_tk(li[e8_G-1]-3)+(g-e8_G+1)*d:e8_tk(li[g]-3);}
// la cadena: sube por delante, da la vuelta arriba y baja por detrás
static void e8_lazo(float s,float yt,float z0,float R,V*p,V*T,V*O){if(s<=0){*p=v(0,yt+s,z0+R);*T=v(0,1,0);*O=v(0,0,1);}else if(s<PI*R){float a=s/R;*O=v(0,sinf(a),cosf(a));*T=v(0,cosf(a),-sinf(a));*p=add(v(0,yt,z0),mul(*O,R));}
  else{*p=v(0,yt-(s-PI*R),z0-R);*T=v(0,-1,0);*O=v(0,0,-1);}}
static float e8_lat(float d){return d<0?0:d/.055f*expf(1-d/.055f);}
static void esc_8(Esc e,float t,int s,int todo,float u){
  static V gp[MN];static int li[MBL];
  V met=mul(hexc(0xE8BC62),.92f),ne_=hexc(P->n),fuerte=mul(hexc(P->t[1]),.80f),hondo=mul(hexc(P->t[0]),.80f),rojo=hexc(P->t[8]),lecho=mix(rojo,ne_,.62f);e8_sc=1;
  float a_=-.28f*cosf(PI*u),el=.20f,D=12.2f-.35f*ss(.70f,.92f,u);
  if(todo){suelo=1;sy=-.62f;sr0=9;sr1=17;tgt=v(0,3.62f,.45f);cam=add(tgt,v(D*cosf(el)*sinf(a_),D*sinf(el),D*cosf(el)*cosf(a_)));}
  if(M<1)return;
  float dt=e8_dt();int Kf=M>10?M-7:M>1?(M+1)/2:1,KG=Kf+1<M?Kf+1:M-1;e8_casillas(Kf);
  int G=e8_G;for(int g=0;g<G;g++)li[g]=G>1?(int)(g*(Kf-1)/(float)(G-1)+.5f):0;
  float p=e8_paso,rb=fminf(.43f*p,.25f),rg=.35f,yt=6.05f,z0=.05f,R=.26f,xe=2.76f,sep=2*rb+.12f,zc=z0+R+.27f;
  float TG=mt[KG],fin=KG>=Kf?t-TG:-1;int na=-1;for(int i=0;i<M;i++)if(t>=mt[i])na=i;float dn=na>=0?t-mt[na]:-1;
  float late=fin>=0?e8_lat(dn):0;e8_sc=1+.07f*late;
  float E;{int g=-4;while(g<G+60&&t>=e8_suelta(li,g+1,dt))g++;float q0=e8_suelta(li,g,dt),q=cl((t-q0)/fmaxf(e8_suelta(li,g+1,dt)-q0,1e-3f),0,1);E=g+.35f*q+.65f*ss(0,.8f,q);}
  // marimba: una tecla por altura
  int us[128]={0},pos[128]={0},n=0;for(int i=0;i<M;i++)us[nm[Mi[i]]&127]=1;for(int i=0;i<128;i++)if(us[i])pos[i]=n++;
  float lw=fminf(.52f,4.2f/n),ky=6.22f,kz=-.55f;for(int i=0;i<M;i++)gp[i]=v((pos[nm[Mi[i]]&127]-(n-1)*.5f)*lw,ky+.07f+rg,kz);
  V W=v(0,sinf(e8_TH),cosf(e8_TH));
  if(todo){
    float db=1e9f;for(int i=0;i<Q;i++)if(t>=qt[i])db=t-qt[i];if(!Q&&na>=0)db=t-mt[na-na%4];int hb=db<1e8f;
    // ---- base: pedestal de baldosas altas (onda con el golpe grave), molduras doradas y plaza alrededor
    float bz=.45f,bw=.42f;for(int i=0;i<16;i++)for(int j=0;j<8;j++){float x=(i-7.5f)*bw,z=bz+(j-3.5f)*bw,o=.05f*hypotf(x,z-bz),g=hb?.38f*gl(db-o,4):0;
        boxy(v(x,-.22f+(hb?-.3f*spr(db-o):0),z),0,v(bw*.487f,.42f,bw*.487f),((i+j)&1)?hondo:fuerte,g,.08f);}
    for(int k=-1;k<=1;k+=2){boxy(v(0,k>0?.10f:-.52f,bz+4*bw+.03f),0,v(8*bw+.07f,.045f,.05f),met,0,.35f);for(int j=-1;j<=1;j+=2)boxy(v(j*(8*bw+.03f),k>0?.10f:-.52f,bz),0,v(.05f,.045f,4*bw+.02f),met,0,.35f);}
    // contador: una luz por cada pareja encajada; la última, grande y dorada, es la de la canica de oro
    for(int g=0;g<=G;g++){float x=(g-G*.5f)*fminf(6.2f/(G+1),.5f),d=g<G?t-mt[li[g]]:fin,w=g<G?fminf(.085f,2.4f/(G+1)):.13f;V c=g<G?e8_tono(g/fmaxf(G-1,1)):hexc(0xFFC45A);
      float q=d>=0?.35f+.65f*gl(d,3):0;if(fin>=0)q=fmaxf(q,gl(dn-.015f*(G-g),4));boxy(v(x,-.21f,bz+4*bw+.03f),0,v(w+.022f,w+.022f,.035f),met,0,.35f);boxy(v(x,-.21f,bz+4*bw+.06f+.03f*q),0,v(w,w,.045f),d>=0?c:mix(hondo,c,.22f),q,.08f);}
    for(int i=-7;i<=7;i++)for(int j=-6;j<=7;j++){float x=i*.8f,z=bz+(j-.5f)*.8f,h=hypotf(x,z-bz);if(h>5.7f||(fabsf(x)<3.f&&fabsf(z-bz)<1.4f))continue;float g=hb?.25f*gl(db-.06f*h,4):0;
        boxy(v(x,-.60f,z),0,v(.385f,.03f,.385f),mix(((i+j)&1)?hexc(P->t[2]):hexc(P->t[3]),ne_,.30f),g,.04f);}
    for(int j=-1;j<=1;j+=2)boxy(v(j*xe,.215f,z0+.18f),0,v(.24f,.012f,.56f),mul(hondo,.35f),0,.05f);
    // ---- engranajes: el central y los dos de los lados giran en sentido contrario, diente con hueco
    float A=E*2*PI/18,br=.22f*gl(dn,6);V ge=v(0,1.18f,1.02f);
    e8_eng(ge,A,18,.90f,hexc(P->t[5]),mix(hexc(P->t[5]),ne_,.72f),met,br);
    for(int j=-1;j<=1;j+=2){V c=v(j*1.72f,1.18f,1.02f);e8_eng(c,(j>0?PI+PI/16:PI/16)-A*18/16.f,16,.80f,hexc(P->t[7]),mix(hexc(P->t[7]),ne_,.72f),met,br);
      boxy(v(c.x,.68f,.78f),0,v(.12f,.50f,.08f),ne_,0,.06f);boxy(v(c.x,.24f,.78f),0,v(.26f,.05f,.18f),met,0,.35f);
      // brazos que cargan el corazón
      e8_viga(v(j*.95f,.2f,-.55f),e8_h(j*.95f,.35f,-.22f),.10f,fuerte,.07f);boxy(v(j*.95f,.25f,-.55f),0,v(.22f,.06f,.22f),met,0,.35f);e8_viga(v(j*.95f,1.9f,-.1f),v(j*(xe-.33f),1.9f,z0),.05f,met,.35f);}
    boxy(v(0,.68f,.78f),0,v(.12f,.50f,.08f),ne_,0,.06f);
    // ---- ascensores: postes, travesaños, luces que suben, cadena con repisas y rueda de arriba
    for(int j=-1;j<=1;j+=2){float x=j*xe;
      for(int k=-1;k<=1;k+=2){boxy(v(x+k*.31f,3.15f,z0),0,v(.065f,3.03f,.12f),fuerte,0,.08f);boxy(v(x+k*.31f,6.24f,z0),0,v(.095f,.07f,.15f),met,0,.35f);boxy(v(x+k*.31f,.27f,z0),0,v(.12f,.08f,.22f),met,0,.35f);
        for(int q=0;q<9;q++){float y=.75f+.62f*q,g=hb?gl(db-.045f*q,3.2f):0;boxy(v(x+k*.31f,y,z0+.13f),0,v(.045f,.075f,.045f),e8_tono(q/8.f),fin>=0?.2f+.8f*gl(dn-.03f*q,4):.12f+.88f*g,.10f);}}
      for(int q=0;q<6;q++)boxy(v(x,.9f+.95f*q,z0),0,v(.26f,.045f,.05f),met,0,.35f);
      boxy(v(x,yt,z0),0,v(.42f,.05f,.05f),met,0,.35f);for(int q=0;q<4;q++){float a=-E*sep/R+q*PI/4;box(v(x,yt,z0),v(1,0,0),v(0,cosf(a),sinf(a)),v(0,-sinf(a),cosf(a)),v(.14f+.0004f*q,.20f,.083f),hexc(P->t[6]),0,.12f);}
      int g0=(int)floorf(E)-(int)((yt+PI*R)/sep)-1,g1=(int)ceilf(E)+(int)(yt/sep)+1;
      for(int g=g0;g<=g1;g++){V c,T,O;float s0=(E-g)*sep-rb-.035f;if(s0>PI*R+yt-.3f||s0<-yt+.1f)continue;e8_lazo(s0,yt,z0,R,&c,&T,&O);c.x=x;float d=t-e8_suelta(li,g,dt),b=g>=0&&g<G?gl(d,5):0;
        float f=1-.80f*ss(-.02f,.30f,s0); // la repisa se pliega al dar la vuelta
        box(add(c,mul(O,.04f+.21f*f)),v(1,0,0),T,O,v(.20f,.028f,.21f*f),met,b*.5f,.30f);box(add(add(c,mul(O,.045f+.42f*f)),mul(T,.03f)),v(1,0,0),T,O,v(.20f,.055f,.022f),hexc(P->t[7]),b,.10f);
        for(int m=0;m<2;m++){e8_lazo(s0+sep*(.25f+.5f*m),yt,z0,R,&c,&T,&O);c.x=x;box(c,v(1,0,0),T,O,v(m?.09f:.12f,sep*.235f,.035f),m?met:ne_,0,.25f);}}
      // soporte de la marimba
      boxy(v(j*2.42f,5.98f,-.33f),0,v(.06f,.07f,.34f),met,0,.35f);}
    // ---- marimba con tubos
    for(int k=-1;k<=1;k+=2)boxy(v(0,5.99f-k*.10f,kz+k*.22f),0,v(2.48f,.055f,.045f),met,0,.35f);
    for(int m=0;m<128;m++)if(us[m]){float x=(pos[m]-(n-1)*.5f)*lw,d=1e9f;for(int i=0;i<Kf;i++)if((nm[Mi[i]]&127)==m&&t>=mt[i])d=t-mt[i];float g=d<1e8f?gl(d,3.2f):0;if(fin>=0)g=fmaxf(g,.7f*gl(dn-.04f*pos[m],5));
      float y=ky+(d<1e8f?spr(d)*.7f:0),l=.22f+.30f*(n-1-pos[m])/fmaxf(n-1,1);V U=v(0,cosf(.45f),sinf(.45f)),Z=v(0,-sinf(.45f),cosf(.45f)),c=v(x,y-.04f,kz);box(c,v(1,0,0),U,Z,v(lw*.465f,.09f,.46f),pc(m),g,.08f);
      for(int k=-1;k<=1;k+=2)box(add(add(c,mul(U,.095f)),mul(Z,k*.34f)),v(1,0,0),U,Z,v(.04f,.02f,.04f),met,0,.35f);
      boxy(v(x,5.80f-l,kz),0,v(lw*.27f,l,.10f),mix(pc(m),ne_,.45f),g*.5f,.12f);boxy(v(x,5.80f-2*l,kz),0,v(lw*.32f,.04f,.12f),met,0,.35f);}
    // ---- corazón: fondo, aro con bombillas
    for(int i=0;i<30;i++){float yq=-1.97f+i*.131f+.0655f,x0=-1,x1=-1;for(int k=0;k<=110;k++){float x=k*.02f;if(e8_dist(x,yq)>-.03f){if(x0<0)x0=x;x1=x;}}if(x0<0)continue;
      if(x0<.03f)e8_ph(0,yq,-.13f,0,v(x1+.02f,.068f,.09f),lecho,0,.04f);else for(int j=-1;j<=1;j+=2)e8_ph(j*(x0+x1)*.5f,yq,-.13f,0,v((x1-x0)*.5f+.02f,.068f,.09f),lecho,0,.04f);}
    float l=0,lt=0;for(int i=0;i<e8_PV;i++)lt+=hypotf(e8_cx[i+1]-e8_cx[i],e8_cy[i+1]-e8_cy[i]);
    int nr=52,k=0;float sg=lt/nr;for(int i=0;i<e8_PV;i++){float dx=e8_cx[i+1]-e8_cx[i],dy=e8_cy[i+1]-e8_cy[i],d=hypotf(dx,dy);
      while(k<nr&&(k+.5f)*sg<=l+d){float q=((k+.5f)*sg-l)/fmaxf(d,1e-5f),a=atan2f(dy,dx),x=e8_cx[i]+dx*q-sinf(a)*.07f,y=e8_cy[i]+dy*q+cosf(a)*.07f;
        int z=((k-na)%4+4)%4,kk=k<nr/2?k:nr-1-k;float g=fin>=0?.55f*gl(dn-.012f*kk,4.5f):0;e8_ph(x,y,-.01f,a,v(sg*.515f,.115f,.21f),rojo,g*.6f,.14f);
        if(k%2==0)e8_ph(x,y,.21f,a,v(.055f,.055f,.045f),hexc(0xFFD27A),fin>=0?.35f+.65f*gl(dn,4):z==0?.3f+.7f*gl(dn,3.5f):.12f,.10f);k++;}
      l+=d;}
    // ---- casillas: claras vacías; al encajar la canica se encienden con su color
    float ymin=1e9f,ymax=-1e9f;for(int g=0;g<G;g++){ymin=fminf(ymin,e8_gy[g]);ymax=fmaxf(ymax,e8_gy[g]);}
    for(int g=0;g<G;g++){float d=t-mt[li[g]],al=(e8_gy[g]-ymin)/fmaxf(ymax-ymin,.1f);V c=e8_tono(al);for(int j=-1;j<=1;j+=2){float x=j*e8_gx[g],y=e8_gy[g];if(e8_gx[g]<.01f&&j>0)continue;
        float gg=.9f*gl(d,3.2f),h=spr(d)*.5f,av=d<0?ss(-2*dt,0,d):1;if(fin>=0)gg=fmaxf(gg,.45f*gl(dn-.10f*hypotf(x,y-e8_HY),5));
        e8_hex(x,y,-.03f+h,p*.488f,.06f,mix(mix(ne_,c,.22f),mix(ne_,c,.72f),av),gg,.05f);if(d<0)e8_hex(x,y,.0f,rb*.62f,.035f,mul(mix(ne_,c,.55f),.62f),.4f*av,.03f);}}
    // ---- hoyo dorado: espera vacío y late cada vez más
    float an=fin>=0?gl(dn,3.f):(.12f+.55f*u)*gl(dn,4),rh=fminf(p*1.20f,.62f);for(int i=0;i<6;i++)e8_ph(0,e8_HY,-.03f+.0004f*i,i*PI/6,v(rh,rh*.268f,.045f),mul(hexc(P->t[0]),.55f),0,.05f);
    for(int i=0;i<18;i++){float a=2*PI*i/18;e8_ph(.47f*cosf(a),e8_HY+.47f*sinf(a),.05f,a,v(.075f,PI*.47f/18*1.08f,.10f+.03f*an),mul(hexc(0xFFC45A),.95f),an,.30f);}
    e8_hex(0,e8_HY,.02f,.20f,.012f,hexc(0xFFC45A),.25f+an,.1f);
    // ---- confeti del remate, desde lo alto de los dos ascensores
    if(fin>=0)for(int i=KG;i<M;i++){float z=t-mt[i];if(z<0||z>2.f)continue;for(int m=0;m<44;m++){int j=m&1?1:-1;float vx=-j*(.2f+2.6f*hsh(i*31+m,2)),vy=2.2f+3.4f*hsh(i*31+m,1),vz=.6f+2.0f*hsh(i*31+m,3),y=yt+.4f+vy*z-4.6f*z*z;if(y<.3f)continue;
        float a=z*(5+6*hsh(m,4))+m,b=z*(4+5*hsh(m,5));V A1=v(cosf(a),0,sinf(a)),A2=v(-sinf(a)*sinf(b),cosf(b),cosf(a)*sinf(b));box(v(j*xe+vx*z,y,.4f+vz*z),A1,A2,crs(A1,A2),v(.075f,.05f,.014f),e8_tono(hsh(m,6)),.35f,.10f);}}
  }
  // ---- canica de oro
  V H0=add(e8_h(0,e8_HY,.02f),mul(W,rg)),b;
  if(t<mt[Kf-1]||KG<Kf)b=hop(t,mt,gp,Kf,58,.62f);
  else if(t<TG){float q=(t-mt[Kf-1])/fmaxf(TG-mt[Kf-1],1e-3f);V a=gp[Kf-1];b=mix(a,H0,q);b.z=a.z+(H0.z-a.z)*powf(q,.75f);b.y+=4*1.25f*q*(1-q);}
  else{float D_=na+1<M?mt[na+1]-mt[na]:dt,q=cl(dn/D_,0,1);b=add(H0,mul(W,4*.42f*q*(1-q)));}
  bola(s,b,rg,v(1,.62f,.14f));nb++;
  // ---- canicas del corazón
  float y0=1e9f,y1=-1e9f;for(int g=0;g<G;g++){y0=fminf(y0,e8_gy[g]);y1=fmaxf(y1,e8_gy[g]);}
  for(int g=0;g<G;g++)for(int j=-1;j<=1;j+=2){int solo=e8_gx[g]<.01f;if(solo&&((g&1)?1:-1)!=j)continue;if(nb>=MBL)break;
    float ta=e8_suelta(li,g,dt),tb=mt[li[g]];V c=e8_tono((e8_gy[g]-y0)/fmaxf(y1-y0,.1f)),z=add(e8_h(j*e8_gx[g],e8_gy[g],.03f),mul(W,rb)),q0=v(j*xe,yt,zc),w;
    if(t<ta)w=v(j*xe,yt+(E-g)*sep,zc);
    else if(t<tb){float q=(t-ta)/(tb-ta);w=mix(q0,z,q);w.y+=4*.62f*q*(1-q);w.z+=4*.30f*q*(1-q);}
    else{w=z;float d=t-tb,h=0;if(d<.2f)h=4*.16f*(d/.2f)*(1-d/.2f);
      // cada llegada hace saltar un poco a las vecinas, como una ola
      if(fin<0)for(int i=na;i>=0&&i>na-3;i--)for(int m=g+1;m<G;m++)if(li[m]==i){float r=fminf(hypotf(e8_gx[g]*j-e8_gx[m],e8_gy[g]-e8_gy[m]),hypotf(e8_gx[g]*j+e8_gx[m],e8_gy[g]-e8_gy[m])),q=(t-mt[i]-.10f*r)/.22f;if(q>0&&q<1)h+=4*.13f*expf(-.55f*r)*q*(1-q);}
      if(fin>=0){float q=(dn-.07f*hypotf(e8_gx[g],e8_gy[g]-e8_HY))/(dt*.62f);if(q>0&&q<1)h+=4*.30f*q*(1-q);}
      w=add(w,mul(W,h));}
    bola(s,w,rb,c);nb++;}
}
