# Personal AI Workforce V2

V2 keeps the existing Gemini + LangGraph workforce and adds an AI Video Studio.

## What V2 does
- Uses Gemini to create a short video title, narration script, scene prompt, and caption lines.
- Uses the Agnes AI free Flash video endpoint to generate an original short visual clip.
- Uses Edge TTS for narration.
- Synthesizes an original simple music bed in Python (no commercial music recording).
- Burns captions into the video when FFmpeg subtitle support is available.
- Exports an MP4 draft and a separate SRT caption file.
- Does not publish or upload videos to social platforms.

## Requirements / secrets
Keep existing Streamlit secrets:
```toml
APP_PASSWORD = "your-private-dashboard-password"
GEMINI_API_KEY = "your-existing-gemini-api-key"
AGNES_API_KEY = "your-free-agnes-api-key"
```
Never commit secrets to GitHub.

Get an Agnes key at https://platform.agnes-ai.com/ . The provider currently documents free Flash video generation without a credit card, but it uses a shared queue and can be slow or unavailable. Provider terms, limits, model names, and free availability can change. Check the provider's current terms before use.

## Important limitations
- This first V2 build generates one short AI visual clip per run (4–12 seconds), not a long multi-scene movie.
- The first video provider's 9:16 mode has a documented rotation issue, so 3:4 is offered as a safer portrait-ish format.
- The synthesized music is an original simple background bed, not a full AI-composed song.
- The video generation API returns a generated visual clip; narration, captions and music are assembled by this app.
- Free shared video queues may return overload errors. Retry later; do not enable billing.
- No live trend research yet; the existing Gemini research agents do not browse the live web.
- No publishing, emailing, spending, or other external actions occur.

## Deploy on Streamlit Community Cloud
1. Replace `app.py` in your GitHub repository with this version.
2. Replace `requirements.txt`.
3. Add `packages.txt` to the repository.
4. Keep `APP_PASSWORD` and `GEMINI_API_KEY` in Streamlit Secrets.
5. Add `AGNES_API_KEY` to Streamlit Secrets.
6. Wait for the app to rebuild, then test the existing Gemini connection.
7. In the new V2 AI Video Studio, enter a topic and generate a short draft.

The app uses cloud services, so your laptop does not need a GPU. Streamlit's free tier and external free model queues have limits; long video jobs may time out or be interrupted.


## V2.1 Reference Video Intelligence
- User manually selects and uploads up to 5 reference videos.
- Gemini analyzes each video individually, including visual/audio details and timestamps.
- A second comparison pass produces a combined Reference DNA report.
- Reports focus on transferable creative techniques and explicitly avoid copying protected expression.
- First build accepts uploaded files only (100 MB each). Direct social URL ingestion is not included.
- Gemini Files uploads are deleted after each analysis attempt; reports are available in the current Streamlit session and can be downloaded.
