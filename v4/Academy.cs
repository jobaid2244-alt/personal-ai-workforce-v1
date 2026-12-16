// Compile alongside the shared rig as a partial Studio class.
using System; partial class Studio {
static int shot,accent;
static double local,power;
// One digit per frame comes from the private mix during export.
static readonly string mouth=Environment.GetEnvironmentVariable("ACADEMY_MOUTH");
static double mouthOpening(){
 int frame=(int)Math.Round(T*24);
 if(mouth==null||frame>=mouth.Length)return .47+.45*Math.Sin(24*T);
 return (mouth[frame]-'0')/9.0;
}
static void hall(){
 b(0,-.08,1,12,.15,16,0x414360);
 for(int i=-5;i<=5;i++){
 b(i,0,0,.984,.02,14,i%2==0?0x7887ac:0x8393b3);
 b(0,.011,i,12,.004,.012,0x46496c);
 }
 b(0,2.6,3.18,12,5.2,.15,0x44507a);
 b(0,5.2,0,12,.1,15,0x596080);
 // Inset panels and suspended, illuminated ceiling beams frame the test bay.
 for(int row=0;row<5;row++){
  double z=2.5-1.65*row;
  b(0,5.04,z,9.9,.14,.14,0x243255);
  b(0,4.96,z,3.8,.035,.08,0xffdf99,1);
 }
 for(int s=-1;s<=1;s+=2){
 b(s*2.24,2.42,3.01,.12,4.85,.12,0x273556);
 b(s*2.24,2.42,2.93,.032,4.84,.025,0xeab464,1);
 b(s*3.48,2.74,2.96,1.13,3.5,.05,0x752a4c);
 for(int edge=-1;edge<=1;edge+=2)
  b(s*3.48+.49*edge,2.74,2.91,.032,3.5,.04,0xffc764,1);
 Pose crest=world.move(new V(s*3.48,3.05,2.88)).rz(.7854);
 box(crest,new V(),new V(.56,.56,.04),0xffc764,1);
 box(crest,new V(0,0,-.04),new V(.42,.42,.04),0x34224c);
 box(crest,new V(0,0,-.07),new V(.19,.19,.04),0xffc764,1);
 b(5*s,2.5,0,.16,5,14,0x343964);
 b(2.7*s,2.54,3, .19,5.1,.28,0x252443);
 for(int j=0;j<6;j++){
 double z=1.8-j*1.65;
 b(s*4.89,2.8,z,.07,3.2,1.46,0xc1eaff,1);
 b(s*4.81,2.65,z,.09,.062,1.51,0x516593);
 b(s*4.82,2.75,z,.1,3.3,.055,0x516593);
 b(s*4.79,1.2,z,.28,.08,1.55,0x9db0ca);
 b(s*1.8,5.12,z,.27,.08,1.24,0xfef3ce,1);
 }
 for(int k=0;k<2;k++){
 double x=s*(1.66+1.61*k);
 for(int j=0;j<3;j++){
 double z=-1.32-1.51*j;
 b(x,.77,z,1.52,.12,.73,0xab6844);
 b(x,.58,z,1.42,.29,.59,0x353654);
 b(x,.845,z,.5,.04,.41,0xffeabd);
 for(int p=-1;p<=1;p+=2)b(x+.6*p,.26,z,.07,.55,.52,0x263456);
 student(3+(k+j)%3,x,z-.68,3.14-s*.29,-.18);
 }}
 b(1.48*s,1.37,1.29,.21,2.73,.38,0x202941);
 b(1.48*s,1.37,1.08,.056,2.55,.05,accent,1);
 b(1.48*s,2.72,1.29,.44,.13,.49,0xc2cfea);
 for(int j=0;j<9;j++)b(s*1.72,.36+.218*j,2.89,.16,.11,.07,j/9.0<power?accent:0x202b41,1);
 }
 b(0,3.37,2.83,3.95,1.22,.28,0x121827);
 b(0,3.37,2.664,3.68,1,.065,0x090e24,1);
 for(int s=-1;s<=1;s+=2)b(0,3.37+s*.54,2.633,3.75,.031,.038,accent,1);
 b(0,.09,1.18,2.95,.16,2.06,0x20293c);
 b(0,.18,1.18,2.85,.04,1.97,accent,1);
 b(0,.21,1.18,2.71,.04,1.83,0x354261);
 if(shot==0||shot==3||(T>8.18&&T<9.46)){
 for(int j=-5;j<=5;j++)b(.196*j,3.37,2.59,.105,.15+.34*Math.Abs(Math.Sin(3*T+j*.46)),.04,accent,1);
 }else{
 string digits=shot==1?"720":shot==2?"9800":"0";
 if(shot<5&&T<(shot==1?6.94:shot==2?11.19:17.42))digits=((int)(T*8457)%1000).ToString("D3");
 for(int i=0;i<digits.Length;i++){
 int flags=new int[]{63,6,91,79,102,109,125,7,127,111}[digits[i]-'0'];
 double x=-(i-(digits.Length-1)*.5)*.59;
 for(int j=0;j<7;j++)if((flags&(1<<j))!=0){
 bool h=j==0||j==3||j==6;
 b(x+(h?0:j<3?-.2:.2),3.37+(j==0?.36:j==3?-.36:j==6?0:j==1||j==5?.18:-.18),2.58,h?.38:.065,h?.066:.29,.045,accent,1);
 }}}
}
static void bolt(V a,V z,double width,int color){
 V d=z-a;
 double q=Math.Sqrt(d.x*d.x+d.y*d.y);
 box(world.move((a+z)*.5).rz(-Math.Atan2(d.x,d.y)),new V(),new V(width,q+.017,width),color,1);
}
static void fx(int who,double height){
 if(shot>4||shot==0||shot==3||handoffInProgress())return;
 if(shot!=4||T<17.43){
 double y=.37+1.96*(.5-.5*Math.Cos(local*3.62));
 for(int s=-1;s<=1;s+=2)b(.89*s,y,.85,.81,.025,.082,accent,1);
 }
 if(who==1&&power>0)for(int i=0;i<25;i++){
 double phase=T*2+i*2.399,x=(.63+.48*Math.Sin(i))*Math.Cos(phase),y=.35+(local*1.12+i*.51)%2.25,z=1.13+.62*Math.Sin(phase),r=(.045+.07*Math.Abs(Math.Sin(i*23)))*power;
 if(Math.Abs(x)<.43&&y>1.51)continue;
 b(x,y,z,r,.27*r,.024,0x71ffb2,1);b(x,y,z,r*.27,r,.023,0x84ffdf,1);
 }
 if(who==2&&power>0)for(int s=-1;s<=1;s+=2){
 V a=new V(.76*s,1.38,.69);
 for(int j=0;j<13;j++){
 V c=new V(s*(.83+.033*j+.156*Math.Sin(j*34+s+Math.Floor(T*12)*8)),1.38+(j+1)*.085+.087*Math.Cos(j*42+T*26),.69);
 bolt(a,c,.054*power,0x346fff);a.z-=.038;c.z-=.038;bolt(a,c,.019*power,0xeaffff);c.z+=.038;a=c;
 }}
}
static bool handoffInProgress(){
 return T>=7.40 && T<9.48;
}
static double stepAcross(double start,double end){
 double phase=beat(start,end);
 return .86*Math.Sin(Math.PI*phase);
}
static void lineUp(){
 // Students cross in separate lanes in front of the scanner posts.
 double enter=beat(7.94,9.48);
 if(T<8.94){
  double turn=beat(7.4,7.92);
  student(1,3.44*beat(7.68,8.94),1.13-1.25*beat(7.4,8.06),-1.36*turn,
          .23-.21*beat(7.94,8.26));
 }
 if(T>=7.94){
  student(2,-3.44*(1-enter),.01+1.12*beat(8.84,9.48),-1.36*(1-beat(8.8,9.48)),
          .02+.21*beat(8.64,8.98));
 }
}
static void render(int f){
 T=f/24.0;shot=f<101?0:f<200?1:f<301?2:f<377?3:f<483?4:f<552?5:6;
 double[] starts={0,101,200,301,377,483,552};
 local=T-starts[shot]/24;
 power=smooth((local-.54)/1.02);
 if(shot==1)power*=1-beat(7.12,7.4);
 if(shot==2)power=beat(9.48,10.44);
 int who=shot==1||shot==6?1:shot==2||shot==5?2:0;
 accent=shot==4&&T>=17.42||shot>=5?0xff3859:who==1?0x51ffbd:who==2?0x57bcff:0xffc867;
 reflected=false;glow=0;light=1.07+(shot==2?.085*power*Math.Sin(T*25):0);
 V aim=new V(0,1.82,1.34);
 eye=new V(1.12*Math.Cos(local*.69),1.93,-3.11);
 F=H*(.78+local*.032);
 if(shot==0){
  double track=beat(0,4.2);
  eye=new V(.54-.76*track,2.65-1.09*track,-5.6+3.18*track);
  aim=new V(0,1.46,0);
  F=H*(.63+.06*track);
 }else if(shot==1||shot==2){
  double pan=beat(7.08,9.88);
  double wide=beat(6.94,8.19)-beat(8.82,10.47);
  eye=new V(.69-1.38*pan,1.95+.3*wide,-3.26-1.6*wide);
  F=H*(.87-.16*wide);
 }else if(shot==3){
  double approach=beat(12.54,15.70);
  eye=new V(.55-.69*approach,1.69,-4.74+local*.98);
  aim=new V(0,1.31,-2.38+local*1.12);F=H*(.57+approach*.067);
 }else if(shot==4){
  double push=beat(18.15,19.71);
  eye=new V(.58-.42*push,1.93,-3.21+1.79*push);
  aim=new V(0,1.82,1.13);F=H*(.85+.10*push);
 }else{
  double pan=beat(22.11,23.94);
  eye=new V(-.64+1.28*pan,1.57,-2.61+.12*beat(24,26.93));
  aim=new V(-.68+1.36*pan,1.44,.47);
  F=H*(.52+.054*beat(24,26.93));
 }
 D=(aim-eye).unit();R=D.cross(new V(0,1,0)).unit();U=R.cross(D);
 System.Array.Clear(depth,0,depth.Length);System.Array.Clear(pixels,0,pixels.Length);
 hall();
 if(shot>=5){
  double turn=beat(22.48,23.81);
  student(0,0,.72,.79-1.58*turn,.23);
  student(2,-1.28,-.16,-.66,.02);
  student(1,1.28,-.16,.66,.02);
 }else if(shot==0){
  student(0,0,-.39,0,.02);
 }else if(shot==1||shot==2){
  lineUp();
 }else if(shot==3){
  student(0,0,-2.38+local*1.12,3.14,.02+.21*beat(14.76,15.06));
 }else student(0,0,1.13,0,.23);
 fx(who,0);
 for(int i=0;i<pixels.Length;i++){
 double x=(double)(i%W)/W-.5,y=(double)(i/W)/H-.5;
 V c=pixels[i]*(1-.72*(x*x+y*y));
 output[i*3]=(byte)Math.Min(255,c.x);output[i*3+1]=(byte)Math.Min(255,c.y);output[i*3+2]=(byte)Math.Min(255,c.z);
 }
 stream.Write(output,0,output.Length);
}
}
