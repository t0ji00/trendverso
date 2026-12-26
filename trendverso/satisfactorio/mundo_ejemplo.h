// EJEMPLO de mundo continuo (modelo para el agente; no sale en videos): un puerto de juguete. La canica recorre un muelle en espiral que se va armando etapa por etapa
// alrededor de un faro. Todo es un solo lugar: nunca hay corte, lo ya construido se queda, y al final la cámara se aleja y se ve completo.
static V en_piso(V p){ // agua: ondas que nacen donde la canica acaba de rebotar
  V c=mix(hexc(0x5FB7D4),hexc(0x8FD6E4),.5f+.5f*sinf(p.x*1.1f+.8f*sinf(p.z*.9f)));float a=fabsf(sinf(p.x*2.3f+sinf(p.z*3.1f))*sinf(p.z*2.1f));return mix(c,v(1,1,1),.35f*ss(.93f,.99f,a));}
static void en_palmera(float x,float z,float y,int k){for(int i=0;i<4;i++)boxy(v(x+.05f*i*i*.3f,y+.2f+.36f*i,z),.3f*i,v(.07f,.19f,.07f),hexc(0xB07C4F),0,.04f);
  for(int i=0;i<6;i++){float a=i*PI/3+hsh(k,1);V d=v(cosf(a),-.35f,sinf(a));d=norm(d);V w=norm(crs(UP,d));box(add(v(x+.13f,y+1.55f,z),mul(d,.34f)),d,norm(crs(d,w)),w,v(.36f,.025f,.10f),mix(hexc(0x4FA463),hexc(0x8CC95A),hsh(k,i)),0,.05f);}}
static void en_bote(float x,float z,float t,int k){float y=.02f+.05f*sinf(t*1.6f+k),g=hsh(k,2)*6;boxy(v(x,y+.10f,z),g,v(.42f,.10f,.19f),pc(lo+(int)(hsh(k,3)*(hi-lo))),0,.10f);boxy(v(x,y+.23f,z),g,v(.44f,.03f,.21f),hexc(P->n),0,.08f);
  boxy(v(x,y+.75f,z),g,v(.02f,.52f,.02f),hexc(0xB07C4F),0,.05f);boxy(v(x+.13f*cosf(g),y+.78f,z+.13f*sinf(g)),g,v(.13f,.38f,.012f),hexc(0xFFFFFF),0,.05f);}
static void en_pieza(int k,V p,float giro,V c,float g,float b){ // las piezas de las otras canicas, propias del puerto: barriles para el bajo y boyas para el acompañamiento
  float y=p.y-(1-b)*1.1f;if(b<.02f)return;
  if(k){for(int j=0;j<2;j++){float w=giro+j*PI/4;boxy(v(p.x,y-.05f-.001f*j,p.z),w,v(.24f*b,.05f,.24f*b),c,g,.12f);boxy(v(p.x,y-.30f,p.z),w,v(.27f*b,.20f,.27f*b),mul(c,.60f),.35f*g,.08f);}
    for(int i=0;i<2;i++)for(int j=0;j<2;j++)boxy(v(p.x,y-.17f-.24f*i,p.z),giro+j*PI/4,v(.285f*b,.025f,.285f*b),hexc(0xC9A46A),.3f*g,.35f);float h=fmaxf(.01f,(y-.5f)*.5f);boxy(v(p.x,h,p.z),giro,v(.10f,h,.10f),hexc(0xB07C4F),0,.05f);}
  else{for(int j=0;j<2;j++)boxy(v(p.x,y-.04f-.001f*j,p.z),giro+j*PI/4,v(.13f*b,.04f,.13f*b),c,g,.12f);boxy(v(p.x,y-.11f,p.z),giro,v(.10f*b,.035f,.10f*b),hexc(0xFFFFFF),.4f*g,.08f);float h=fmaxf(.01f,(y-.14f)*.5f);boxy(v(p.x,h,p.z),giro,v(.03f,h,.03f),hexc(0xC9A46A),0,.3f);}}
