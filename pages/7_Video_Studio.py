import streamlit as st
import os, hmac, hashlib, json, tempfile, pathlib, asyncio, subprocess, math, wave, re
from urllib.parse import urlsplit
import requests, edge_tts, imageio_ffmpeg
import numpy as np

try:
    password = str(st.secrets.get("APP_PASSWORD", "") or os.getenv("APP_PASSWORD", ""))
except Exception:
    password = os.getenv("APP_PASSWORD", "")
if not password:
    st.error("Configure APP_PASSWORD in Streamlit secrets.")
    st.stop()
if not st.session_state.get("authenticated"):
    entered = st.text_input("Dashboard password", type="password")
    if st.button("Unlock dashboard"):
        if hmac.compare_digest(entered.encode(), password.encode()):
            st.session_state["authenticated"] = True
            st.rerun()
        st.error("Incorrect password.")
    st.stop()

st.title("AI Video Studio V3")
st.info("Krea generation requires separate approval in ChatGPT. This page only renders existing assets. No paid API calls or publishing.")
assets = [
("cc62963e-3db5-4c86-99f8-a52e4bbcd41f/0-15f8e8e96cac.png","Kai","Everyone in my world gets a power when they turn sixteen. Today was my turn."),
("6d06a29c-3280-4ff7-986f-18782079c478/0-d95664203f6d.png","Announcer","Mia. Healing ability. Power level seven hundred and twenty."),
("654fa3ba-94e1-4695-8f30-87d0797a0c5b/0-57b52f610b3c.png","Announcer","Axel. Lightning ability. Power level nine thousand eight hundred."),
("f8d7714c-0ec7-4daa-9d40-3f3d5eafc324/0-4ca794cf10da.png","Kai","Then they called my name. My hands were shaking."),
("265a3faf-51c3-4dc5-bc81-b14f0fc34819/0-94da65e99b32.png","Announcer","Kai. Power level zero. No ability detected."),
("1e240ff3-cf4d-40f8-b15c-f17706b4f2f9/0-7adb6eab047c.png","Axel","Zero? Even a little kid has more power than you!"),
("cc62963e-3db5-4c86-99f8-a52e4bbcd41f/0-15f8e8e96cac.png","Mia","Kai, forget what they said. A number does not decide who you are."),
("2bff2fa5-d8ce-46f7-b49a-e368e9d6b3a6/0-9b033fea1089.png","Kai","That night, I woke up at midnight. Something was wrong."),
("VIDEO","Kai","I stood completely still. But my reflection moved. What are you?"),
("2eca662b-a065-4139-a69c-3ebf16765930/0-bdf6bbb1ebab.png","Reflection","You really think you have zero power? The scanner could not measure what you are."),
("3ed9c768-f922-4c35-8cd0-47d3c68db4a6/0-e2b221ded57f.png","Reflection","Fire. Lightning. Shadow. Your power has no rank. But they already know you exist."),
("24d74741-0119-432b-a9a0-c7076574ff87/0-ee907a9857e1.png","Hunter","After sixteen years, we finally found you."),
("24d74741-0119-432b-a9a0-c7076574ff87/0-ee907a9857e1.png","Reflection","Kai! RUN!")]
voices={"Kai":"en-US-GuyNeural","Announcer":"en-US-DavisNeural","Mia":"en-US-JennyNeural","Axel":"en-US-ChristopherNeural","Reflection":"en-US-TonyNeural","Hunter":"en-US-DavisNeural"}
default=[dict(url="https://app-uploads.krea.ai/public/5e004af6-4789-4f44-b1a4-0af016ca1e97-video.mp4" if a=="VIDEO" else "https://gen.krea.ai/images/provenance/"+a,speaker=s,line=l,video=a=="VIDEO",effect={1:"chime",2:"electric",4:"error",8:"whoosh",9:"bass",11:"impact"}.get(i,"none")) for i,(a,s,l) in enumerate(assets)]
raw=st.text_area("Scene manifest (JSON)",json.dumps(default,indent=2),height=300)
freqs={"none":0,"chime":880,"electric":170,"error":220,"whoosh":90,"bass":55,"impact":45}
try:
    scenes=json.loads(raw)
    if not isinstance(scenes,list) or not 1<=len(scenes)<=40: raise ValueError()
    for s in scenes:
        u=urlsplit(s["url"])
        if u.scheme!="https" or u.query or u.fragment or not ((u.netloc=="gen.krea.ai" and re.fullmatch(r"/images/provenance/[a-f0-9-]+/[a-f0-9-]+\.png",u.path)) or (u.netloc=="app-uploads.krea.ai" and re.fullmatch(r"/public/[a-f0-9-]+-video\.mp4",u.path))) or s["speaker"] not in voices or not isinstance(s["line"],str) or not 1<=len(s["line"].strip())<=500 or type(s["video"]) is not bool or s["video"] != u.path.endswith(".mp4") or not any(c.isalnum() for c in s["line"]) or s.get("effect","none") not in freqs: raise ValueError()
