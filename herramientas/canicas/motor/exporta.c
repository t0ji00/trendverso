// Saca de cada cuadro lo mismo que dibuja el motor actual (piezas, canicas, cámara y luz) para que lo dibuje Three.js.
// Incluye sat.c tal como está: mismo mundo, mismo recorrido y mismos tiempos.  exporta partitura.txt f0 f1 fps semilla carpeta
static float datos[32]; // lo que el mundo quiera pasarle a su mundo.glsl: ahí se lee con D(i)
#define main main_motor
#include "sat.c"
#undef main
static void cuat(V x,V y,V z,float*q){float m00=x.x,m10=x.y,m20=x.z,m01=y.x,m11=y.y,m21=y.z,m02=z.x,m12=z.y,m22=z.z,t=m00+m11+m22,s;
  if(t>0){s=sqrtf(t+1)*2;q[3]=.25f*s;q[0]=(m21-m12)/s;q[1]=(m02-m20)/s;q[2]=(m10-m01)/s;}
  else if(m00>m11&&m00>m22){s=sqrtf(1+m00-m11-m22)*2;q[3]=(m21-m12)/s;q[0]=.25f*s;q[1]=(m01+m10)/s;q[2]=(m02+m20)/s;}
  else if(m11>m22){s=sqrtf(1+m11-m00-m22)*2;q[3]=(m02-m20)/s;q[0]=(m01+m10)/s;q[1]=.25f*s;q[2]=(m12+m21)/s;}
  else{s=sqrtf(1+m22-m00-m11)*2;q[3]=(m10-m01)/s;q[0]=(m02+m20)/s;q[1]=(m12+m21)/s;q[2]=.25f*s;}}
int main(int ac,char**av){if(ac<7)return 2;FILE*f=fopen(av[1],"r");if(!f)return 3;char ln[256];while(fgets(ln,256,f)){float a,b,c;int k,p,m;
    if(ln[0]=='E'&&sscanf(ln+1,"%d %f %f %d",&k,&a,&b,&p)==4)es[ne++]=(Esc){k,p%7,a,b};
    else if(ln[0]=='N'&&sscanf(ln+1,"%f %d %f %d",&a,&m,&c,&k)==4){nt[nn]=a;nm[nn]=m;nve[nn]=c;nv[nn++]=k;if(k<=1){if(m<lo)lo=m;if(m>hi)hi=m;}}
    else if(ln[0]=='S'&&nE<32&&sscanf(ln+1,"%f",&a)==1)et[nE++]=a;else if(ln[0]=='F')sscanf(ln+1,"%f",&tfin);}
  fclose(f);un_mundo=1;et[nE]=es[ne-1].b;int f0=atoi(av[2]),f1=atoi(av[3]);float fps=atof(av[4]);seed=atoi(av[5]);oro=v(1,.74f,.33f);azul=v(.30f,.50f,.95f);
  Esc e=es[0];P=&PP[e.p];cT=hexc(P->a);cB=hexc(P->b);aL=hexc(P->l);aH=hexc(P->h);sc=hexc(P->s);prep(e);mundo=6;escena(e,e.a,-1);
  {V w=sub(tgt,cam);float a=atan2f(-w.z,-w.x);V l0=v(.42f,.80f,.36f);solx=l0.x*cosf(a)-l0.z*sinf(a);solz=l0.x*sinf(a)+l0.z*cosf(a);}
#ifdef SUAVE
  rb_prepara();rb_giros(e9_TF()+3);
#endif
  for(int fr=f0;fr<f1;fr++){float t=fr/fps;escena(e,t,-1);for(int s=0;s<4;s++)escena(e,t+(s-1.5f)*.0022f,s);
    int na=NA<0?N:NA;V l=norm(v(solx,soly,solz));char r[1024];snprintf(r,1024,"%s/%06d.bin",av[6],fr);f=fopen(r,"wb");if(!f)return 4;
    // cabecera: 112 números
    float c[112]={N,na,nb,t,cam.x,cam.y,cam.z,tgt.x,tgt.y,tgt.z,fov,l.x,l.y,l.z,bruma0,bruma1,sr0,sr1,nie0,nie1,niey,nieu0,nieu1,sy,suelo,seed,nE,fminf(tfin,et[nE])};
    for(int i=0;i<Q;i++)if(t>=qt[i])c[28]=gl(t-qt[i],2.6f);if(t>c[27])c[28]=fmaxf(c[28],.5f+.5f*sinf((t-c[27])*5.236f));
    c[29]=P->noche;
    for(int k=0;k<3;k++)c[30+k]=((float*)&bp[1][0])[k]*.5f+((float*)&bp[2][0])[k]*.5f;for(int k=0;k<=nE&&k<10;k++)c[46+k]=et[k];
#ifdef MUNDO9
    escena(e,t,-1);datos[0]=e9_vista;datos[1]=e9_nac(5,0);for(int k=0;k<9;k++)datos[2+k]=e9_sec[k];
#endif
    memcpy(c+80,datos,sizeof datos);
    {V z[4]={cT,cB,aL,aH};for(int k=0;k<4;k++){c[56+3*k]=z[k].x;c[57+3*k]=z[k].y;c[58+3*k]=z[k].z;}}
    {int i=0;while(i<M&&mt[i]<=t)i++;c[68]=i?t-mt[i-1]:9;c[69]=i;} // segundos desde la última nota y cuántas van
#ifdef SUAVE
    rb_giro(t,c+70); // giro de la canica (cuaternión) y velocidad de giro
#endif
    for(int s=0;s<4;s++)escena(e,t+(s-1.5f)*.0022f,s);
    fwrite(c,4,112,f);
    for(int i=0;i<nb;i++){float q[16]={br[i],bcol[i].x,bcol[i].y,bcol[i].z};for(int s=0;s<4;s++){q[4+3*s]=bp[s][i].x;q[5+3*s]=bp[s][i].y;q[6+3*s]=bp[s][i].z;}fwrite(q,4,16,f);}
    for(int i=0;i<N;i++){Box*b=&B[i];V z=b->z;if(dot(crs(b->x,b->y),z)<0)z=mul(z,-1);float q[16]={b->c.x,b->c.y,b->c.z,b->g,0,0,0,0,b->h.x,b->h.y,b->h.z,b->gl,b->col.x,b->col.y,b->col.z,i>=na};cuat(b->x,b->y,z,q+4);fwrite(q,4,16,f);}
    fclose(f);}
  return 0;}
