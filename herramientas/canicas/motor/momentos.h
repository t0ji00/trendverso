// Momentos: qué notas altas y qué tramos llevan animación. Todo sale de la partitura; vale para cualquier canción y mundo.
//  - Gran salto (mo_g): las notas más agudas. La pieza sale disparada como un pistón, la canica vuela y pasa por un aro que sube del suelo. Las notas que quedan debajo las toca la canica del acompañamiento.
//  - Ola (mo_o): al caer de un gran salto, y en otras notas altas, las piezas del camino suben y bajan en onda.
//  - Tramo (mo_r): donde la melodía corre, cada pieza da una voltereta detrás de la canica y la cámara gira.
#define MO_MAX 24
static int mo_gi[MO_MAX],mo_gj[MO_MAX],mo_ng,mo_no,mo_nr,mo_gs[MN];static float mo_ot[MO_MAX*3],mo_oa[MO_MAX*3],mo_ra[MO_MAX],mo_rb[MO_MAX];static int mo_on[MO_MAX*3];
static void mo_elige(const float*ref){ // ml_toca ya está; aquí se escogen los momentos y se dejan libres las notas que van debajo del vuelo
  static float w[MN],al[MN],pu[MN];static int de[MN];int n=0;for(int i=0;i<M;i++)if(ml_toca[i])w[n++]=nm[Mi[i]];float g=ml_pct(w,n,.05f),h=ml_pct(w,n,.95f);if(h-g<5)return;
  for(int i=0;i<M;i++)al[i]=(nm[Mi[i]]-g)/(h-g);
  for(int i=0;i<M;i++){pu[i]=-1;if(!ml_toca[i]||al[i]<.72f||mt[i]<2||mt[i]>tfin-4)continue;int alta=1;for(int j=0;j<M;j++)if(ml_toca[j]&&fabsf(mt[j]-mt[i])<1.6f&&nm[Mi[j]]>nm[Mi[i]])alta=0;if(!alta)continue;
    int k=-1;float mejor=-1;for(int j=i+1;j<M&&mt[j]-mt[i]<1.12f;j++)if(mt[j]-mt[i]>.78f&&etapa(mt[j])==etapa(mt[i])){float s=ml_f(j)/ref[j]+(ml_toca[j]?.3f:0);if(s>mejor){mejor=s;k=j;}}if(k<0)continue;
    de[i]=k;pu[i]=al[i]+.25f*fminf(ml_f(i)/ref[i],1.6f);}
  int tope=(int)(tfin/7+.5f);if(tope>MO_MAX)tope=MO_MAX;while(mo_ng<tope){int b=-1;for(int i=0;i<M;i++)if(pu[i]>0&&(b<0||pu[i]>pu[b]))b=i;if(b<0)break;mo_gi[mo_ng]=b;mo_gj[mo_ng++]=de[b];for(int i=0;i<M;i++)if(fabsf(mt[i]-mt[b])<3.4f)pu[i]=-1;}
  for(int a=1;a<mo_ng;a++)for(int b=a;b>0&&mo_gi[b]<mo_gi[b-1];b--){int q=mo_gi[b];mo_gi[b]=mo_gi[b-1];mo_gi[b-1]=q;q=mo_gj[b];mo_gj[b]=mo_gj[b-1];mo_gj[b-1]=q;}
  for(int k=0;k<mo_ng;k++){for(int j=mo_gi[k]+1;j<mo_gj[k];j++)ml_toca[j]=0;ml_toca[mo_gj[k]]=1;mo_gs[mo_gi[k]]=k+1;mo_on[mo_no]=mo_gj[k];mo_ot[mo_no]=mt[mo_gj[k]];mo_oa[mo_no++]=1;}
  for(int i=0;i<M&&mo_no<MO_MAX*3;i++)if(ml_toca[i]&&al[i]>=.70f&&mt[i]>1.5f&&mt[i]<tfin-2){int va=1;for(int j=0;j<M;j++)if(ml_toca[j]&&fabsf(mt[j]-mt[i])<1&&nm[Mi[j]]>nm[Mi[i]])va=0;for(int k=0;k<mo_ng;k++)if(mt[i]>mt[mo_gi[k]]-1.7f&&mt[i]<mt[mo_gj[k]]+1.7f)va=0;for(int k=0;k<mo_no;k++)if(fabsf(mo_ot[k]-mt[i])<2.2f)va=0;if(va){mo_on[mo_no]=i;mo_ot[mo_no]=mt[i];mo_oa[mo_no++]=.7f;}}
  for(;mo_nr<MO_MAX;){float A=0,Z=0;int mejor=6;for(int i=0;i<M;i++)if(ml_toca[i]&&mt[i]>3){float a=mt[i],z=a;int c=0;for(int j=i;j<M&&mt[j]<a+4.2f&&mt[j]<tfin-3.5f;j++){if(!ml_toca[j])continue;if(mo_gs[j]||etapa(mt[j])!=etapa(a))break;z=mt[j];c++;}
      if(z-a<2||c<2.0f*(z-a))continue;int va=1;for(int k=0;k<mo_nr;k++)if(a<mo_rb[k]+5&&z>mo_ra[k]-5)va=0;for(int k=0;k<mo_ng;k++)if(a<mt[mo_gj[k]]&&z>mt[mo_gi[k]])va=0;if(va&&c>mejor){mejor=c;A=a;Z=z;}}if(Z<=A)break;mo_ra[mo_nr]=A;mo_rb[mo_nr++]=Z;}}
static float mo_H(int i,float H,float tope){return mo_gs[i]?1.55f*tope:H;}
static float mo_alta(float t){float s=0;for(int k=0;k<mo_ng;k++){float d=t-mt[mo_gi[k]];if(d>0)s=fmaxf(s,expf(-1.6f*d));}return s;} // 0..1: para que el mundo reaccione a la nota alta
static float mo_desde(float t){float s=99;for(int k=0;k<mo_ng;k++){float d=t-mt[mo_gi[k]];if(d>0&&d<s)s=d;}return s;}               // segundos desde la última nota alta
