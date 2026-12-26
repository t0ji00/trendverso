// Carrera: cuatro canicas bajan una escalera de cuatro carriles. Todas caen con cada nota; una salta de a uno o de a dos y así cambia el puntero.
static void esc_7(Esc e,float t,int s,int todo,float u){
  static float pz[4][MN];static V pp[4][MN];static int pk[4][MN];
  V cc[4]={oro,azul,v(.95f,.16f,.22f),v(.16f,.80f,.42f)};
  int Mf=M-5,gana=seed%4,F=(int)(1.5f*(Mf-1)+.5f),q=1;float dz=.60f,dy=.30f;
  for(int j=0;j<4;j++){int meta=j==gana?F:F-q++;int dobles=meta-(Mf-1),k=0;
    for(int i=0;i<M;i++){pk[j][i]=k;pz[j][i]=k;pp[j][i]=v((j-1.5f)*.74f,-k*dy+.10f+.24f,-k*dz);
      if(i<Mf-1){int quedan=Mf-1-i;int d=dobles>0&&hsh(i,40+j)<dobles/(float)quedan;if(d)dobles--;k+=1+d;}else k++;}}
  if(todo){
    float c=0;for(int a=-8;a<=8;a++){float x=cl(idx(t+a*.08f),0,M-1.001f);int i=(int)x;float w=x-i,mx=-1e9f,md=0;for(int j=0;j<4;j++){float y=pz[j][i]*(1-w)+pz[j][i+1]*w;mx=fmaxf(mx,y);md+=y*.25f;}c+=.5f*(mx+md);}c/=17;
    float tw=mt[Mf-1];
    for(int k=(int)c-9;k<=(int)c+30;k++){if(k<-5||k>F+16)continue;for(int j=0;j<4;j++){float d=1e9f;for(int i=0;i<M;i++)if(pk[j][i]==k&&t>=mt[i])d=t-mt[i];
        V base=mix(hexc(P->n),cc[j],((k+j)&1)?.98f:.62f);if(k==F||k==F+1)base=((k+j)&1)?v(.02f,.02f,.03f):v(.95f,.95f,.95f);
        float o=t-tw-(k-F)*.045f,g=d<1e8f?gl(d,3.4f):0;if(k>F&&o>0){base=mix(base,cc[gana],ss(0,.12f,o));g=fmaxf(g,gl(o,2.2f));}
        boxy(v((j-1.5f)*.74f,-k*dy+(d<1e8f?spr(d):0)+(k>F&&o>0?spr(o):0),-k*dz),0,v(.345f,.10f,.285f),base,g,.05f);}}
    V dir=norm(v(0,-dy,-dz)),n=norm(v(0,dz,-dy));for(int j=-1;j<=1;j+=2)box(v(j*1.64f,-(c+8)*dy+.05f,-(c+8)*dz),v(1,0,0),n,dir,v(.07f,.13f,12.f),hexc(P->n),0,.06f);
    for(int j=-1;j<=1;j+=2)boxy(v(j*1.64f,-F*dy+1.5f,-F*dz),0,v(.09f,1.6f,.09f),hexc(0xC9A46A),0,.3f);
    for(int i=0;i<12;i++)for(int r=0;r<2;r++)boxy(v((i-5.5f)*.2885f,-F*dy+3.1f+r*.26f,-F*dz),0,v(.143f,.128f,.06f),((i+r)&1)?v(.02f,.02f,.03f):v(.95f,.95f,.95f),t>tw?.35f*gl(t-tw,1.2f):0,.05f);
    float a=.34f*sinf(.42f*(t-e.a)-.6f),R=6.0f;V m=v(0,-c*dy,-c*dz);cam=add(m,v(R*sinf(a),5.5f,R*.80f*cosf(a)));tgt=add(m,v(0,-.35f,-1.25f));}
  for(int j=0;j<4;j++){bola(s,hop(t,mt,pp[j],M,46,1.1f),.24f,cc[j]);nb++;}
  (void)u;}
