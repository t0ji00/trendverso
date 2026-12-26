#include <math.h>
/* zbuffer orto: v[n][3] px, nm[n][3], uv attr a[n] */
void ras(int W,int H,int nt,const int*t,const float*v,const float*nm,const int*pid,float*z,float*N,int*P){
 for(int i=0;i<nt;i++){const float*a=v+3*t[3*i],*b=v+3*t[3*i+1],*c=v+3*t[3*i+2];
  float d=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);if(fabsf(d)<1e-9)continue;
  int x0=floorf(fminf(a[0],fminf(b[0],c[0]))),x1=ceilf(fmaxf(a[0],fmaxf(b[0],c[0]))),y0=floorf(fminf(a[1],fminf(b[1],c[1]))),y1=ceilf(fmaxf(a[1],fmaxf(b[1],c[1])));
  if(x0<0)x0=0;if(y0<0)y0=0;if(x1>=W)x1=W-1;if(y1>=H)y1=H-1;
  for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){
   float w1=((x-a[0])*(c[1]-a[1])-(y-a[1])*(c[0]-a[0]))/d,w2=((b[0]-a[0])*(y-a[1])-(b[1]-a[1])*(x-a[0]))/d,w0=1-w1-w2;
   if(w0<-1e-4||w1<-1e-4||w2<-1e-4)continue;float zz=w0*a[2]+w1*b[2]+w2*c[2];int k=y*W+x;
   if(zz>z[k]){z[k]=zz;P[k]=pid[i];for(int j=0;j<3;j++)N[3*k+j]=w0*nm[3*t[3*i]+j]+w1*nm[3*t[3*i+1]+j]+w2*nm[3*t[3*i+2]+j];}}}}