except Exception:
    st.error("Invalid manifest. Use approved Krea URLs and the original structure.")
    st.stop()
st.download_button("Export manifest",raw,"scenes.json")
w=st.selectbox("Output width",[540,720,1080])
h=w*16//9
preview=st.checkbox("Render one scene only (recommended first test)",value=True)
if preview:
    scene_index=st.selectbox("Preview scene",range(len(scenes)),format_func=lambda i: f"{i+1}: {scenes[i]['speaker']}")
    scenes=[scenes[scene_index]]
approval_id=hashlib.sha256(json.dumps([scenes,w,preview],sort_keys=True).encode()).hexdigest()
if st.session_state.get("v3_approval_id")!=approval_id:
    st.session_state["v3_approved"]=False
    st.session_state["v3_approval_id"]=approval_id
    st.session_state.pop("v3_result",None)
approved=st.checkbox("I approve these assets and script for rendering only.",key="v3_approved")
ff=imageio_ffmpeg.get_ffmpeg_exe()
def run(*args):
    subprocess.run([ff,"-hide_banner","-loglevel","error","-y",*map(str,args)],check=True,capture_output=True,timeout=240)
def stamp(t):
    m=round(t*1000)
    return f"{m//3600000:02}:{m//60000%60:02}:{m//1000%60:02},{m%1000:03}"
def score(path, frames, start, effect):
    # Generate exactly 800 samples per 30 fps frame. Keep the pad continuous across cuts.
    with wave.open(str(path), "wb") as out:
        out.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
        for base in range(0, frames*800, 24000):
            local = np.arange(base, min(base+24000, frames*800)) / 24000
            t = local + start
            phase = 2*np.pi*t
            pad = (np.sin(55*phase) + .55*np.sin(82.41*phase) + .35*np.sin(130.81*phase))
            mix = 580*pad*(.72 + .28*np.cos(phase*.4))*np.minimum(1, t*4)
            x = 2*np.pi*local
            tone = np.sin(freqs[effect]*x)
            if effect == "chime":
                tone += .4*np.sin(1760*x)
            elif effect == "electric":
                tone = np.tanh(3*tone)*np.sin(19*x)
            elif effect == "error":
                tone *= np.cos(3*x)
            elif effect == "whoosh":
                tone = np.sin(x*(90+440*local))*np.minimum(1, 7*local)
            elif effect in ("bass", "impact"):
                tone = np.sin(freqs[effect]*x - 22*np.exp(-16*local))
            mix += 3300*tone*np.exp(-5*local)*np.minimum(1, 200*local)
            out.writeframes(mix.astype("<i2").tobytes())


