# Episode 1 • V4 production

## Power Test classroom sequence

Run from the repository root in Windows PowerShell with the .NET Framework x64 compiler, Python, Pillow and NumPy. The visual check needs no private files, encoder or network access.

```powershell
python v4/classroom.py check
```

This builds the classroom from `v4/Kai.cs` and `v4/Academy.cs` and writes a 15-frame contact sheet to `academy.jpg`. The build generates `v4/Shared.tmp.cs` and `v4/Academy.exe` locally. Keep these generated files out of source control. The classroom script extracts shared rig code from the current Kai source, so rerun this check after editing the rig.

For the 650-frame classroom video, keep the original private `mix.wav` (44.1 kHz mono, 16-bit PCM) and `Episode1.srt` at the repository root. The export uses the first 24 caption cues, Windows Impact font and the encoder described below.

```powershell
python v4/cut_academy.py
```

This rebuilds the scene and writes `Power_Test_V41.mp4` at 720 × 1280, 24 fps, plus `Academy.wav` and `Academy.srt`. Existing outputs with those names are replaced. Keep the inputs and outputs private.

### Check a classroom export

The classroom now follows Mia off the platform and Axel onto it. The last exchange pans between both classmates. The exporter estimates mouth opening from the mix during their speaking windows. The visual check uses a placeholder rhythm without audio.

If Impact is unavailable, set `ACADEMY_FONT` to a local bold TrueType font. After exporting, run the following from the same directory with FFmpeg and ffprobe on PATH. Keep the private inputs in place for comparison.

```powershell
python v4/check_academy.py
```

This decodes the MP4, checks dimensions, frame count, playback rate and audio duration, compares the WAV trim and fade, and checks the SRT against the first 24 input cues. Watch the scanner changeover at 7–10 seconds, Kai's reaction at 17–20 seconds, and the speaker change at 22–24 seconds to judge the performances.

## Mirror Awakening prototype

This Windows build renders 240 frames at 720 × 1280 and 24 fps. The standalone C# renderer uses the CPU to draw a procedural 3D bedroom, articulated character and a separate reflection pass. It needs no game installation, cloud account, asset download or API key. All paths below are relative to the repository root.

## Requirements

- Windows x64 with the .NET Framework C# compiler and Python 3.10 or newer with NumPy and Pillow. Streamlit is optional for the review page.
- The approved private narration at `voice/8.wav` for the sound mix. This file is excluded from the public source. Use the original 4.70–4.80 second mono 44.1 kHz, 16-bit PCM recording. The script splits it at fixed phrase boundaries.
- A local MP4 encoder for the final export. The production run used the existing Windows Media Foundation helper at `encode/mux709.exe`, which is not bundled in this source release. Without that helper, the exporter calls `ffmpeg` on PATH with libx264 and AAC. This fallback has not been verified in the production environment.

## Compile and check the visuals

Run these commands in PowerShell. The visual proof works independently of the audio file and video encoder.

```powershell
$compiler = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
& $compiler /nologo /optimize+ /out:v4\kai.exe v4\Kai.cs
if ($LASTEXITCODE -ne 0) { throw 'Renderer compilation failed' }
python v4/check.py
```

Inspect `proof4.jpg` for the mirrored walk, independent hand movement, purple eyes and retreat. This sheet samples twelve frames directly from the renderer. It does not test the encoded movie.

## Mix and export

These commands overwrite previous generated files of the same names. Keep the recording and generated media local.

```powershell
python v4/sound.py
if ($LASTEXITCODE -ne 0) { throw 'Audio generation failed' }
python v4/export.py
```

The mixer writes `mirror.wav` and `Mirror.srt`. The exporter draws captions into `Mirror_Awakening_V4.mp4`. If Segoe UI Black is unavailable, point the `MIRROR_FONT` environment variable at a local TrueType font before export. Check the decoded video for 240 frames, 10 seconds of playback and three clearly audible lines.

## Optional local review

Run `streamlit run v4/preview.py --server.address 127.0.0.1` with the existing `APP_PASSWORD` secret or environment variable. This separate password-protected page plays a selected MP4 and displays its metadata. It does not launch rendering, modify the original dashboard or publish media.
