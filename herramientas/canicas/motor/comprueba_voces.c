// Golpes, choques y encuadre de cada canica de voz.  comprueba_voces partitura.txt semilla t0 t1
#define main main_motor
#include "sat.c"
#undef main
#ifdef MUNDO9
#define YO(t) e9_canica(t)
#define RY .47f
#else
#define YO(t) vm_yo(t)
#define RY vm_R
#endif
#ifndef ESC
#ifdef MUNDO9
#define ESC 1
#else
#define ESC vz_S
#endif
#endif
static int nch,salta;static Esc E0;
int main(int ac,char**av){FILE*f=fopen(av[1],"r");char ln[256];while(fgets(ln,256,f)){float a,b,c;int k,p,m;
    if(ln[0]=='E'&&sscanf(ln+1,"%d %f %f %d",&k,&a,&b,&p)==4)es[ne++]=(Esc){k,p%7,a,b};
    else if(ln[0]=='N'&&sscanf(ln+1,"%f %d %f %d",&a,&m,&c,&k)==4){nt[nn]=a;nm[nn]=m;nve[nn]=c;nv[nn++]=k;}
    else if(ln[0]=='S'&&sscanf(ln+1,"%f",&a)==1)et[nE++]=a;else if(ln[0]=='F')sscanf(ln+1,"%f",&tfin);}
  un_mundo=1;et[nE]=es[ne-1].b;seed=atoi(av[2]);oro=v(1,.74f,.33f);azul=oro;E0=es[0];P=&PP[E0.p];prep(E0);mundo=6;escena(E0,0,-1);for(int s=0;s<4;s++)escena(E0,1,s);float t0=ac>3?atof(av[3]):.4f,t1=ac>4?atof(av[4]):tfin-.05f;
  printf("canicas: %d (melodía",vz_n+1);for(int k=0;k<vz_n;k++)printf(", %s de %d notas",vz[k].bajo?"bajo":"acompañamiento",vz[k].n);printf(")\n");
  printf("GOLPES");for(int k=0;k<vz_n;k++)for(int i=0;i<vz[k].n;i++)if(vz[k].T[i]<tfin-.05f)printf(" %.3f",vz[k].T[i]);printf("\n"); // los segundos en que golpean las otras canicas
  for(int k=0;k<vz_n;k++){Voz*z=&vz[k];int n=0,ok=0;float mx=0;for(int i=0;i<z->n;i++)if(z->T[i]>=t0&&z->T[i]<t1){n++;float y=z->p[i].y,a=vz_pos(z,z->T[i]-.002f).y,b=vz_pos(z,z->T[i]).y,c=vz_pos(z,z->T[i]+.002f).y;ok+=(!i||a>y)&&fabsf(b-y)<.004f&&c<y;}
    for(float t=t0;t<t1;t+=1/960.f){V d=sub(add(vz_pos(z,t+2/960.f),vz_pos(z,t)),mul(vz_pos(z,t+1/960.f),2));mx=fmaxf(mx,sqrtf(dot(d,d))*960);}printf("  voz %d: %d golpes, %d justo en su nota, tirón máx %.1f\n",k+1,n,ok,mx);if(mx>30)salta++;}
  float dm[8][8];for(int i=0;i<64;i++)dm[i/8][i%8]=9;int fuera[8]={0},tot=0,tapa[8]={0},toca[8]={0};float X0[8],X1[8],Y0[8],Y1[8];for(int k=0;k<8;k++){X0[k]=Y0[k]=9;X1[k]=Y1[k]=-9;}
  for(float t=t0;t<t1;t+=1/30.f){escena(E0,t,-1);V C=cam,G=tgt;float fv=fov;escena(E0,t,-1);int n=vz_n+1;V p[8];p[0]=YO(t);for(int k=1;k<n;k++)p[k]=vz_centro(k-1,t);tot++;
    V fw=norm(sub(G,C)),rt=norm(v(-fw.z,0,fw.x)),up=crs(rt,fw);float foc=1.05f/tanf(fv*PI/360*1.02f);
    for(int k=0;k<n;k++){float r=k?vz[k-1].r:RY;V q=sub(p[k],C);float z=dot(q,fw),X=dot(q,rt)/z*foc,Y=dot(q,up)/z*foc,R=r/z*foc;X0[k]=fminf(X0[k],X-R);X1[k]=fmaxf(X1[k],X+R);Y0[k]=fminf(Y0[k],Y-R);Y1[k]=fmaxf(Y1[k],Y+R);if((!k||t>vz[k-1].T[0]-.1f)&&t<tfin-.6f&&(fabsf(X)+R>.5906f||fabsf(Y)+R>1.05f)){if(!fuera[k])printf("  canica %d toca el borde desde t=%.2f (x %.2f y %.2f r %.2f)\n",k,t,X,Y,R);fuera[k]++;}
      for(int j=0;j<k;j++){V d=sub(p[k],p[j]);float ai=sqrtf(dot(d,d))-r-(j?vz[j-1].r:RY);if(ai<0)nch++;if(ai<.05f*ESC)printf("  choque %d-%d t=%.2f aire %.2f alturas %.2f %.2f\n",k,j,t,ai,p[k].y,p[j].y);dm[k][j]=fminf(dm[k][j],ai);}
      float peor=0;int cual=0;for(int i=0;i<N;i++){Box*b=&B[i];V d=sub(p[k],b->c);float a[3]={fabsf(dot(d,b->x))-b->h.x,fabsf(dot(d,b->y))-b->h.y,fabsf(dot(d,b->z))-b->h.z};float m=fmaxf(b->h.x,fmaxf(b->h.y,b->h.z));if(m>2.6f)continue;float s=0;for(int q=0;q<3;q++)s+=a[q]>0?a[q]*a[q]:0;float pen=r-sqrtf(s);if(m<.10f||(b->h.x==b->h.y&&b->h.y==b->h.z))continue;if(pen>.16f*ESC&&pen>peor){peor=pen;cual=i;}}
      if(peor>0){if(toca[k]%12==0)printf("  canica %d atraviesa una pieza en t=%.2f (%.2f) medidas %.2f %.2f %.2f a %.2f de alto | x %.2f z %.2f, canica %.2f %.2f %.2f\n",k,t,peor,B[cual].h.x,B[cual].h.y,B[cual].h.z,B[cual].c.y,B[cual].c.x,B[cual].c.z,p[k].x,p[k].y,p[k].z);toca[k]++;}
      for(int s=0;s<12;s++){float a=s*PI/6;V o=add(p[k],add(mul(rt,.6f*r*cosf(a)),mul(up,.6f*r*sinf(a)))),d=sub(o,C);for(int i=0;i<N;i++){Box*b=&B[i];V e=sub(C,b->c);float lo_=0,hi_=.93f;V ax[3]={b->x,b->y,b->z};float h[3]={b->h.x,b->h.y,b->h.z};for(int q=0;q<3&&lo_<hi_;q++){float u=dot(d,ax[q]),w=dot(e,ax[q]);if(fabsf(u)<1e-6f){if(fabsf(w)>h[q])hi_=-1;continue;}float a1=(-h[q]-w)/u,a2=(h[q]-w)/u;lo_=fmaxf(lo_,fminf(a1,a2));hi_=fminf(hi_,fmaxf(a1,a2));}if(lo_<hi_){tapa[k]++;break;}}}}}
  for(int k=0;k<=vz_n;k++){printf("  canica %d: x %.2f a %.2f (límite .59), y %.2f a %.2f (límite 1.05); en el borde %d de %d; tapada %.0f%%; atraviesa %d;",k,X0[k],X1[k],Y0[k],Y1[k],fuera[k],tot,tapa[k]*100.f/12/tot,toca[k]);for(int j=0;j<k;j++)printf(" aire con la %d: %.2f",j,dm[k][j]);printf("\n");}
  int mal=0;static const char*q[3]={"la principal","la del acompañamiento","la del bajo"};for(int k=0;k<=vz_n;k++){const char*w=!k?q[0]:vz[k-1].bajo?q[2]:q[1];float a=fuera[k]*100.f/tot,b=tapa[k]*100.f/12/tot,c=toca[k]*100.f/tot;
    if(a>1){mal++;printf("FALLA: %s sale de cuadro el %.0f%% del tiempo\n",w,a);}if(b>12){mal++;printf("FALLA: algo tapa %s el %.0f%% del tiempo\n",w,b);}if(c>4){mal++;printf("FALLA: %s atraviesa piezas el %.0f%% del tiempo: quítalas de su fila o cambia la fila con voz_lado o voz_sitio\n",w,c);}}
  if(salta){mal++;printf("FALLA: una de las otras canicas da un salto de golpe\n");}if(nch>5){mal++;printf("FALLA: las canicas chocan en %d momentos\n",nch);}printf(mal?"CANICAS: hay que corregir\n":"CANICAS: APROBADAS, %d\n",vz_n+1);return 0;}