static void esc_nueva(Esc e,float t,int s,int todo,float u){
  static float ang[MN],rad[MN];static int ep[MN];float paso=.66f,pitch=2.5f,r0=2.3f;
  float R=sqrtf(fmaxf(M,2)*paso*pitch/PI+r0*r0),a=0,r=R;
  for(int i=0;i<M;i++){ang[i]=a;rad[i]=r;ep[i]=etapa(mt[i]);float d=paso/r;a+=d;r=fmaxf(r-pitch*d/(2*PI),r0);
    float y=.42f;int k=ep[i];float j=i;if(k%3==1)y+=.22f*(1-cosf(j*.7f));if(k%3==2)y+=.16f*((i%4)<2?1:0);y+=1.1f*alto(i);mp[i]=v(rad[i]*cosf(ang[i]),y+.30f,rad[i]*sinf(ang[i]));}
  voz_pieza=en_pieza;
  float fin=t-tfin;V faro=v(0,3.9f,0);
  if(todo){
    piso_p=en_piso;suelo=1;sy=0;
    float q=cl(sidx(t),0,M-1.001f);int i0=(int)q;V f=mix(mp[i0],mp[i0+1<M?i0+1:i0],q-i0);f.y=.6f;
    // cámara: sigue a la canica por fuera de la espiral y, en el final, se aleja hasta ver el puerto entero
    float al=ss(tfin-3.2f,tfin+1.6f,t),an=atan2f(f.z,f.x)+.55f;V c1=add(f,v(4.9f*cosf(an),4.3f,4.9f*sinf(an))),t1=add(f,v(-.6f*cosf(an),.1f,-.6f*sinf(an))),c2=v((R+9)*cosf(an),R*1.55f+5,(R+9)*sinf(an));
    cam=mix(c1,c2,al);tgt=mix(t1,v(0,.8f,0),al);bruma0=mix(v(8.5f,0,0),v(R+5,0,0),al).x;bruma1=mix(v(15,0,0),v(R+14,0,0),al).x;sr0=bruma0;sr1=bruma1;
    for(int i=0;i<M;i++){int k=ep[i];float b=nace(k,t-.05f*0,2.4f),d=t-mt[i],g=gl(d,3.2f);if(b<=.001f||!mia(i)||!cerca(mp[i].x,mp[i].z,1))continue; // solo las notas de la principal: las otras voces traen su canica y su fila
     
      float o=ss(0,1,cl(b*1.8f-.8f*hsh(i,9),0,1)),y=mp[i].y-.30f-.09f+spr(d)*.8f-(1-o)*1.4f,w=ang[i];V c=pc(nm[Mi[i]]);if(fin>0)g=fmaxf(g,.8f*gl(fin-.004f*(M-i),1.6f));
      if(k%3==0){boxy(v(mp[i].x,y,mp[i].z),w,v(.34f,.09f,.27f),c,g,.06f);for(int j=-1;j<=1;j+=2)boxy(v(mp[i].x+j*.24f*cosf(w),y-.45f,mp[i].z+j*.24f*sinf(w)),w,v(.05f,.40f,.05f),hexc(0xB07C4F),0,.05f);}
      else if(k%3==1){boxy(v(mp[i].x,y,mp[i].z),w,v(.34f,.09f,.27f),c,g,.06f);boxy(v(mp[i].x,(y-.1f)*.5f,mp[i].z),w,v(.24f,fmaxf(.02f,(y-.1f)*.5f),.22f),mix(hexc(P->n),c,.18f),0,.05f);}
      else{boxy(v(mp[i].x,y,mp[i].z),w,v(.30f,.09f,.27f),c,g,.06f);boxy(v(mp[i].x,y,mp[i].z),w+PI/4,v(.27f,.085f,.27f),c,g,.06f);boxy(v(mp[i].x,y-.16f,mp[i].z),w,v(.36f,.05f,.30f),hexc(P->n),0,.06f);}
      if(i%8==4){float x=(rad[i]+.72f)*cosf(w),z=(rad[i]+.72f)*sinf(w);boxy(v(x,.55f*o-.2f,z),w,v(.035f,.75f,.035f),hexc(0xC9A46A),0,.3f);float bb=gl(fmodf(fmaxf(t-mt[0],0),1.2f),3);boxy(v(x,1.36f*o-.2f,z),w,v(.10f,.12f,.10f),hexc(0xFFE2A0),t>=mt[i]?.35f+.5f*bb:0,.05f);}}
    // faro: crece un piso por etapa y se enciende con el acorde final
    int E=etapa(t);for(int k=0;k<=E+1&&k<7;k++){float b=nace(k,t,2.0f);if(b<=0)continue;float w=1.05f-.09f*k;for(int j=0;j<2;j++)boxy(v(0,.25f+.5f*k-(1-b)*.9f,0),j*PI/4,v(w,.25f*b+.001f,w),(k&1)?hexc(0xFFFFFF):hexc(P->t[8]),0,.07f);}
    if(E>=nE-1){float g=fin>0?.4f+.6f*gl(fin,.5f):.1f;boxy(add(faro,v(0,-.18f,0)),0,v(.62f,.05f,.62f),hexc(0xC9A46A),0,.35f);boxy(add(faro,v(0,.12f,0)),t*1.5f,v(.32f,.26f,.32f),hexc(0xFFD97A),g,.1f);boxy(add(faro,v(0,.46f,0)),0,v(.45f,.08f,.45f),hexc(P->t[8]),0,.07f);}
    adorno(); // ---- desde aquí, decorado
    for(int k=0;k<64;k++){float w=k*2.399963f,d=R+2.6f+9.5f*sqrtf((k+.5f)/64),x=d*cosf(w),z=d*sinf(w);if(!cerca(x,z,1))continue;int h=(int)(hsh(k,5)*4);
      if(h==0){en_bote(x,z,t,k);continue;}
      boxy(v(x,.05f,z),w,v(.95f,.10f,.85f),hexc(0xF3DDB0),0,.03f);boxy(v(x,.12f,z),w+.5f,v(.80f,.09f,.75f),hexc(0x9BD07F),0,.03f);
      if(h==1){en_palmera(x,z,.2f,k);en_palmera(x+.45f,z+.3f,.2f,k+90);}else torre(x,z,.2f,.38f,.7f+1.2f*hsh(k,6),0,k,0);}
    for(int i=6;i<M;i+=9){float w=ang[i],d=rad[i]-1.25f;if(d<r0+.4f||!cerca(d*cosf(w),d*sinf(w),1))continue;if(nace(ep[i],t,2.4f)>.9f)en_bote(d*cosf(w),d*sinf(w),t,i);}
  }
  {V p=hop(t,mt,mp,M,30,1.1f);if(fin>0&&M>1){float w=ss(0,.9f,fin);V a0=mp[M-1],b=add(faro,v(0,.80f,0));p=mix(a0,b,w);p.y+=4*1.6f*w*(1-w);}bola(s,p,.27f,oro);nb++;}
  (void)u;}
