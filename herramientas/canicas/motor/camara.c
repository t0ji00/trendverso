// Mide el giro de la cámara.  camara partitura.txt > c.txt ; python3 camara.py c.txt
#define main main_motor
#include "sat.c"
#undef main
int main(int ac,char**av){FILE*f=fopen(av[1],"r");char ln[256];while(fgets(ln,256,f)){float a,b,c;int k,p,m;
 if(ln[0]=='E'&&sscanf(ln+1,"%d %f %f %d",&k,&a,&b,&p)==4)es[ne++]=(Esc){k,p%7,a,b};
 else if(ln[0]=='N'&&sscanf(ln+1,"%f %d %f %d",&a,&m,&c,&k)==4){nt[nn]=a;nm[nn]=m;nve[nn]=c;nv[nn++]=k;}
 else if(ln[0]=='S'&&sscanf(ln+1,"%f",&a)==1)et[nE++]=a;else if(ln[0]=='F')sscanf(ln+1,"%f",&tfin);}
 un_mundo=1;et[nE]=es[ne-1].b;seed=12151429%9973;P=&PP[3];oro=v(1,.7,.3);prep(es[0]);mundo=6;escena(es[0],0,-1);
 for(float t=0;t<tfin+4.5f;t+=.05f){escena(es[0],t,-1);V d=norm(sub(tgt,cam));printf("%.2f %.3f %.3f %.4f %.4f %.4f\n",t,atan2f(d.z,d.x)*180/PI,asinf(d.y)*180/PI,cam.x,cam.y,cam.z);}}
