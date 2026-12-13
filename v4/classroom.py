"""Build classroom from the approved mirror rig. Run at repository root on Windows."""
from pathlib import Path
import subprocess,sys,wave,os,math
import numpy as np
from PIL import Image,ImageFont,ImageDraw,ImageFilter
v=Path("v4")
def compile_scene():
 src=(v/'Kai.cs').read_text()
 engine=src[:src.index('static void room()')].replace('class Studio','partial class Studio')
 rig=src[src.index(' for(int i=0;i<5;i++)box(world'):src.index('static void render(')]
 rig=rig.replace('world,new V(0,.026+.0006*i,z)','root,new V(0,.004+.0006*i,0)')
 rig=rig.replace('double reach=s<0?raise:0;', 'double reach=(kind==2||s<0)?raise:0;')
 rig=rig.replace('.055-.39*reach+.23*panic','.065+.54*reach+.19*panic').replace('1.62*reach','.91*reach').replace('1.03*reach','.85*reach')
 rig=rig.replace('-.26*(reflected?beat(5.83,6.84):0)','tilt').replace('-.10*panic','yaw').replace('.1*evil-.09*panic','.07*evil-.26*panic')
 rig=rig.replace('panic*(1-beat(9.04,9.22))','speaking')
 for col in ['0x15142a','0x171326','0x251a35','0x161327','0x221933','0x21172d']:
  rig=rig.replace(col,'hair')
 rig=rig.replace('0xbb2345','kind==1?0x32c694:kind==2?0x427af4:0xbb2345')
 rig=rig.replace('0xf7b479','skin').replace('0xf2b078','skin')
 rig=rig.replace('box(head,new V(0,.291', '''if(kind==1){
 box(head,new V(0,.31,.334),new V(.8,1.02,.196),hair);
 for(int n=-1;n<=1;n+=2){
 box(head,new V(.361*n,.175,-.04),new V(.112,.76,.57),hair);
 box(head,new V(.326*n,.549,-.38),new V(.165,.064,.039),0x64ffc2,1);}
 }
 if(kind==2)for(int n=-2;n<=2;n++)box(head.move(new V(.147*n,.74,.033)).rz(-.17*n),new V(),new V(.149,.24+.079*Math.Cos(n*3),.498),0xffc54a);
 box(head,new V(0,.291''')
 controls="""static V[] sparks=new V[2];
 static void student(int kind,double x,double z,double direction,double floor){
 int hair=new int[]{0x19152d,0x753b35,0xd98723,0x381e27,0x222031,0x804526}[kind];
 int skin=new int[]{0xf7b479,0xffbc93,0xef9b65,0x9f5a40,0xf4b782,0xd68050}[kind];
 bool lead=kind<3;
 double walk=lead&&shot==3?1:0,step=0;
 double swing=walk*Math.Sin(local*6.95);
 double panic=kind!=0?0:shot==3?.35:shot==4?.16+.78*beat(17.42,18.78):shot>4?.77:0;
 double evil=kind==1?.63:kind==2?(shot==5?1:.44):0;
 double speaking=(kind==2&&shot==5||kind==1&&shot==6)?1:0;
 double raise=lead&&(shot==1||shot==2)?.97*power:kind==0&&shot==4?.45*(1-beat(17.2,18.2))+.046*Math.Sin(T*35):speaking*(.4+.28*Math.Sin(local*3));
 double tilt=.035*Math.Sin(2*T+x)+speaking*.12;
 double yaw=.105*Math.Sin(T*2+z)+(!lead?.18*Math.Sin(T+x):0);
 Pose root=world.move(new V(x,floor+.024+.009*Math.Sin(T*3+x)+.03*Math.Abs(swing),z)).ry(direction);
 """
 main=src[src.index('static void Main'):].replace('f<240','f<650')
 (v/'Shared.tmp.cs').write_text(engine+src[src.index('static double beat'):src.index('static void kai')]+controls+rig+main)
 subprocess.run([os.environ['WINDIR']+r'\Microsoft.NET\Framework64\v4.0.30319\csc.exe','/nologo','/optimize+','/out:v4\\Academy.exe','v4\\Shared.tmp.cs','v4\\Academy.cs'],check=True)
def preview():
 frames=[0,70,130,178,245,285,312,364,410,444,465,504,570,640,96]
 w,h=270,480
 a=Image.new("RGB",(1000,1068))
 with subprocess.Popen(['v4/Academy.exe',str(w),*map(str,frames)],stdout=subprocess.PIPE) as p:
  for i in range(len(frames)):
   im=Image.frombytes('RGB',(w,h),p.stdout.read(w*h*3))
   a.paste(im.resize((200,356)),(200*(i%5),356*(i//5)))
 a.save("academy.jpg",quality=94)
if __name__=='__main__':
 compile_scene()
 if 'check' in sys.argv:preview()
