using System;
class Studio {
struct V {
 public double x,y,z;
 public V(double a,double b,double c){x=a;y=b;z=c;}
 public static V operator+(V a,V b){return new V(a.x+b.x,a.y+b.y,a.z+b.z);}
 public static V operator-(V a,V b){return new V(a.x-b.x,a.y-b.y,a.z-b.z);}
 public static V operator*(V a,double f){return new V(a.x*f,a.y*f,a.z*f);}
 public V mul(V b){return new V(x*b.x,y*b.y,z*b.z);}
 public double dot(V b){return x*b.x+y*b.y+z*b.z;}
 public V cross(V b){return new V(y*b.z-z*b.y,z*b.x-x*b.z,x*b.y-y*b.x);}
 public V unit(){return this*(1/Math.Sqrt(dot(this)));}
}
struct Pose {
 public V o,x,y,z;
 public Pose(V a,V b,V c,V d){o=a;x=b;y=c;z=d;}
 public static Pose identity=new Pose(new V(),new V(1,0,0),new V(0,1,0),new V(0,0,1));
 public V at(V a){return o+x*a.x+y*a.y+z*a.z;}
 public Pose move(V p){return new Pose(at(p),x,y,z);}
 public Pose rx(double a){return new Pose(o,x,y*Math.Cos(a)+z*Math.Sin(a),z*Math.Cos(a)-y*Math.Sin(a));}
 public Pose rz(double a){return new Pose(o,x*Math.Cos(a)+y*Math.Sin(a),y*Math.Cos(a)-x*Math.Sin(a),z);}
 public Pose ry(double a){return new Pose(o,x*Math.Cos(a)-z*Math.Sin(a),y,z*Math.Cos(a)+x*Math.Sin(a));}
}
static System.IO.Stream stream=Console.OpenStandardOutput();
static V rgb(int c){return new V((double)(c>>16),(double)(c>>8&255),(double)(c&255));}
static double sat(double a){return Math.Min(1.0,Math.Max(0.0,a));}
static double smooth(double a){a=sat(a);return a*a*(3-2*a);}
static int W,H;static double T,F,glow,light;static V eye,R,U,D;static bool reflected;
static double[] depth; static V[] pixels,glass;
static byte[] output;
static V project(V p){
 if(reflected)p.z=-p.z;
 V a=p-eye;double q=1/a.dot(D);
 return new V(W*.5+F*q*a.dot(R),H*.5-F*q*a.dot(U),q);
}
static void tri(V a,V b,V c,V col,int mode){
 double det=(b.x-a.x)*(c.y-a.y)-(b.y-a.y)*(c.x-a.x);
 if(Math.Abs(det)<.001)return;
 int l=Math.Max(0,(int)(Math.Min(a.x,Math.Min(b.x,c.x)))),r=Math.Min(W-1,(int)(Math.Max(a.x,Math.Max(b.x,c.x))));
 int t=Math.Max(0,(int)(Math.Min(a.y,Math.Min(b.y,c.y)))),bot=Math.Min(H-1,(int)(Math.Max(a.y,Math.Max(b.y,c.y))));
 for(int y=t;y<=bot;y++)for(int x=l;x<=r;x++){
 double u=((x+.5-a.x)*(c.y-a.y)-(y+.5-a.y)*(c.x-a.x))/det;
 double v=((y+.5-a.y)*(b.x-a.x)-(x+.5-a.x)*(b.y-a.y))/det;
 if(u<-.00001||v<-.00001||u+v>1.00001)continue;
 double q=a.z+u*(b.z-a.z)+v*(c.z-a.z);int i=y*W+x;
 if(q>depth[i]){depth[i]=q;pixels[i]=mode==2?glass[i]*.91+new V(6,10,19):col;}
 }
}
static void face(V a,V b,V c,V d,V color,int m){
 V[] p={a,b,c,d},clipped=new V[6];int n=0;
 Func<V,double> nearZ=delegate(V v){if(reflected)v.z=-v.z;return (v-eye).dot(D)-.045;};
 for(int i=0;i<4;i++){
 V A=p[i],B=p[(i+1)%4];double f=nearZ(A),g=nearZ(B);
 if(f>=0)clipped[n++]=project(A);
 if((f>=0)!=(g>=0))clipped[n++]=project(A+(B-A)*(f/(f-g)));
 }
 for(int i=2;i<n;i++)tri(clipped[0],clipped[i-1],clipped[i],color,m);
}
static void box(Pose s,V p,V size,int color,int mode=0){
 V O=s.at(p);V[] h={s.x*(size.x*.5),s.y*(size.y*.5),s.z*(size.z*.5)},axis={s.x,s.y,s.z};
 V cam=eye;if(reflected)cam.z=-cam.z;
 for(int k=0;k<3;k++){
 double side=(cam-O).dot(axis[k])>=0?1:-1;
 V A=O+h[k]*side,B=h[(k+1)%3],C=h[(k+2)%3],N=axis[k]*side;
 if((cam-A).dot(N)<0)continue;
 double moon=Math.Max(0.0,N.dot(new V(.66,.63,.4))),warm=Math.Max(0.0,N.dot(new V(-.68,.36,-.63)));
 V L=new V(.39,.43,.60)+new V(.48,.62,.78)*moon+new V(.81,.59,.36)*warm;
 V col=rgb(color).mul(L)*light;
 if(mode==1)col=rgb(color);
 if(reflected&&mode==0)col=col+new V(35,3,58)*(glow/(1+6*(A.x*A.x+(A.y-1.55)*(A.y-1.55))));
 face(A-B-C,A+B-C,A+B+C,A-B+C,col,mode);
 }
}
static Pose world=Pose.identity;
static void b(double x,double y,double z,double w,double h,double d,int c,int m=0){box(world,new V(x,y,z),new V(w,h,d),c,m);}
static void room(){
 
 b(0,-.09,3,8,.16,7,0x100f21);
 for(int j=0;j<25;j++)for(int k=-2;k<=2;k++)b(k*1.7+.45*(j%2),-.022,.14+j*.28,1.696,.04,.276,0x564055+((j*13+k+4)%5)*0x030303);
 b(0,3.55,3,8,.1,7,0x27243e);
 b(0,1.7,6.25,8,3.6,.1,0x464767);
 for(int s=-1;s<=1;s+=2){
 b(3.6*s,1.7,3,.1,3.6,7,0x363859);
 b(2.38*s,1.7,-.09,2.24,3.6,.15,0x454361);
 b(2.4*s,.13,.02,2.3,.24,.1,0x201c34);
 for(int j=0;j<6;j++)b(s*(1.44+j*.36),1.8,.006,.018,3.5,.03,0x35304d);
 }
 b(0,3.2,-.1,2.6,.85,.16,0x413959);
 if(!reflected){
 b(0,1.42,-.01,2.54,2.79,.02,0,2);
 for(int s=-1;s<=1;s+=2){
 b(1.28*s,1.42,.03,.16,2.94,.17,0x362337);
 b(1.26*s,1.42,.13,.065,2.94,.055,0xce9663);
 b(1.194*s,1.42,.121,.014,2.74,.02,0xffd699,1);
 b(0,1.42+s*1.39,.05,2.68,.14,.19,0x543648);
 b(0,1.42+s*1.39,.16,2.64,.042,.025,0xe4ac77);
 }}
 // bed, blanket, headboard and pillows
 b(-2.37,.32,3.76,1.88,.52,3.45,0x302640);
 b(-2.37,.65,3.76,1.85,.25,3.43,0xbfc3e6);
 b(-2.37,.78,3.24,1.91,.17,2.4,0x41689d);
 b(-2.37,1,5.47,1.99,1.7,.15,0x563c52);
 for(int s=-1;s<=1;s+=2)b(-2.37+.44*s,.86,4.96,.8,.2,.55,0xe7efff);
 for(int i=0;i<5;i++)b(-2.37,.875,2.25+i*.082,1.91,.02,.035,0x6f99c2);
 // amber lamp and cabinet on left
 b(-1.94,.4,.55,.94,.8,.78,0x573445);
 for(int i=0;i<3;i++){b(-1.94,.16+.24*i,.96,.86,.21,.06,0x97634e);b(-1.94,.16+.24*i,1,.16,.04,.05,0xd79758);}
 b(-1.92,1.05,.51,.06,.5,.06,0xe59e50);b(-1.92,1.36,.51,.52,.37,.52,0xffb568,1);
 // moonlit window and distant city
 for(int back=0;back<2;back++){
 double x=back!=0?1.35:2.35,z=back!=0?6.11:.095,sg=back!=0?-1:1;
 b(x,1.98,z,1.86,2.14,.09,0x15152b);
 for(int i=0;i<20;i++)b(x,1.08+.094*i,z+sg*.06,1.68,.095,.02,0x4e81c2-i*0x030404,1);
 for(int i=0;i<14;i++){double h=.18+((i*7)%9)*.054;
 b(x-.77+i*.118,1.04+h/2,z+sg*.08,.12,h,.015,0x182144,1);
 for(int j=0;j<3;j++)if((i+j)%3!=0)b(x-.77+i*.118,1.01+h-.05*j,z+sg*.10,.022,.021,.01,0xffcd89,1);}
 for(int i=-1;i<=1;i++)b(x+.78*i,1.96,z+sg*.13,.048,1.99,.07,0x211932);
 b(x,1.96,z+sg*.13,1.7,.045,.07,0x221936);
 b(x,.96,z+sg*.13,1.93,.09,.4,0x584866);
 }
 b(2.34,.83,.62,1.85,.11,.81,0x85544c);
 for(int s=-1;s<=1;s+=2)b(2.34+.78*s,.39,.62,.1,.8,.68,0x302535);
 b(2.16,.48,1.38,.64,.14,.6,0x603a49);b(2.16,.89,1.65,.64,.86,.09,0x583646);
 for(int s=-1;s<=1;s+=2)for(int j=-1;j<=1;j+=2)b(2.16+.24*s,.22,1.38+.21*j,.07,.45,.07,0x241c33);
 b(0,.005,2.48,2.51,.01,3.75,0x302944);b(0,.012,2.48,2.38,.008,3.61,0x725365);b(0,.02,2.48,2.32,.01,3.55,0x413956);
}
// Standalone offline renderer. Build with g++ -O3 -std=c++17 kai.cpp -o kai
static V[] sparks=new V[2];
static double beat(double a,double b){return smooth((T-a)/(b-a));}
static void kai(){
 double panic=reflected?0:beat(7.1,7.52),evil=reflected?beat(4,5):0;
 double walk=1-beat(2.45,3),step=reflected?0:beat(8.12,8.85);
 double z=1.22+1.98*Math.Max(0.0,1-T/3)+step*.45;
 double swing=walk*Math.Sin(T*6.28318),raise=reflected?beat(4.96,6.18):0;
 double bob=.014*Math.Abs(swing)+.009*Math.Sin(T*3)-panic*.04;
 Pose root=world.move(new V(0,.04+bob,z));
 for(int i=0;i<5;i++)box(world,new V(0,.026+.0006*i,z),new V(1.06-.09*i,.001,.54-.06*i),0x37304e-i*0x050408);
 Pose body=root.move(new V(0,.68,0)).rx(.115*panic).ry(swing*.08);
 box(body,new V(0,.35,0),new V(.67,.7,.39),0x17294a);
 box(body,new V(0,.54,-.202),new V(.29,.32,.028),0xe0eaff);
 box(body,new V(0,.38,-.225),new V(.085,.48,.036),0xbb2345);
 for(int s=-1;s<=1;s+=2){
 box(body.move(new V(s*.164,.52,-.23)).rz(-s*.4),new V(),new V(.089,.39,.03),0x385387);
 box(body,new V(s*.25,.16,-.21),new V(.11,.033,.025),0xc89651);
 double reach=s<0?raise:0;
 Pose arm=body.move(new V(s*.447,.59,0)).rz(s*(.055-.39*reach+.23*panic)).rx(-s*swing*.38+1.03*reach+.34*panic);
 box(arm,new V(0,-.094,0),new V(.239,.417,.34),0x223960);
 Pose elbow=arm.move(new V(0,-.29,0)).rx(.12+1.62*reach+.65*panic);
 box(elbow,new V(0,-.135,0),new V(.224,.281,.302),0x192e53);
 box(elbow,new V(0,-.284,0),new V(.225,.065,.31),0xe0ecff);
 box(elbow,new V(0,-.411,0),new V(.227,.203,.28),0xf2b078);
 double stride=s*swing*.31+s*.26*Math.Sin(step*3.14159);
 Pose leg=root.move(new V(s*.17,0,0)).move(new V(0,.69,0)).rx(stride-.12*panic);
 box(leg,new V(0,-.15,0),new V(.305,.35,.338),0x2b3960);
 Pose knee=leg.move(new V(0,-.31,0)).rx(-.28*Math.Max(0.0,s*Math.Cos(T*6.283))*walk+.25*panic);
 box(knee,new V(0,-.145,0),new V(.306,.32,.328),0x253052);
 box(knee,new V(0,-.292,-.049),new V(.311,.164,.45),0x101324);
 box(knee,new V(0,-.36,-.049),new V(.318,.049,.46),0xadc5dd);
 }
 Pose head=body.move(new V(0,.718,0)).rz(-.26*(reflected?beat(5.83,6.84):0)).ry(-.10*panic).rx(.1*evil-.09*panic);
 box(head,new V(0,.291,0),new V(.658,.582,.623),0xf7b479);
 box(head,new V(0,.571,.015),new V(.752,.238,.71),0x15142a);
 box(head,new V(0,.374,.256),new V(.716,.448,.191),0x171326);
 for(int j=-3;j<4;j++){
 double h=.15+.038*((j*j+7*j+31)%5+3);
 box(head.move(new V(j*.101,.619,-.29)).rz(.21),new V(0,-h*.32,0),new V(.117,h,.16),j%2!=0?0x251a35:0x161327);
 box(head.move(new V(j*.106,.67,.01)).rz(j*-.07),new V(),new V(.134,.127+.06*Math.Cos(j*2.0),.56),0x221933);
 }
 for(int s=-1;s<=1;s+=2){
 box(head,new V(s*.334,.433,.012),new V(.095,.359,.65),0x21172d);
 box(head,new V(s*.345,.245,0),new V(.091,.129,.122),0xe69769);
 double blink=(Math.Abs(T-2.375)<.07||Math.Abs(T-3.66)<.06)? .02:1.0;
 double h=(.102+.052*panic)*blink;
 box(head,new V(s*.148,.257,-.319),new V(.125,h,.023),0x26152c);
 box(head,new V(s*.148,.268,-.337),new V(.042,h*.73,.018),reflected&&glow>.04?0xffbbff:0x513343,1);
 box(head,new V(s*.148-.018,.28,-.349),new V(.022,.022,.012),0xeefaff,1);
 box(head.move(new V(s*.149,.357+.027*panic,-.33)).rz(s*(.34*evil-.32*panic)),new V(),new V(.158,.034,.03),0x321c2c);
 if(reflected)sparks[(s+1)/2]=project(head.at(new V(s*.148,.264,-.345)));
 }
 double talk=panic*(1-beat(9.04,9.22))*(.47+.45*Math.Sin(24*T));
 for(int i=-4;i<=4;i++)box(head,new V(i*.031,.116-panic*.002*i*i+evil*.0027*i*i,-.321),new V(.033,.023+.043*talk+.019*evil,.017),0x47172a);
}
static void render(int f){
 T=f/24.0;glow=beat(6,6.48)*(.92+.08*Math.Sin(12*T));
 light=(f==171||f==175||f==176)?.42:1;
 double approach=beat(0,3.7),push=beat(3.9,7),back=beat(7.08,8.9),end=beat(9.1,9.8);
 eye=new V(1.55-.24*approach-.58*push+.62*back,1.56+.18*approach-.077*push,5.14-2.4*approach-1.87*push+2.35*back);
 // Keep focus between the real character and the virtual image.
 V focus=new V(-.17+.17*push,1.25+.1*approach+.21*push-.23*back,.86-.86*approach-1.22*push+1.3*back);
 bool reaction=f>=173&&f<220;
 if(reaction){eye=new V(.24,1.61,.09);focus=new V(0,1.54,1.32);}
 if(f>=220){eye=new V(.31,1.64,.48);focus=new V(0,1.62,-1.22);}
 D=(focus-eye).unit();R=D.cross(new V(0,1,0)).unit();U=R.cross(D);
 F=H*(.61+.30*approach+.05*push-.19*back+.24*end);
 if(reaction)F=.60*H;if(f>=220)F=H*(.79+.17*end);
 for(int pass=0;pass<2;pass++){
 reflected=pass==0;Array.Clear(depth,0,depth.Length);Array.Clear(pixels,0,pixels.Length);
 room();kai();if(reflected){V[] tmp=glass;glass=pixels;pixels=tmp;}
 }
 for(int y=0;y<H;y++)for(int x=0;x<W;x++){
 int i=y*W+x;V c=pixels[i];
 double xx=(double)(x)/W-.5,yy=(double)(y)/H-.5;
 foreach(V p in sparks)if(!reaction&&glow>0&&depth[i]<.01+1/(eye.z/-D.z)+.45){
 double dx=(x-p.x)/W,dy=(y-p.y)/W,d=dx*dx+dy*dy;
 if(d<.018)c=c+new V(163,30,255)*(glow*(1/(1+2300*d)+.54/(1+180*dx*dx+57000*dy*dy)));
 }
 c=c*((1-.71*(xx*xx+yy*yy))*(1-beat(9.63,9.96)));
 output[3*i]=(byte)Math.Min(255.0,c.x);output[3*i+1]=(byte)Math.Min(255.0,c.y);output[3*i+2]=(byte)Math.Min(255.0,c.z);
 }
 stream.Write(output,0,output.Length);
}

static void Main(string[] args){
 W=int.Parse(args[0]);H=W*16/9;
 pixels=new V[W*H];glass=new V[W*H];depth=new double[W*H];output=new byte[3*W*H];
 if(args.Length==1)for(int f=0;f<240;f++)render(f);
 else for(int i=1;i<args.Length;i++)render(int.Parse(args[i]));
}
}




