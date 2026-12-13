import streamlit as st
import json, tempfile, pathlib, asyncio, subprocess, math, wave, struct, re
import requests, edge_tts, imageio_ffmpeg
from episode_template import rows, voices
st.title('AI Video Studio — V3')
st.warning('This page is separate from your existing agents. Krea generation remains supervised in ChatGPT. No paid API calls are made.')
default=[dict(url='https://app-uploads.krea.ai/public/5e004af6-4789-4f44-b1a4-0af016ca1e97-video.mp4' if a=='VIDEO' else 'https://gen.krea.ai/images/provenance/'+a, speaker=s, line=l, video=a=='VIDEO', effect={1:'chime',2:'electric',4:'error',8:'whoosh',9:'bass',11:'impact'}.get(i,'none')) for i,(a,s,l) in enumerate(rows)]
raw=st.text_area('Editable scene manifest (JSON)',json.dumps(default,indent=2),height=300)
try:
 scenes=json.loads(raw)
 assert isinstance(scenes,list) and 0<len(scenes)<=40
 for s in scenes:
  assert s['speaker'] in voices and isinstance(s['line'],str) and 0<len(s['line'])<=1500 and s['url'].startswith(('https://gen.krea.ai/','https://app-uploads.krea.ai/'))
except Exception:
 st.error('Invalid scene manifest. Use the original structure and approved Krea URLs.');st.stop()
st.download_button('Export scene manifest',raw,'scenes.json')
size=st.selectbox('Output quality',['540 × 960 (preview)','720 × 1280','1080 × 1920'])
w,h=map(int,size.split(' (')[0].split(' × '))
approved=st.checkbox('I approve this script and all listed assets. Render only; never publish.')
ff=imageio_ffmpeg.get_ffmpeg_exe()
def run(*a):
 subprocess.run([ff,'-hide_banner','-loglevel','error','-y',*map(str,a)],check=True,capture_output=True)
def stamp(t):
 m=round(t*1000);return f'{m//3600000:02}:{m//60000%60:02}:{m//1000%60:02},{m%1000:03}'
def fx(path,kind,d):
 with wave.open(str(path),'wb') as f:
  f.setparams((1,2,24000,0,'NONE','not compressed'))
  freqs={'chime':880,'electric':170,'error':220,'whoosh':90,'bass':55,'impact':45}
  freq=freqs.get(kind,0); n=int(d*24000)
  f.writeframes(b''.join(struct.pack('<h',int(2800*math.sin(2*math.pi*freq*i/24000)*math.exp(-5*i/24000))) if freq else b'\0\0' for i in range(n)))
async def render(root):
 clips=[]; subs=[]; t=0; idx=0
 for i,s in enumerate(scenes):
  status.write(f'Rendering scene {i+1}/{len(scenes)}')
  src=root/f"{i}.{'mp4' if s['video'] else 'png'}"
  with requests.get(s['url'],stream=True,timeout=60,allow_redirects=False) as r:
   r.raise_for_status()
   if r.status_code!=200: raise ValueError('Asset URL unavailable')
   with src.open('wb') as f:
    total=0
    for chunk in r.iter_content(65536):
     total+=len(chunk)
     if total>80_000_000: raise ValueError('Asset too large')
     f.write(chunk)
  phrases=re.findall(r'[^.!?]+[.!?]*',s['line']); parts=[]; local=0
  for k,phrase in enumerate(phrases):
   mp=root/f'{i}_{k}.mp3'; wav=root/f'{i}_{k}.wav'
   await edge_tts.Communicate(phrase.strip(),voices[s['speaker']],rate='-5%').save(str(mp))
   run('-i',mp,'-ac','1','-ar','24000',wav)
   with wave.open(str(wav)) as f: d=f.getnframes()/f.getframerate()
   idx+=1;subs.append(f'{idx}\n{stamp(t+local)} --> {stamp(t+local+d)}\n{phrase.strip()}\n');local+=d;parts.append(wav)
  audio=root/f'{i}.wav'
  with wave.open(str(audio),'wb') as f:
   f.setparams((1,2,24000,0,'NONE','not compressed'))
   for part in parts:
    with wave.open(str(part)) as p:f.writeframes(p.readframes(p.getnframes()))
  d=math.ceil((local+.35)*30)/30; effect=root/f'fx{i}.wav';fx(effect,s.get('effect','none'),d)
  out=root/f'clip{i}.mp4'; vf=f'scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,fps=30' if s['video'] else f"scale={w*2}:{h*2}:force_original_aspect_ratio=increase,crop={w*2}:{h*2},zoompan=z='min(1.10,1+on*0.0004)':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s={w}x{h}:fps=30,setsar=1"
  run(*(['-stream_loop','-1'] if s['video'] else ['-loop','1','-framerate','30']),'-i',src,'-i',audio,'-i',effect,'-filter_complex','[1:a]apad[a];[a][2:a]amix=inputs=2:duration=longest:normalize=0[m]','-map','0:v','-map','[m]','-vf',vf,'-t',d,'-c:v','libx264','-preset','ultrafast','-threads','2','-pix_fmt','yuv420p','-c:a','aac','-ar','48000','-ac','2',out);clips.append(out);t+=d
 lst=root/'clips.txt';lst.write_text('\n'.join(f"file '{p.name}'" for p in clips)); final=root/'episode.mp4';run('-f','concat','-safe','0','-i',lst,'-c','copy',final)
 return final.read_bytes(),'\n'.join(subs)
if st.button('Render approved episode',disabled=not approved):
 status=st.empty()
 try:
  with tempfile.TemporaryDirectory() as folder: st.session_state['v3_result']=asyncio.run(render(pathlib.Path(folder)))
  status.success('Render finished. Review before publishing.')
 except Exception as e: st.error(f'Render failed: {e}. Check asset availability, internet access and host resources.')
if 'v3_result' in st.session_state:
 video,srt=st.session_state['v3_result'];st.video(video);st.download_button('Download MP4',video,'episode.mp4');st.download_button('Download synchronized SRT',srt,'episode.srt')
