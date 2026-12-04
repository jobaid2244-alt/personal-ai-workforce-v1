import os
import re
import json
import sqlite3
import time
import asyncio
import subprocess
import tempfile
import wave
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import TypedDict

import requests
import numpy as np
import edge_tts
import imageio_ffmpeg

import streamlit as st
from google import genai
from langgraph.graph import StateGraph, START, END

APP_TITLE = "Personal AI Workforce"
MODEL = "gemini-3.8-flash"
FALLBACK_MODEL = "gemini-3.5-flash-lite"
DB_PATH = Path("workforce.db")


# -----------------------------
# Security and configuration
# -----------------------------
def get_secret(name: str, default: str = "") -> str:
    try:
        value = st.secrets.get(name, default)
        if value:
            return str(value)
    except Exception:
        pass
    return os.getenv(name, default)


def require_login() -> None:
    app_password = get_secret("APP_PASSWORD")
    if not app_password:
        st.error(
            "The dashboard is locked until you configure APP_PASSWORD. "
            "Add APP_PASSWORD to Streamlit Community Cloud → App settings → Secrets."
        )
        st.code('APP_PASSWORD = "choose-a-long-private-password"')
        st.stop()

    if st.session_state.get("authenticated"):
        return

    st.title("🔐 Personal AI Workforce")
    st.write("Enter your private dashboard password.")
    entered = st.text_input("Dashboard password", type="password")
    if st.button("Unlock dashboard", type="primary"):
        if entered == app_password:
            st.session_state["authenticated"] = True
            st.rerun()
        else:
            st.error("That password does not match.")
    st.stop()


def get_api_key() -> str:
    return get_secret("GEMINI_API_KEY")


# -----------------------------
# SQLite task and project memory
# -----------------------------
def db_connect():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_db():
    with db_connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                task TEXT NOT NULL,
                context TEXT,
                plan TEXT,
                research TEXT,
                analysis TEXT,
                final_report TEXT,
                status TEXT NOT NULL
            )
            """
        )
        conn.commit()


def save_task(task, context, result):
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with db_connect() as conn:
        cursor = conn.execute(
            """
            INSERT INTO tasks
            (created_at, task, context, plan, research, analysis, final_report, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                created_at,
                task,
                context,
                result.get("plan", ""),
                result.get("research", ""),
                result.get("analysis", ""),
                result.get("final_report", ""),
                "Awaiting your approval",
            ),
        )
        conn.commit()
        return cursor.lastrowid


def approve_task(task_id):
    with db_connect() as conn:
        conn.execute(
            "UPDATE tasks SET status = ? WHERE id = ?",
            ("Approved by you", task_id),
        )
        conn.commit()


