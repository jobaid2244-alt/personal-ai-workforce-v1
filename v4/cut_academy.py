"""Render the classroom sequence from the original private mix.wav and Episode1.srt."""
from classroom import *
import re
N=650
def stamp(x):
 h,m,s,ms=map(int,re.split(':|,',x))
 return 3600*h+60*m+s+.001*ms
def cut():
 cues=Path("Episode1.srt").read_text(encoding="utf-8-sig").strip().split('\n\n')[:24]
 Path("Academy.srt").write_text('\n\n'.join(cues)+'\n',encoding='utf8')
 lines=[]
 for cue in cues:
  _,times,text=cue.splitlines()
  a,b=map(stamp,times.split(' --> '))
  lines.append((a,b,text.upper()))
 with wave.open('mix.wav') as src:
  assert src.getparams()[:3]==(1,2,44100)
  data=np.frombuffer(src.readframes(round(N/24*44100)),dtype='<i2').copy()
 data[-6600:]=(data[-6600:]*np.linspace(1,0,6600)).astype('<i2')
 with wave.open("Academy.wav","wb") as dst:
  dst.setparams((1,2,44100,0,'NONE',''));dst.writeframes(data.tobytes())
 name="Power_Test_V41.mp4"
 font=ImageFont.truetype('C:/Windows/Fonts/impact.ttf',58)
 cmd=['encode/mux709.exe','Academy.wav',name] if Path('encode/mux709.exe').exists() else ['ffmpeg','-y','-f','rawvideo','-pix_fmt','bgr0','-s','720x1280','-r','24','-i','-','-i','Academy.wav','-c:v','libx264','-crf','17','-pix_fmt','yuv420p','-c:a','aac','-movflags','+faststart',name]
 with subprocess.Popen(['v4/Academy.exe','720'],stdout=subprocess.PIPE) as r, subprocess.Popen(cmd,stdin=subprocess.PIPE) as enc:
  for f in range(N):
   im=Image.frombytes('RGB',(720,1280),r.stdout.read(720*1280*3))
   d=ImageDraw.Draw(im)
   t=f/24
   for a,b,s in lines:
    if a<=t<b:
     color='#61ffce' if 4.2<t<8.25 or t>23 else '#ff6e75' if 17.4<t<20.16 else '#ffc960' if 20.16<t<23 else '#71dfff'
     rows=[s]
     if font.getlength(s)>537:
      k=min((i for i,c in enumerate(s) if c==' '),key=lambda k:abs(k-len(s)/2))
      rows=[s[:k],s[k+1:]]
     for j,row in enumerate(rows):
      d.text((346,950+j*66),row,font=font,anchor="mm",fill=color if j or len(s)<12 else 'white',stroke_width=5,stroke_fill='#0c0d25')
   enc.stdin.write(im.tobytes('raw','BGRX'))
   if f%100==0:print(f,flush=True)
  enc.stdin.close()
  assert r.wait()==0 and enc.wait()==0
if __name__=="__main__":
 compile_scene()
 cut()
