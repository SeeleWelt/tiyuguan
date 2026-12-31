// Offline renderer for camera previews. Bin in screen tiles, composite front to back.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <vector>
#include <thread>
#include <atomic>
using namespace std;
struct V {float x,y,z;float dot(V v)const{return x*v.x+y*v.y+z*v.z;}};
struct Record{V p;float label;_Float16 v[6];uint8_t c[4];};
struct G{float x,y,z,a,b,c;uint32_t i;};
struct Pixel{float r=0,g=0,b=0,alpha=0;};
int main(int argc,char** argv){
 if(argc<4)return 1;
 int w=atoi(argv[1]),h=atoi(argv[2]),n=atoi(argv[3]);
 static_assert(sizeof(Record)==32);vector<Record> src(n);FILE* f=fopen("build/film.bin","rb");if(!f||fread(src.data(),32,n,f)!=n)return 2;fclose(f);
 constexpr int S=48,T=8;int nx=(w+S-1)/S,ny=(h+S-1)/S;
 vector<vector<G>> bins(nx*ny);vector<Pixel> pix(w*h);vector<uint8_t> rgb(w*h*3);
 V target;float yaw,pitch,dist;int frame=0;
 while(scanf("%f%f%f%f%f%f",&target.x,&target.y,&target.z,&yaw,&pitch,&dist)==6){
  yaw*=M_PI/180;pitch*=M_PI/180;float sy=sinf(yaw),cy=cosf(yaw),sp=sinf(pitch),cp=cosf(pitch);
  V right{cy,0,-sy},down{sy*sp,-cp,cy*sp},front{sy*cp,sp,cy*cp};
  float focal=h*1.34f;vector<thread> threads;
  for(auto& list:bins)list.clear();fill(pix.begin(),pix.end(),Pixel{});
  // Separate tile lists per producer avoid locks during projection.
  vector<vector<vector<G>>> local(T,vector<vector<G>>(nx*ny));
  for(int t=0;t<T;t++)threads.emplace_back([&,t]{
   for(int j=t*n/T;j<(t+1)*n/T;j++){
    const auto&r=src[j];if(r.c[3]<8)continue;
    V q{r.p.x-target.x,r.p.y-target.y,r.p.z-target.z};float z=dist-front.dot(q);if(z<3)continue;
    float k=focal/z,x=right.dot(q)*k,y=down.dot(q)*k;
    if(abs(x)>w*.5f+24||abs(y)>h*.5f+24)continue;
    float a=.31f,b=0,c=.31f;
    for(int m:{0,3}){V v{float(r.v[m]),float(r.v[m+1]),float(r.v[m+2])};float dz=front.dot(v)/focal;float l=(right.dot(v)+x*dz)*k,d=(down.dot(v)+y*dz)*k;a+=l*l;b+=l*d;c+=d*d;}
    x+=w*.5f;y+=h*.5f;float rx=min(65.f,2.85f*sqrtf(a)),ry=min(65.f,2.85f*sqrtf(c)),det=a*c-b*b;
    G g{x,y,z,c/det,-b/det,a/det,(uint32_t)j};
    for(int row=max(0,int(y-ry)/S);row<=min(ny-1,int(y+ry)/S);row++)for(int col=max(0,int(x-rx)/S);col<=min(nx-1,int(x+rx)/S);col++)local[t][row*nx+col].push_back(g);
   }
  });
  for(auto& t:threads)t.join();threads.clear();atomic<int> jobs{0};
  for(int t=0;t<T;t++)threads.emplace_back([&]{for(;;){int i=jobs++;if(i>=nx*ny)break;
   int x0=i%nx*S,y0=i/nx*S,x1=min(w,x0+S),y1=min(h,y0+S);auto& list=bins[i];
   for(auto& l:local)list.insert(list.end(),l[i].begin(),l[i].end());
   sort(list.begin(),list.end(),[](G a,G b){return a.z<b.z;});
   for(const auto& g:list){auto color=src[g.i].c;float det=g.a*g.c-g.b*g.b;
    float rx=min(65.f,2.85f*sqrtf(g.c/det)),ry=min(65.f,2.85f*sqrtf(g.a/det));
    for(int y=max(y0,int(g.y-ry));y<min(y1,int(g.y+ry)+1);y++)for(int x=max(x0,int(g.x-rx));x<min(x1,int(g.x+rx)+1);x++){
     Pixel& p=pix[y*w+x];if(p.alpha>.996f)continue;
     float u=x+.5f-g.x,v=y+.5f-g.y,r2=g.a*u*u+2*g.b*u*v+g.c*v*v;if(r2>8.f)continue;
     float a=(1-p.alpha)*(color[3]/255.f)*expf(-.5f*r2);p.r+=a*color[0];p.g+=a*color[1];p.b+=a*color[2];p.alpha+=a;
    }
   }
   for(int y=y0;y<y1;y++)for(int x=x0;x<x1;x++){
    int ix=y*w+x;auto p=pix[ix];float back=1-p.alpha,sky=1.f-float(y)/h;
    float gain=1.045f/max(.48f,p.alpha);float mix=min(1.f,p.alpha/.48f);
    for(int j=0;j<3;j++)rgb[ix*3+j]=clamp((j==0?p.r:j==1?p.g:p.b)*gain+(1.f-mix)*(14+j*4+sky*14),0.f,255.f);
   }
  }});
  for(auto& t:threads)t.join();fwrite(rgb.data(),1,rgb.size(),stdout);fprintf(stderr,"%d\n",++frame);
 }
}