async def render(root,status):
    clips=[]; subs=[]; t=0
    for i,s in enumerate(scenes):
        status.write(f"Rendering scene {i+1}/{len(scenes)}")
        src=root/f"{i}.{'mp4' if s['video'] else 'png'}"
        with requests.get(s["url"],stream=True,timeout=60,allow_redirects=False) as r:
            if r.status_code!=200: raise ValueError("Asset unavailable")
            with src.open("wb") as f:
                total=0
                for chunk in r.iter_content(65536):
                    total+=len(chunk)
                    if total>80000000: raise ValueError("Asset too large")
                    f.write(chunk)
        audio=root/f"{i}.wav"
        local=0
        with wave.open(str(audio),"wb") as out:
            out.setparams((1,2,24000,0,"NONE","not compressed"))
            phrases=[part for sentence in re.findall(r"[^.!?]+[.!?]*",s["line"]) for part in (" ".join(sentence.split()[j:j+9]) for j in range(0,len(sentence.split()),9))]
            for k,phrase in enumerate(phrases):
                if not phrase.strip(): continue
                mp=root/f"{i}_{k}.mp3"; wav=root/f"{i}_{k}.wav"
                await asyncio.wait_for(edge_tts.Communicate(phrase.strip(),voices[s["speaker"]],rate="-5%").save(str(mp)),timeout=90)
                run("-i",mp,"-ac","1","-ar","24000",wav)
                with wave.open(str(wav)) as p:
                    d=p.getnframes()/p.getframerate()
                    out.writeframes(p.readframes(p.getnframes()))
                subs.append(f"{len(subs)+1}\n{stamp(t+local)} --> {stamp(t+local+d)}\n{phrase.strip()}\n")
                local+=d
        if local<=0: raise ValueError("Empty narration")
        frames=math.ceil((local+.35)*30)
        d=frames/30
        effect=root/f"fx{i}.wav"
        score(effect,frames,t,s.get("effect","none"))
        # PCM avoids accumulated AAC encoder delay when concatenating scenes.
        out=root/f"clip{i}.mov"
        vf=f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,fps=30" if s["video"] else f"scale={w*2}:{h*2}:force_original_aspect_ratio=increase,crop={w*2}:{h*2},zoompan=z='min(1.10,1+on*0.0004)':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d={frames}:s={w}x{h}:fps=30,setsar=1"
        vf+=f",fade=t=in:s=0:n=3,fade=t=out:s={frames-4}:n=4"
        run(*(["-stream_loop","-1"] if s["video"] else []),"-i",src,"-i",audio,"-i",effect,"-filter_complex","[1:a]apad[a];[a][2:a]amix=inputs=2:duration=shortest:normalize=0,alimiter=limit=0.95:level=0[m]","-map","0:v","-map","[m]","-vf",vf,"-t",d,"-c:v","libx264","-preset","ultrafast","-threads","2","-pix_fmt","yuv420p","-c:a","pcm_s16le","-ar","24000","-ac","1",out)
        clips.append(out); t+=d
    lst=root/"clips.txt"; lst.write_text("\n".join(f"file '{p.name}'" for p in clips))
    captions=root/"episode.srt"
    captions.write_text("\n".join(subs), encoding="utf-8")
    final=root/"episode.mp4"
    run("-f","concat","-safe","1","-i",lst,"-i",captions,
        "-map","0:v","-map","0:a","-map","1:s","-c:v","copy",
        "-c:a","aac","-ar","48000","-b:a","128k","-af",f"afade=t=out:st={t-.25}:d=0.25",
        "-c:s","mov_text","-metadata:s:s:0","language=eng","-movflags","+faststart",final)
    return final.read_bytes(),"\n".join(subs)
if st.button("Render approved episode",disabled=not approved):
    status=st.empty()
    st.session_state.pop("v3_result",None)
    try:
        with tempfile.TemporaryDirectory() as folder:
            st.session_state["v3_result"]=asyncio.run(render(pathlib.Path(folder),status))
        status.success("Render finished. Review before publishing.")
    except Exception as e:
        st.error(f"Render failed: {type(e).__name__}. Check asset availability, internet access and host resources.")
if "v3_result" in st.session_state:
    video,srt=st.session_state["v3_result"]
    st.video(video)
    st.download_button("Download MP4",video,"episode.mp4")
    st.download_button("Download synchronized SRT",srt,"episode.srt")
