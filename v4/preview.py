"""Standalone V4 review page. Run streamlit run v4/preview.py locally."""
import hmac
import os
from struct import unpack_from

import streamlit as st


def unlock():
    try:
        expected = st.secrets.get("APP_PASSWORD")
    except (FileNotFoundError, KeyError):
        expected = None
    expected = expected or os.environ.get("APP_PASSWORD")
    if not isinstance(expected, str) or not expected:
        st.error("Set APP_PASSWORD to enable the review page.")
        st.stop()
    if not st.session_state.get("mirror_unlocked"):
        with st.form("login", clear_on_submit=True):
            typed = st.text_input("Dashboard password", type="password")
            if st.form_submit_button("Unlock review"):
                if hmac.compare_digest(typed.encode(), expected.encode()):
                    st.session_state["mirror_unlocked"] = True
                    st.rerun()
                st.error("Incorrect password.")
        st.stop()
    if st.sidebar.button("Lock review"):
        st.session_state.pop("mirror_unlocked", None)
        st.rerun()


def boxes(data):
    """Yield direct child boxes as views, skipping large media payloads."""
    pos = 0
    for _ in range(4096):
        if pos == len(data):
            return
        size, kind = unpack_from(">I4s", data, pos)
        header = 8
        if size == 1:
            size = unpack_from(">Q", data, pos + 8)[0]
            header = 16
        elif size == 0:
            size = len(data) - pos
        if not header <= size <= len(data) - pos:
            raise ValueError("Invalid box size")
        yield kind, data[pos + header:pos + size]
        pos += size
    raise ValueError("Too many boxes")


def inspect_mp4(data):
    movie = next(body for kind, body in boxes(data) if kind == b"moov")
    duration, width, height = 0, 0, 0
    for kind, body in boxes(movie):
        if kind == b"mvhd":
            if body[0] == 1:
                scale, ticks = unpack_from(">IQ", body, 20)
            else:
                scale, ticks = unpack_from(">II", body, 12)
            duration = ticks / scale
        elif kind == b"trak":
            for tag, track in boxes(body):
                if tag == b"tkhd":
                    w, h = unpack_from(">II", track, 88 if track[0] == 1 else 76)
                    if w and h:
                        width, height = w >> 16, h >> 16
    if not duration or not width or not height:
        raise ValueError("Incomplete movie")
    return width, height, duration


def main():
    import struct

    st.set_page_config(page_title="Mirror Awakening | Review", layout="centered")
    unlock()
    st.caption("THE BOY WITH ZERO POWER   /   EPISODE 01")
    st.title("Mirror Awakening")
    st.caption("Review a render in this Streamlit session. The page does not save or publish files.")
    clip = st.file_uploader("Choose a local MP4", type=["mp4"])
    if clip is None:
        st.stop()
    if clip.size > 64 * 1024**2:
        st.error("Use a preview under 64 MiB.")
        st.stop()
    try:
        w, h, seconds = inspect_mp4(clip.getbuffer())
    except (ValueError, struct.error, IndexError, StopIteration, ZeroDivisionError):
        st.error("Could not read this MP4. Choose a complete render.")
        st.stop()
    left, right = st.columns([5, 4])
    left.video(clip.getvalue(), format="video/mp4")
    right.metric("Duration", f"{seconds:.3f} s")
    right.metric("Resolution", f"{w} × {h}")
    right.metric("File size", f"{clip.size / 1024**2:.2f} MiB")
    if (w, h) != (720, 1280) or abs(seconds - 10) > 1 / 24:
        right.warning("Target is 720 × 1280 and 10 seconds, within one frame at 24 fps.")
    right.markdown("**Review cues**\n\n- 0–4 s · Mirrored walk\n- 4–7 s · Smile, hand and eyes\n- 7–10 s · Retreat and cut")


if __name__ == "__main__":
    main()
