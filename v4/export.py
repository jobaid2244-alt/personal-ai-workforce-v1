"""Run at repository root after generating mirror.wav and compiling v4/Kai.cs."""
import subprocess,os,shutil
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from sound import CAPTIONS
name='Mirror_Awakening_V4.mp4'
size=(720,1280)
font=ImageFont.truetype(os.environ.get('MIRROR_FONT','C:/Windows/Fonts/seguibl.ttf'),44)
if Path('encode/mux709.exe').exists():
 cmd=['encode/mux709.exe','mirror.wav',name]
else:
 cmd=['ffmpeg','-y','-f','rawvideo','-pix_fmt','bgr0','-s','720x1280','-r','24','-i','-','-i','mirror.wav','-c:v','libx264','-crf','17','-pix_fmt','yuv420p','-c:a','aac','-movflags','+faststart',name]
with subprocess.Popen(['v4/kai.exe','720'],stdout=subprocess.PIPE) as scene,subprocess.Popen(cmd,stdin=subprocess.PIPE) as encoder:
 for f in range(240):
  img=Image.frombytes('RGB',size,scene.stdout.read(720*1280*3))
  draw=ImageDraw.Draw(img)
  for j,(start,end,line) in enumerate(CAPTIONS):
   if start<=1000*f/24<end:
    lines=[['I stood','completely still.'],['But my reflection','moved.'],[line]][j]
    for k,part in enumerate(lines):
     draw.text((351,930+k*56),part.upper(),font=font,anchor='mm',fill=('#dbc0ff' if j==1 else '#99ecff') if k else 'white',stroke_width=5,stroke_fill='#090921')
  encoder.stdin.write(img.tobytes('raw','BGRX'))
  if f%48==0:print(f,flush=True)
 encoder.stdin.close()
 if scene.wait() or encoder.wait():raise RuntimeError('render failed')