def recent_tasks(limit=5):
    with db_connect() as conn:
        rows = conn.execute(
            """
            SELECT id, created_at, task, status, final_report
            FROM tasks ORDER BY id DESC LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_task(task_id):
    with db_connect() as conn:
        row = conn.execute(
            "SELECT * FROM tasks WHERE id = ?", (task_id,)
        ).fetchone()
    return dict(row) if row else None


def build_memory_context():
    rows = recent_tasks(5)
    if not rows:
        return "No previous tasks are stored yet."
    pieces = []
    for row in reversed(rows):
        summary = (row["final_report"] or "")[:900]
        pieces.append(
            f"Previous task: {row['task']}\n"
            f"Status: {row['status']}\n"
            f"Previous result excerpt: {summary}"
        )
    return "\n\n---\n\n".join(pieces)


# -----------------------------
# Gemini model calls
# -----------------------------
def is_temporary_overload(exc: Exception) -> bool:
    """Return True for temporary Gemini service-unavailable errors."""
    message = str(exc).lower()
    return (
        "503" in message
        or "unavailable" in message
        or "high demand" in message
        or "temporarily overloaded" in message
    )


def generate_with_fallback(client, prompt):
    """
    Try the primary model with short exponential backoff.
    If it remains unavailable, try the lighter fallback model.
    """
    last_error = None

    for attempt, delay in enumerate((0, 2, 4), start=1):
        if delay:
            time.sleep(delay)
        try:
            response = client.models.generate_content(
                model=MODEL,
                contents=prompt,
            )
            answer = getattr(response, "text", None)
            if not answer:
                raise RuntimeError("The model returned an empty response.")
            return answer.strip(), MODEL
        except Exception as exc:
            last_error = exc
            if not is_temporary_overload(exc):
                raise

    # The primary model remained unavailable; try the lighter fallback.
    for delay in (0, 2):
        if delay:
            time.sleep(delay)
        try:
            response = client.models.generate_content(
                model=FALLBACK_MODEL,
                contents=prompt,
            )
            answer = getattr(response, "text", None)
            if not answer:
                raise RuntimeError("The fallback model returned an empty response.")
            return answer.strip(), FALLBACK_MODEL
        except Exception as exc:
            last_error = exc
            if not is_temporary_overload(exc):
                raise

    raise RuntimeError(
        "Both Gemini models are temporarily unavailable. "
        f"Primary: {last_error}. Try again later."
    )


def ask_gemini(client, role, instructions, task, context, memory, extra=""):
    prompt = f"""
You are the {role} in a supervised personal AI workforce.

ROLE INSTRUCTIONS:
{instructions}

USER ASSIGNMENT:
{task}

USER-PROVIDED CONTEXT / SOURCE MATERIAL:
{context if context.strip() else "No additional context supplied."}

RECENT PROJECT MEMORY:
{memory}

ADDITIONAL MATERIAL:
{extra}

Rules:
- Be useful, clear, and specific.
- Do not invent facts, citations, URLs, statistics, or actions.
- If current information or external research is needed but no source material or browsing tool is available, say so clearly.
- Distinguish facts, assumptions, and recommendations.
- Do not send messages, spend money, publish, delete files, or take external actions.
"""
    answer, _used_model = generate_with_fallback(client, prompt)
    return answer


# -----------------------------
# LangGraph workflow
# -----------------------------
class WorkforceState(TypedDict, total=False):
    task: str
    context: str
    memory: str
    plan: str
    research: str
    analysis: str
    final_report: str


def build_workflow(client):
    def manager_node(state: WorkforceState):
        plan = ask_gemini(
            client,
            "Chief AI Manager",
            (
                "Turn the assignment into a short, ordered work plan. "
                "Explain what the Research Agent should do and what the Analysis "
                "Agent should do. Identify missing information and risks. "
                "Do not answer the whole assignment yet."
            ),
            state["task"],
            state.get("context", ""),
            state.get("memory", ""),
        )
        return {"plan": plan}

    def researcher_node(state: WorkforceState):
        research = ask_gemini(
            client,
            "Research Agent",
            (
                "Develop a research brief using the supplied context and your "
                "existing knowledge. Identify useful facts, questions, assumptions, "
                "and what would need external verification. Do not pretend to have "
                "searched the live web. Never fabricate citations."
            ),
            state["task"],
            state.get("context", ""),
            state.get("memory", ""),
            extra="Manager's work plan:\n" + state.get("plan", ""),
        )
        return {"research": research}

    def analyst_node(state: WorkforceState):
        analysis = ask_gemini(
            client,
            "Analysis Agent",
            (
                "Independently analyze the assignment. Develop practical options, "
                "trade-offs, risks, and recommendations. Challenge weak assumptions. "
                "Do not simply repeat the Research Agent."
            ),
            state["task"],
            state.get("context", ""),
            state.get("memory", ""),
            extra="Manager's work plan:\n" + state.get("plan", ""),
        )
        return {"analysis": analysis}

    def reviewer_node(state: WorkforceState):
        final_report = ask_gemini(
            client,
            "Final Reviewer",
            (
                "Combine the manager's plan, research brief, and independent analysis "
                "into a useful deliverable. Resolve contradictions where possible. "
                "Flag anything that remains uncertain or needs external verification. "
                "Include a short 'Limitations and next steps' section. "
                "Do not claim that external actions were completed."
            ),
            state["task"],
            state.get("context", ""),
            state.get("memory", ""),
            extra=(
                "MANAGER PLAN:\n" + state.get("plan", "") +
                "\n\nRESEARCH BRIEF:\n" + state.get("research", "") +
                "\n\nINDEPENDENT ANALYSIS:\n" + state.get("analysis", "")
            ),
        )
        return {"final_report": final_report}

    graph = StateGraph(WorkforceState)
    graph.add_node("manager", manager_node)
    graph.add_node("researcher", researcher_node)
    graph.add_node("analyst", analyst_node)
    graph.add_node("reviewer", reviewer_node)

    graph.add_edge(START, "manager")
    graph.add_edge("manager", "researcher")
    graph.add_edge("manager", "analyst")
    graph.add_edge(["researcher", "analyst"], "reviewer")
    graph.add_edge("reviewer", END)

    return graph.compile()



# -----------------------------
# V2 AI video production helpers
# -----------------------------
VIDEO_API_BASE = "https://apihub.agnes-ai.com"
VIDEO_MODEL = "agnes-video-2.5-flash"


def make_video_brief(client, topic, style, seconds):
    prompt = f"""
Create a concise production package for one fully AI-generated short video.
Topic: {topic}
Visual style: {style}
Target duration: {seconds} seconds.
Return ONLY valid JSON with these keys:
{{
 "title": "short title",
 "hook": "first spoken sentence",
 "script": "complete narration, about 18-25 words for 8 seconds or 35-45 words for 12 seconds",
 "visual_prompt": "detailed cinematic text-to-video prompt; no written words, captions, logos or watermarks in the generated image",
 "caption_lines": ["short caption line 1", "short caption line 2", "short caption line 3"],
 "music_mood": "brief instrumental mood description",
 "sound_effect": "one subtle sound effect description"
}}
Keep claims factual and avoid fabricated statistics. No copyrighted characters, brands, or imitation of living artists.
"""
    answer, used_model = generate_with_fallback(client, prompt)
    match = re.search(r"\{.*\}", answer, re.S)
    if not match:
        raise RuntimeError("The script agent did not return valid JSON. Try again.")
    try:
        brief = json.loads(match.group(0))
    except json.JSONDecodeError as exc:
        raise RuntimeError("The script agent returned malformed JSON. Try again.") from exc
    required = ("title", "script", "visual_prompt", "caption_lines")
    if any(not brief.get(k) for k in required):
        raise RuntimeError("The video brief is missing required fields.")
    brief["_text_model"] = used_model
    return brief


def create_agnes_video(api_key, prompt, seconds=8, aspect_ratio="16:9"):
    headers = {"Authorization": f"Bearer {api_key}"}
    payload = {
        "model": VIDEO_MODEL,
        "prompt": prompt,
        "mode": "text",
        "seconds": str(seconds),
        "size": "720P",
        "aspect_ratio": aspect_ratio,
    }
    response = requests.post(
        f"{VIDEO_API_BASE}/v1/videos",
        headers=headers,
        json=payload,
        timeout=60,
    )
    if response.status_code >= 400:
        raise RuntimeError(
            f"Video provider rejected the request ({response.status_code}): "
            f"{response.text[:1200]}"
        )
    data = response.json()
    video_id = data.get("video_id") or data.get("task_id") or data.get("id")
    if not video_id:
        raise RuntimeError(f"Video provider returned no job ID: {data}")
    deadline = time.time() + 900
    while time.time() < deadline:
        time.sleep(20)
        poll = requests.get(
            f"{VIDEO_API_BASE}/agnesapi",
            headers=headers,
            params={"video_id": video_id, "model_name": VIDEO_MODEL},
            timeout=45,
        )
        poll.raise_for_status()
        status_data = poll.json()
        status = str(status_data.get("status", "")).lower()
        if status == "completed":
            video_url = status_data.get("video_url")
            if not video_url:
                raise RuntimeError("Video job completed but no download URL was returned.")
            download = requests.get(video_url, timeout=180)
            download.raise_for_status()
            if len(download.content) < 10000:
                raise RuntimeError("The generated video download was unexpectedly small.")
            return download.content
        if status in ("failed", "error", "cancelled"):
            raise RuntimeError(
                "Video generation failed: "
                + str(status_data.get("error") or status_data.get("message") or status_data)
            )
    raise TimeoutError("The video provider did not finish within 15 minutes. Try again later.")


def write_caption_srt(caption_lines, duration, path):
    lines = [str(x).strip() for x in caption_lines if str(x).strip()]
    if not lines:
        lines = [" "]
    segment = max(1.0, duration / len(lines))
    def stamp(seconds):
        ms = int(seconds * 1000)
        h, ms = divmod(ms, 3600000)
        m, ms = divmod(ms, 60000)
        s, ms = divmod(ms, 1000)
        return f"{h:02}:{m:02}:{s:02},{ms:03}"
    chunks = []
    for i, line in enumerate(lines):
        start = i * segment
        end = min(duration, (i + 1) * segment)
        chunks.append(f"{i+1}\n{stamp(start)} --> {stamp(end)}\n{line}\n")
    Path(path).write_text("\n".join(chunks), encoding="utf-8")


def make_original_music(path, duration, mood="uplifting cinematic"):
    # Original synthesized low-volume background bed; no commercial recording.
    sample_rate = 44100
    total = int(sample_rate * duration)
    t = np.arange(total, dtype=np.float32) / sample_rate
    mood_text = mood.lower()
    if "calm" in mood_text or "ambient" in mood_text:
        freqs = (220.0, 277.18, 329.63)
        volume = 0.055
    elif "dark" in mood_text or "suspense" in mood_text:
        freqs = (110.0, 146.83, 164.81)
        volume = 0.045
    else:
        freqs = (196.0, 246.94, 293.66)
        volume = 0.05
    audio = sum(np.sin(2 * np.pi * f * t) for f in freqs) / len(freqs)
    # Gentle pulse and fade in/out.
    pulse = 0.72 + 0.28 * np.sin(2 * np.pi * 1.8 * t) ** 2
    fade = np.minimum(1.0, t / 0.6) * np.minimum(1.0, (duration - t) / 0.8)
    audio = np.clip(audio * pulse * fade * volume, -0.9, 0.9)
    pcm = (audio * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())


async def generate_voice(text, output_path):
    communicate = edge_tts.Communicate(
        text=text[:4500],
        voice="en-US-JennyNeural",
        rate="+0%",
        pitch="+0Hz",
    )
    await communicate.save(str(output_path))


def render_final_video(video_bytes, narration, captions, music_mood, sound_effect, output_path):
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    with tempfile.TemporaryDirectory() as temp_dir:
        temp = Path(temp_dir)
        raw_video = temp / "generated.mp4"
        voice_file = temp / "voice.mp3"
        music_file = temp / "music.wav"
        srt_file = temp / "captions.srt"
        raw_video.write_bytes(video_bytes)
        asyncio.run(generate_voice(narration, voice_file))
        # Probe generated clip duration.
        probe = subprocess.run(
            [ffmpeg, "-i", str(raw_video), "-f", "null", "-"],
            capture_output=True, text=True
        )
        match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", probe.stderr)
        duration = 8.0
        if match:
            duration = int(match.group(1))*3600 + int(match.group(2))*60 + float(match.group(3))
        write_caption_srt(captions, duration, srt_file)
        make_original_music(music_file, duration, music_mood)
        # Burn captions and mix narration with an original synthesized music bed.
        subtitle_path = str(srt_file).replace("\\", "/").replace(":", r"\:")
        cmd = [
            ffmpeg, "-y", "-i", str(raw_video), "-i", str(voice_file),
            "-i", str(music_file),
            "-filter_complex",
            f"[0:v]subtitles='{subtitle_path}':force_style='FontName=DejaVu Sans,FontSize=18,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV=70'[v];"
            "[1:a]volume=1.0[voice];[2:a]volume=0.22[music];"
            "[voice][music]amix=inputs=2:duration=longest:dropout_transition=2[a]",
            "-map", "[v]", "-map", "[a]",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
            "-c:a", "aac", "-b:a", "128k", "-shortest",
            str(output_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            # Keep the generated visual and narration if subtitle rendering is unavailable.
            fallback = [
                ffmpeg, "-y", "-i", str(raw_video), "-i", str(voice_file),
                "-i", str(music_file), "-filter_complex",
                "[1:a]volume=1.0[voice];[2:a]volume=0.22[music];"
                "[voice][music]amix=inputs=2:duration=longest:dropout_transition=2[a]",
                "-map", "0:v", "-map", "[a]", "-c:v", "copy",
                "-c:a", "aac", "-shortest", str(output_path),
            ]
            fallback_result = subprocess.run(fallback, capture_output=True, text=True)
            if fallback_result.returncode != 0:
                raise RuntimeError(
                    "Could not assemble the final MP4. "
                    + fallback_result.stderr[-1200:]
                )
        return Path(output_path).read_bytes(), srt_file.read_text(encoding="utf-8")




# -----------------------------
# V2 Reference Video Intelligence
# -----------------------------
REFERENCE_ANALYSIS_PROMPT = """
You are a video creative analyst. Analyze only the reference video provided.
The user selected this video as inspiration, but the goal is NOT to copy it.
Identify transferable creative techniques, not protected expression.

Return a detailed, timestamp-aware report with:
1. One-sentence description of the video's premise.
2. Opening hook (first seconds) and why it may stop scrolling.
3. Story structure: opening, development, payoff, ending.
4. Pacing and approximate scene/shot changes with timestamps when possible.
5. Visual language: framing, camera movement, color, composition, motion.
6. Audio: narration, music mood, sound effects, silence, rhythm.
7. Captions/text: placement, length, timing, readability.
8. Emotion, curiosity, surprise, humor, tension, or other engagement mechanisms.
9. Retention devices and likely reasons viewers continue.
10. Three transferable techniques worth testing in an original video.
11. Specific elements NOT to copy: exact script, footage, characters, distinctive designs,
    music, branding, creator identity, or signature sequences.
12. Uncertainties: do not invent view counts, retention metrics, audience demographics,
    or causal proof of virality. Clearly distinguish observable facts from hypotheses.
Use headings and concise but useful detail.
"""


def analyze_reference_video(client, uploaded_file):
    suffix = Path(uploaded_file.name).suffix or ".mp4"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
        temp_file.write(uploaded_file.getvalue())
        temp_path = temp_file.name
    remote_file = None
    try:
        remote_file = client.files.upload(file=temp_path)
        deadline = time.time() + 600
        while True:
            state = getattr(getattr(remote_file, "state", None), "name", "")
            if state == "ACTIVE":
                break
            if state == "FAILED":
                raise RuntimeError(f"Gemini could not process {uploaded_file.name}.")
            if time.time() > deadline:
                raise TimeoutError(f"Timed out processing {uploaded_file.name}.")
            time.sleep(5)
            remote_file = client.files.get(name=remote_file.name)

        prompt = (
            REFERENCE_ANALYSIS_PROMPT
            + f"\nReference filename: {uploaded_file.name}\n"
            + "Analyze the attached video itself, not assumptions based on its filename."
        )
        response = client.models.generate_content(
            model=MODEL,
            contents=[remote_file, prompt],
        )
        if not getattr(response, "text", None):
            raise RuntimeError("Gemini returned an empty analysis.")
        return response.text.strip()
    finally:
        try:
            Path(temp_path).unlink(missing_ok=True)
        except Exception:
            pass
        if remote_file is not None:
            try:
                client.files.delete(name=remote_file.name)
            except Exception:
                pass


def compare_reference_analyses(client, individual_reports):
    combined_prompt = """
You are the Creative Director for an original short-form video studio.
Compare the individual analyses of the user-selected reference videos below.

Produce a combined Reference DNA Report with:
1. Repeated patterns shared by multiple references.
2. Techniques that appear only in one reference.
3. Strongest hook patterns and opening structures.
4. Pacing, visual, audio, caption, and storytelling patterns.
5. Emotional/curiosity mechanisms that recur.
6. A ranked list of 5 transferable techniques to test.
7. A clear originality boundary: what must not be copied.
8. Three NEW video concepts that use the transferable principles but have
   different subjects, scripts, scenes, visuals, and storylines.
9. For each concept, provide a sample opening hook and a 5-beat outline.
10. Confidence and evidence: cite which reference reports support each pattern.
Do not claim a pattern causes virality. These are creative hypotheses, not proven
platform analytics. Do not invent view counts or retention data.
"""
    joined = "\n\n".join(
        f"REFERENCE {i+1}: {name}\n{report}"
        for i, (name, report) in enumerate(individual_reports)
    )
    answer, used_model = generate_with_fallback(
        client, combined_prompt + "\n\n" + joined
    )
    return answer, used_model

# -----------------------------
# Streamlit user interface
# -----------------------------
st.set_page_config(
    page_title=APP_TITLE,
    page_icon="🤖",
    layout="wide",
)

require_login()
initialize_db()

st.title("🤖 Personal AI Workforce")
st.caption("Version 2 · Supervised autonomy · AI research + video production studio")

with st.sidebar:
    st.header("Control center")
    st.success("Dashboard unlocked")
    st.write(f"**Primary model:** `{MODEL}`")
    st.write(f"**Backup model:** `{FALLBACK_MODEL}`")
    st.write("**Workflow:** Manager → Research + Analysis → Reviewer")
    st.write("**Memory:** SQLite task history")
    if st.button("Lock dashboard"):
        st.session_state["authenticated"] = False
        st.rerun()

    st.divider()
    st.subheader("Recent assignments")
    history = recent_tasks(8)
    if history:
        for item in history:
            st.caption(
                f"#{item['id']} · {item['status']} · "
                f"{item['task'][:65]}"
            )
    else:
        st.caption("No saved assignments yet.")

api_key = get_api_key()
if not api_key:
    st.error(
        "Gemini API key not found. Add GEMINI_API_KEY to your Streamlit app Secrets."
    )
    st.code('GEMINI_API_KEY = "paste-your-private-key-here"')
    st.stop()

client = genai.Client(api_key=api_key)

with st.expander("1 · Test your AI connection", expanded=True):
    st.write("Run this once before your first assignment.")
    if st.button("Test Gemini connection"):
        try:
            with st.spinner("Testing the primary model and backup if needed..."):
                answer, used_model = generate_with_fallback(
                    client,
                    "Reply with exactly: AI CONNECTION WORKED",
                )
            st.success(f"Connection successful using {used_model}.")
            st.write(answer)
        except Exception as exc:
            st.error("Connection test failed.")
            st.code(str(exc))

st.divider()
st.subheader("2 · Give your workforce an assignment")

task = st.text_area(
    "What should your AI team accomplish?",
    height=130,
    placeholder=(
        "Example: Compare three realistic online business ideas I could start "
        "with little money. Explain the startup work, risks, competition, and "
        "which one is most practical."
    ),
)

context = st.text_area(
    "Optional: Add project details, pasted source material, or instructions",
    height=110,
    placeholder="Paste relevant notes or source text here. Do not include passwords or sensitive information.",
)

run_col, info_col = st.columns([1, 2])
with run_col:
    run_button = st.button(
        "🚀 Start AI workforce",
        type="primary",
        use_container_width=True,
        disabled=not task.strip(),
    )
with info_col:
    st.caption(
        "The manager creates a plan. Two agents work concurrently. "
        "A reviewer combines their work. Nothing is sent or published."
    )

if run_button:
    try:
        memory = build_memory_context()
        workflow = build_workflow(client)
        initial_state = {
            "task": task.strip(),
            "context": context.strip(),
            "memory": memory,
        }

        with st.status("Your AI workforce is working...", expanded=True) as status:
            st.write("Chief AI Manager is preparing the work plan.")
            result = workflow.invoke(initial_state)
            st.write("Research and Analysis agents completed.")
            st.write("Final Reviewer prepared the deliverable.")
            status.update(label="Assignment completed", state="complete")

        task_id = save_task(task.strip(), context.strip(), result)
        st.session_state["latest_task_id"] = task_id
        st.session_state["latest_result"] = result
        st.success(f"Assignment #{task_id} saved. It is awaiting your approval.")
    except Exception as exc:
        st.error("The assignment could not be completed.")
        st.write(
            "Check your API key, model availability, internet connection, "
            "and free-tier quota. Your dashboard has not approved or performed "
            "any external action."
        )
        st.code(str(exc))

if st.session_state.get("latest_result"):
    result = st.session_state["latest_result"]
    task_id = st.session_state.get("latest_task_id")

    st.divider()
    st.subheader(f"3 · Review assignment #{task_id}")

    with st.expander("Chief AI Manager — work plan", expanded=True):
        st.markdown(result.get("plan", "No plan returned."))

    with st.expander("Research Agent — research brief", expanded=True):
        st.markdown(result.get("research", "No research returned."))

    with st.expander("Analysis Agent — independent analysis", expanded=True):
        st.markdown(result.get("analysis", "No analysis returned."))

    st.subheader("Final reviewed deliverable")
    final_report = result.get("final_report", "")
    st.markdown(final_report)

    report_text = (
        f"# Personal AI Workforce — Assignment #{task_id}\n\n"
        f"## Assignment\n{task}\n\n"
        f"## Manager's plan\n{result.get('plan', '')}\n\n"
        f"## Research brief\n{result.get('research', '')}\n\n"
        f"## Independent analysis\n{result.get('analysis', '')}\n\n"
        f"## Final reviewed deliverable\n{final_report}\n"
    )

    st.download_button(
        "⬇️ Download complete report",
        data=report_text,
        file_name=f"ai_workforce_assignment_{task_id}.md",
        mime="text/markdown",
    )

    saved = get_task(task_id)
    if saved and saved["status"] != "Approved by you":
        st.warning(
            "This is a draft. Review it before approving. Approval records your "
            "decision; it does not publish, email, or execute anything."
        )
        if st.button("✅ I approve this result", type="primary"):
            approve_task(task_id)
            st.success("Your approval has been recorded.")
            st.rerun()
    elif saved:
        st.success("You approved this result.")

st.divider()
st.subheader("4 · Project memory")
st.caption(
    "Recent assignments are stored in the app's SQLite database. "
    "On free cloud hosting, local files may not survive every restart or rebuild. "
    "Download important reports to keep your own copy."
)

history = recent_tasks(20)
if history:
    display_rows = [
        {
            "ID": item["id"],
            "Created (UTC)": item["created_at"],
            "Status": item["status"],
            "Assignment": item["task"][:120],
        }
        for item in history
    ]
    st.dataframe(display_rows, use_container_width=True, hide_index=True)
else:
    st.info("Your task history will appear here after your first assignment.")

st.caption(
    "Safety: Agents can research, analyze, and draft. This Version 1 cannot "
    "send messages, spend money, publish content, or delete files."
)


# -----------------------------
# V2 AI Video Studio
# -----------------------------
st.divider()
st.title("🎬 V2 · AI Video Studio")
st.caption(
    "Create an original AI-generated video with AI visuals, narration, "
    "burned-in captions, and an original synthesized music bed. "
    "Nothing is published automatically."
)

agnes_key = get_secret("AGNES_API_KEY")
with st.expander("Video generator setup", expanded=not bool(agnes_key)):
    st.write(
        "V2 uses Agnes AI's free video-generation API for short AI-generated "
        "visual clips. It requires a separate free Agnes API key. The free "
        "service uses a shared queue, so generation can be slow or temporarily unavailable."
    )
    st.markdown("[Get a free Agnes API key](https://platform.agnes-ai.com/)")
    if agnes_key:
        st.success("AGNES_API_KEY is configured in Streamlit Secrets.")
    else:
        st.warning(
            'After creating a key, add `AGNES_API_KEY = "your-key"` to '
            "Streamlit → Manage app → Settings → Secrets. Never put it in GitHub."
        )

with st.form("v2_video_form"):
    video_topic = st.text_input(
        "What should the video be about?",
        placeholder="Example: 3 surprising facts about deep-sea animals",
    )
    video_style = st.selectbox(
        "Visual style",
        [
            "Cinematic documentary, realistic visuals",
            "Colorful 3D animation",
            "Stylized 2D animation",
            "Cute high-quality 3D cartoon",
            "Moody cinematic fantasy",
            "Photorealistic macro nature footage",
        ],
    )
    video_seconds = st.select_slider("Clip duration", options=[4, 5, 6, 8, 10, 12], value=8)
    video_ratio = st.selectbox(
        "Video shape",
        ["16:9", "3:4", "1:1", "4:3", "21:9"],
        index=1,
        help="The provider currently documents a rotation issue for 9:16, so this first build uses 3:4 portrait as a safer vertical-ish format.",
    )
    create_video = st.form_submit_button(
        "✨ Create AI video draft",
        type="primary",
        disabled=not bool(video_topic.strip()) or not bool(agnes_key),
    )

if create_video:
    try:
        with st.status("Your AI video team is working...", expanded=True) as status:
            st.write("1/4 · AI Scriptwriter is creating the narration and scene prompt.")
            brief = make_video_brief(client, video_topic.strip(), video_style, video_seconds)
            st.write("2/4 · AI Video Producer is generating the visual clip.")
            raw_clip = create_agnes_video(
                agnes_key,
                brief["visual_prompt"],
                seconds=video_seconds,
                aspect_ratio=video_ratio,
            )
            st.write("3/4 · Voice artist, caption editor, and music composer are assembling the video.")
            final_path = Path(tempfile.gettempdir()) / f"ai_video_draft_{int(time.time())}.mp4"
            final_bytes, srt_text = render_final_video(
                raw_clip,
                brief["script"],
                brief["caption_lines"],
                brief.get("music_mood", "uplifting cinematic"),
                brief.get("sound_effect", ""),
                final_path,
            )
            st.write("4/4 · Quality check: video file and audio track created.")
            status.update(label="Video draft created — awaiting your approval", state="complete")
        st.session_state["v2_video_bytes"] = final_bytes
        st.session_state["v2_video_brief"] = brief
        st.session_state["v2_video_srt"] = srt_text
        st.success("Your AI-generated video draft is ready. It has not been published.")
    except Exception as exc:
        st.error("The video draft could not be completed.")
        st.code(str(exc)[:4000])

if st.session_state.get("v2_video_bytes"):
    brief = st.session_state["v2_video_brief"]
    st.subheader("Review your AI video draft")
    st.video(st.session_state["v2_video_bytes"])
    st.markdown(f"**Title:** {brief.get('title', 'Untitled')}")
    st.markdown(f"**Narration:** {brief.get('script', '')}")
    with st.expander("Production brief"):
        st.write("**Visual prompt:**", brief.get("visual_prompt", ""))
        st.write("**Music mood:**", brief.get("music_mood", ""))
        st.write("**Sound effect direction:**", brief.get("sound_effect", ""))
        st.write("**Text model used:**", brief.get("_text_model", "unknown"))
    st.download_button(
        "⬇️ Download MP4 video draft",
        data=st.session_state["v2_video_bytes"],
        file_name="personal_ai_workforce_video_draft.mp4",
        mime="video/mp4",
        type="primary",
    )
    st.download_button(
        "⬇️ Download captions (.srt)",
        data=st.session_state["v2_video_srt"],
        file_name="personal_ai_workforce_captions.srt",
        mime="text/plain",
    )
    if st.button("Clear current video draft"):
        for key in ("v2_video_bytes", "v2_video_brief", "v2_video_srt"):
            st.session_state.pop(key, None)
        st.rerun()


# -----------------------------
# V2 Reference Video Intelligence Studio
# -----------------------------
st.divider()
st.title("🎞️ Reference Video Intelligence")
st.write(
    "You choose the videos. Gemini analyzes each one separately, then compares "
    "them to identify transferable creative techniques. It does not copy the videos."
)
st.info(
    "Stage 1 supports video files you upload yourself. Public social links are not "
    "automatically downloaded. Add only videos you have permission to analyze."
)

with st.expander("How this works and file limits"):
    st.markdown(
        "- Upload up to 5 reference videos per batch.\n"
        "- Supported formats: MP4, MOV, AVI, MPEG, WebM where accepted by Gemini.\n"
        "- Keep each file under 100 MB for this first Streamlit build.\n"
        "- Gemini processes the video and audio, then returns a timestamp-aware report.\n"
        "- Each individual report is generated first; a combined report follows.\n"
        "- Temporary copies are deleted from the Gemini Files service after analysis.\n"
        "- Your reports stay in this browser session for now; persistent reference-library "
        "storage is a later stage."
    )

reference_files = st.file_uploader(
    "Choose your reference videos",
    type=["mp4", "mov", "avi", "mpeg", "mpg", "webm"],
    accept_multiple_files=True,
    key="v2_reference_videos",
)
if reference_files:
    st.write(f"Selected: **{len(reference_files)} video(s)**")
    for f in reference_files:
        size_mb = len(f.getvalue()) / (1024 * 1024)
        st.write(f"• {f.name} — {size_mb:.1f} MB")
    too_large = [f.name for f in reference_files if len(f.getvalue()) > 100 * 1024 * 1024]
    if len(reference_files) > 5:
        st.warning("Please select no more than 5 videos per batch.")
    if too_large:
        st.warning("These files exceed the 100 MB first-version limit: " + ", ".join(too_large))

run_reference_analysis = st.button(
    "🔍 Analyze my selected videos",
    type="primary",
    disabled=(
        not reference_files
        or len(reference_files) > 5
        or any(len(f.getvalue()) > 100 * 1024 * 1024 for f in reference_files)
    ),
)

if run_reference_analysis:
    reports = []
    progress = st.status("Analyzing your selected reference videos...", expanded=True)
    try:
        for index, ref_file in enumerate(reference_files, start=1):
            progress.write(
                f"{index}/{len(reference_files)} · Analyzing **{ref_file.name}** individually..."
            )
            report = analyze_reference_video(client, ref_file)
            reports.append((ref_file.name, report))
        progress.write("Comparing the individual reports to find shared patterns...")
        combined, compare_model = compare_reference_analyses(client, reports)
        st.session_state["v2_reference_reports"] = reports
        st.session_state["v2_reference_combined"] = combined
        st.session_state["v2_reference_model"] = compare_model
        progress.update(label="Reference analysis completed", state="complete")
    except Exception as exc:
        progress.update(label="Reference analysis stopped", state="error")
        st.error("The reference-video analysis did not finish.")
        st.code(str(exc)[:3000])

if st.session_state.get("v2_reference_reports"):
    st.subheader("Individual Reference DNA Reports")
    for idx, (ref_name, report) in enumerate(st.session_state["v2_reference_reports"], start=1):
        with st.expander(f"Reference {idx}: {ref_name}", expanded=False):
            st.markdown(report)
    st.subheader("Combined Reference DNA Report")
    st.markdown(st.session_state.get("v2_reference_combined", ""))
    st.caption(
        "Analysis model: " + str(st.session_state.get("v2_reference_model", MODEL))
    )
    export_text = []
    for idx, (ref_name, report) in enumerate(st.session_state["v2_reference_reports"], start=1):
        export_text.append(f"# Reference {idx}: {ref_name}\n\n{report}")
    export_text.append(
        "# Combined Reference DNA Report\n\n"
        + st.session_state.get("v2_reference_combined", "")
    )
    st.download_button(
        "⬇️ Download all analysis reports",
        data="\n\n---\n\n".join(export_text),
        file_name="reference_dna_analysis.md",
        mime="text/markdown",
    )
